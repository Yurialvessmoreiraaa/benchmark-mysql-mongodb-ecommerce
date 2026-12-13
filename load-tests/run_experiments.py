"""
run_experiments.py - orquestrador dos ensaios: 2 bancos x 4 niveis de usuarios x 30 ensaios.

Cada ensaio e independente:
  1. derruba tudo e sobe SOMENTE o banco ensaiado e a sua API (contêineres novos);
  2. apaga pedidos que sobraram de ensaios anteriores e faz o pre-aquecimento do cache;
  3. roda o Locust (rampa + janela medida) enquanto amostra o docker stats;
  4. salva Locust (CSV), metricas da API, docker stats e um resumo (done.json);
  5. apaga os pedidos criados pelo ensaio.
A ordem dos bancos em cada par (ensaio, nivel) e sorteada com semente fixa.
Pode ser interrompido (Ctrl+C) e retomado: ensaios com done.json sao pulados.

Uso:  python load-tests/run_experiments.py                       # experimento completo
      python load-tests/run_experiments.py --dry-run             # so mostra o plano
      python load-tests/run_experiments.py --levels 10 --trials 1 --duration 20   # teste rapido
"""
import argparse
import csv
import json
import math
import platform
import random
import re
import subprocess
import sys
import threading
import time
import traceback
from datetime import datetime
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "results" / "raw"
PY = sys.executable
SEED = 42
BACKENDS = {
    "mysql": {"port": 8001, "api": "bench-api-mysql", "db": "bench-mysql", "services": ["mysql", "api-mysql"]},
    "mongo": {"port": 8002, "api": "bench-api-mongo", "db": "bench-mongo", "services": ["mongodb", "api-mongo"]},
}
UNITS = {"b": 1, "kb": 1e3, "mb": 1e6, "gb": 1e9, "kib": 1024, "mib": 1024 ** 2, "gib": 1024 ** 3}


def to_mib(text):
    m = re.match(r"\s*([\d.]+)\s*([A-Za-z]+)", text)
    return round(float(m.group(1)) * UNITS[m.group(2).lower()] / 1024 ** 2, 2) if m else 0.0


def run_cmd(cmd, **kwargs):
    return subprocess.run(cmd, cwd=ROOT, check=True, capture_output=True, text=True, **kwargs)


def compose(*args):
    return run_cmd(["docker", "compose", *args])


def http(method, url, timeout=15):
    with urlopen(Request(url, method=method), timeout=timeout) as response:
        return response.read().decode()


def build_schedule(levels, trials):
    rng = random.Random(SEED)
    schedule = []
    for trial in range(1, trials + 1):
        for users in levels:
            order = ["mysql", "mongo"]
            rng.shuffle(order)
            schedule += [(trial, users, backend) for backend in order]
    return schedule


class StatsSampler(threading.Thread):
    """Amostra docker stats (API e banco) em loop; cada ciclo leva ~1-2 s."""

    def __init__(self, containers, path):
        super().__init__(daemon=True)
        self.containers, self.path, self.stop_event = containers, path, threading.Event()

    def run(self):
        fmt = "{{.Name}};{{.CPUPerc}};{{.MemUsage}};{{.BlockIO}}"
        with open(self.path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "container", "cpu_percent", "mem_mib", "block_read_mib"])
            while not self.stop_event.is_set():
                try:
                    out = subprocess.run(["docker", "stats", "--no-stream", "--format", fmt, *self.containers],
                                         capture_output=True, text=True, timeout=30).stdout
                except Exception:
                    continue
                now = time.time()
                for line in out.strip().splitlines():
                    name, cpu, mem, blk = line.split(";")
                    writer.writerow([f"{now:.2f}", name, cpu.rstrip("%"),
                                     to_mib(mem.split(" / ")[0]), to_mib(blk.split(" / ")[0])])
                f.flush()


def read_locust(path):
    def num(text):
        return None if text in ("N/A", "") else float(text)  # Locust escreve N/A sem requisicoes

    rows = {}
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows[r["Name"]] = {"requests": int(r["Request Count"]), "failures": int(r["Failure Count"]),
                               "avg_ms": num(r["Average Response Time"]), "rps": num(r["Requests/s"]),
                               "p50_ms": num(r["50%"]), "p95_ms": num(r["95%"]),
                               "p99_ms": num(r["99%"]), "max_ms": num(r["Max Response Time"])}
    if rows.get("Aggregated", {}).get("requests", 0) == 0:
        raise RuntimeError("O Locust registrou 0 requisicoes na janela medida")
    return rows


def summarize_stats(path, since):
    per = {}
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            per.setdefault(r["container"], []).append(r)
    out = {}
    for name, rows in per.items():
        window = [r for r in rows if float(r["timestamp"]) >= since] or rows
        cpu = [float(r["cpu_percent"]) for r in window]
        out[name] = {"cpu_avg": round(sum(cpu) / len(cpu), 1), "cpu_max": round(max(cpu), 1),
                     "mem_mib_max": max(float(r["mem_mib"]) for r in window),
                     "read_mib": round(float(rows[-1]["block_read_mib"]) - float(rows[0]["block_read_mib"]), 1),
                     "samples": len(window)}
    return out


def run_one(backend, users, trial, duration, outdir):
    cfg = BACKENDS[backend]
    outdir.mkdir(parents=True, exist_ok=True)
    started = datetime.now()
    base = f"http://127.0.0.1:{cfg['port']}"

    compose("down")                                    # so o banco ensaiado fica no ar
    compose("up", "-d", "--wait", *cfg["services"])    # contêineres novos = processos novos
    assert json.loads(http("GET", base + "/health"))["backend"] == backend
    run_cmd([PY, "load-tests/cleanup.py", "--backend", backend, "--no-verify"])
    run_cmd([PY, "load-tests/warmup.py", "--backend", backend])
    http("POST", base + "/_metrics/reset")

    rate = max(1, users // 10)
    ramp = math.ceil(users / rate)
    cmd = [PY, "-m", "locust", "-f", "load-tests/locustfile.py", "--headless", "-u", str(users),
           "-r", str(rate), "-t", f"{duration + ramp}s", "--host", base, "--reset-stats",
           "--csv", str(outdir / "locust"), "--only-summary"]
    (outdir / "locust_cmd.txt").write_text(" ".join(cmd), encoding="utf-8")
    sampler = StatsSampler([cfg["api"], cfg["db"]], outdir / "docker_stats.csv")
    sampler.start()
    t_load = time.time()
    try:
        with open(outdir / "locust_stdout.txt", "w") as out, open(outdir / "locust_stderr.txt", "w") as err:
            proc = subprocess.Popen(cmd, cwd=ROOT, stdout=out, stderr=err)
            # as metricas da API passam a valer so depois da rampa, como as estatisticas do Locust
            window_reset = threading.Timer(ramp + 3, lambda: http("POST", base + "/_metrics/reset"))
            window_reset.start()
            try:
                text = ""
                for _ in range(80):  # ate 40 s para o Locust subir os usuarios
                    time.sleep(0.5)
                    text = (outdir / "locust_stderr.txt").read_text(encoding="utf-8", errors="replace")
                    if "total users)" in text or proc.poll() is not None:
                        break
                if f"({users} total users)" not in text:
                    raise RuntimeError(f"O Locust nao subiu {users} usuarios.\nComando: {' '.join(cmd)}\n"
                                       f"--- stderr do Locust ---\n{text[-1500:]}")
                proc.wait()
            finally:
                window_reset.cancel()
                if proc.poll() is None:
                    proc.terminate()
    finally:
        sampler.stop_event.set()
    time.sleep(3)                                      # workers descarregam as metricas (0,5 s)
    metrics = json.loads(http("GET", base + "/_metrics"))
    (outdir / "api_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    sampler.join(timeout=40)
    run_cmd([PY, "load-tests/cleanup.py", "--backend", backend, "--no-verify"])

    summary = {"backend": backend, "users": users, "trial": trial, "duration_s": duration,
               "ramp_s": ramp, "started": started.isoformat(timespec="seconds"),
               "finished": datetime.now().isoformat(timespec="seconds"),
               "locust": read_locust(outdir / "locust_stats.csv"),
               "containers": summarize_stats(outdir / "docker_stats.csv", t_load + ramp + 3),
               "requests_per_worker": metrics.get("_by_worker")}
    (outdir / "done.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def capture_environment():
    path = ROOT / "results" / "environment.txt"
    if path.exists():
        return
    parts = [f"data: {datetime.now().isoformat(timespec='seconds')}",
             f"sistema: {platform.platform()} | processador: {platform.processor()}",
             f"python: {sys.version.split()[0]}"]
    for title, cmd in [("docker info", ["docker", "info", "--format",
                                        "CPUs={{.NCPU}} RAM={{.MemTotal}} Server={{.ServerVersion}}"]),
                       ("docker compose", ["docker", "compose", "version", "--short"]),
                       ("locust", [PY, "-m", "locust", "--version"]),
                       ("imagens", ["docker", "compose", "images"])]:
        try:
            parts.append(f"{title}: {run_cmd(cmd).stdout.strip()}")
        except Exception as exc:
            parts.append(f"{title}: indisponivel ({exc})")
    path.write_text("\n".join(parts) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--levels", type=int, nargs="+", default=[10, 50, 100, 500])
    parser.add_argument("--trials", type=int, default=30)
    parser.add_argument("--duration", type=int, default=180, help="janela medida, em segundos")
    parser.add_argument("--limit", type=int, default=0, help="executa so os N primeiros pendentes")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    schedule = build_schedule(args.levels, args.trials)
    pending = [s for s in schedule
               if not (RAW / f"{s[2]}_u{s[1]:03d}_t{s[0]:02d}" / "done.json").exists()]
    if args.limit:
        pending = pending[:args.limit]
    per_run = args.duration + 10 + 60  # janela + rampa + subida/aquecimento/limpeza (estimativa)
    print(f"{len(schedule)} ensaios no plano | {len(pending)} pendentes | "
          f"~{per_run / 60:.1f} min cada | ~{len(pending) * per_run / 3600:.1f} h no total")
    if args.dry_run:
        for trial, users, backend in pending[:12]:
            print(f"  ensaio {trial:02d} | {users:>3} usuarios | {backend}")
        print("  ...")
        return

    RAW.mkdir(parents=True, exist_ok=True)
    capture_environment()
    failures, consecutive, t0 = 0, 0, time.time()
    try:
        for i, (trial, users, backend) in enumerate(pending, 1):
            name = f"{backend}_u{users:03d}_t{trial:02d}"
            t = time.time()
            print(f"[{i}/{len(pending)}] {name} ...", end=" ", flush=True)
            try:
                s = run_one(backend, users, trial, args.duration, RAW / name)
                agg = s["locust"]["Aggregated"]
                print(f"ok em {time.time() - t:.0f}s | {agg['rps']:.0f} req/s | p95 {agg['p95_ms']:.0f} ms "
                      f"| falhas {agg['failures']}")
                consecutive = 0
            except Exception as exc:
                failures += 1
                consecutive += 1
                detail = traceback.format_exc()
                if isinstance(exc, subprocess.CalledProcessError):
                    detail += f"\n--- stdout ---\n{exc.stdout}\n--- stderr ---\n{exc.stderr}"
                (RAW / name).mkdir(parents=True, exist_ok=True)
                (RAW / name / "failed.txt").write_text(detail, encoding="utf-8")
                print("FALHOU (detalhes em failed.txt; sera repetido na proxima execucao)")
                if consecutive >= 3:
                    print("3 falhas seguidas: interrompendo para nao desperdicar horas. "
                          "Veja o failed.txt do ultimo ensaio.")
                    break
    except KeyboardInterrupt:
        print("\nInterrompido. Rode o mesmo comando para retomar de onde parou.")
    finally:
        print("Subindo tudo de novo e conferindo a base...")
        try:
            compose("up", "-d", "--wait")
            subprocess.run([PY, "load-tests/cleanup.py"], cwd=ROOT)
        except Exception as exc:
            print(f"aviso: {exc}")
    print(f"Concluido em {(time.time() - t0) / 3600:.1f} h | falhas: {failures}")


if __name__ == "__main__":
    main()
