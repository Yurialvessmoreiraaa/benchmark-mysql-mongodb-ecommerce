"""Instrumentacao da camada de persistencia (metrica 4 e, opcionalmente, a 8).

O cronometro (time.perf_counter) envolve a chamada ao repositorio inteira: espera por
conexao no pool, execucao no banco e montagem do resultado em objetos Python. Nao inclui
validacao Pydantic nem serializacao JSON, que sao identicas nos dois bancos.

Com varios workers (processos), cada um grava suas amostras em um arquivo proprio
(samples_<pid>.csv, a cada 0,5 s) e o /_metrics junta todos. O reset grava um marcador de
tempo: amostras anteriores a ele sao ignoradas. Leia o /_metrics ~2 s depois da ultima
requisicao, para os workers terem descarregado os buffers."""
import asyncio
import math
import os
import time
import tracemalloc
from collections import defaultdict
from pathlib import Path

from . import config


def _percentile(sorted_values, p):
    return sorted_values[max(0, math.ceil(p * len(sorted_values)) - 1)]


class Metrics:
    def __init__(self, directory=None, pid=None):
        self.dir = Path(directory or config.METRICS_DIR)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.path = self.dir / f"samples_{pid or os.getpid()}.csv"
        self.reset_file = self.dir / "reset_ts"
        self.buffer = []

    async def run(self, operation, awaitable):
        trace = config.TRACE_MEMORY
        if trace:
            tracemalloc.reset_peak()
            base, _ = tracemalloc.get_traced_memory()
        start = time.perf_counter()
        try:
            return await awaitable
        finally:
            elapsed = (time.perf_counter() - start) * 1000
            peak_kb = ""
            if trace:
                _, peak = tracemalloc.get_traced_memory()
                peak_kb = round(max(peak - base, 0) / 1024, 1)
            self.buffer.append(f"{time.time():.3f},{operation},{elapsed:.3f},{peak_kb}\n")

    def flush(self):
        if self.buffer:
            lines, self.buffer = self.buffer, []
            with self.path.open("a", encoding="utf-8") as f:
                f.writelines(lines)

    async def flush_loop(self):
        while True:
            await asyncio.sleep(0.5)
            self.flush()

    def reset(self):
        self.buffer.clear()
        self.reset_file.write_text(f"{time.time():.3f}")

    def summary(self):
        self.flush()
        try:
            since = float(self.reset_file.read_text())
        except (FileNotFoundError, ValueError):
            since = 0.0
        times, mem = defaultdict(list), defaultdict(list)
        by_worker = {}
        for path in self.dir.glob("samples_*.csv"):
            worker = path.stem.split("_", 1)[1]
            for line in path.read_text(encoding="utf-8").splitlines():
                parts = line.split(",")
                if len(parts) != 4:
                    continue  # linha parcial de um worker que ainda esta gravando
                try:
                    ts, ms = float(parts[0]), float(parts[2])
                except ValueError:
                    continue
                if ts < since:
                    continue
                times[parts[1]].append(ms)
                by_worker[worker] = by_worker.get(worker, 0) + 1
                if parts[3]:
                    mem[parts[1]].append(float(parts[3]))
        out = {}
        for op, values in times.items():
            ordered = sorted(values)
            row = {"n": len(ordered), "mean_ms": round(sum(ordered) / len(ordered), 3),
                   "p50_ms": round(_percentile(ordered, 0.50), 3),
                   "p95_ms": round(_percentile(ordered, 0.95), 3),
                   "p99_ms": round(_percentile(ordered, 0.99), 3),
                   "max_ms": round(ordered[-1], 3)}
            if mem.get(op):
                row["peak_mem_kb_mean"] = round(sum(mem[op]) / len(mem[op]), 1)
                row["peak_mem_kb_max"] = round(max(mem[op]), 1)
            out[op] = row
        out["_by_worker"] = by_worker  # requisicoes por worker (pid): mostra se a carga foi equilibrada
        return out
