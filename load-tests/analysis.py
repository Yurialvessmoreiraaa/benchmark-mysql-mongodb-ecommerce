"""
analysis.py - tratamento estatistico dos ensaios (secao 3.8 do TCC).

Para cada nivel de usuarios e metrica:
  1. remove outliers de cada grupo (banco) pelo metodo do intervalo interquartil (IQR);
  2. testa a normalidade de cada grupo (Shapiro-Wilk);
  3. se os dois grupos forem normais, compara com o teste t para amostras independentes
     (variante de Welch, que nao supoe variancias iguais); senao, com Mann-Whitney U;
  4. bicaudal, nivel de significancia de 5%, com correcao de Holm para as varias comparacoes;
  5. calcula o tamanho do efeito (d de Cohen no teste t; delta de Cliff no Mann-Whitney).
Tambem mede SLOC e complexidade ciclomatica dos repositorios (radon) para a hipotese H3.

Uso:  python load-tests/analysis.py
Saida: results/analysis/ (CSVs, resultados.md e figuras PNG)
"""
import argparse
import json
import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from scipy import stats

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")

DEFAULT_ROOT = Path(__file__).resolve().parent.parent
CONTAINERS = {"mysql": ("bench-api-mysql", "bench-mysql"), "mongo": ("bench-api-mongo", "bench-mongo")}
LABEL = {"mysql": "MySQL", "mongo": "MongoDB"}
COLOR = {"mysql": "#00758f", "mongo": "#4faa41"}
METRICS = [
    ("p50_ms", "Latência p50 (ms)"),
    ("p95_ms", "Latência p95 (ms)"),
    ("p99_ms", "Latência p99 (ms)"),
    ("rps", "Vazão (req/s)"),
    ("failure_pct", "Taxa de falhas (%)"),
    ("db_cpu", "CPU do banco (%)"),
    ("api_cpu", "CPU da API (%)"),
    ("db_cpu_ms_per_req", "CPU do banco por requisição (ms)"),
    ("api_cpu_ms_per_req", "CPU da API por requisição (ms)"),
    ("api_mem_mib", "Memória da API (MiB)"),
    ("db_mem_mib", "Memória do banco (MiB)"),
    ("get_db_p50_ms", "Persistência, leitura de pedido, p50 (ms)"),
    ("get_db_p95_ms", "Persistência, leitura de pedido, p95 (ms)"),
    ("create_db_p50_ms", "Persistência, criação de pedido, p50 (ms)"),
    ("create_db_p95_ms", "Persistência, criação de pedido, p95 (ms)"),
    ("get_client_p95_ms", "Leitura de pedido vista pelo cliente, p95 (ms)"),
]
KEY_TABLES = ["p50_ms", "p95_ms", "p99_ms", "rps", "failure_pct", "db_cpu", "api_cpu",
              "db_cpu_ms_per_req", "api_cpu_ms_per_req", "api_mem_mib", "db_mem_mib", "get_db_p50_ms", "get_db_p95_ms"]


# ------------------------------------------------------------------ dados
def load_runs(raw_dir):
    rows = []
    for done in sorted(raw_dir.glob("*/done.json")):
        d = json.loads(done.read_text(encoding="utf-8"))
        backend = d["backend"]
        api_name, db_name = CONTAINERS[backend]
        agg = d["locust"]["Aggregated"]
        api, db = d["containers"].get(api_name, {}), d["containers"].get(db_name, {})
        row = {"backend": backend, "users": d["users"], "trial": d["trial"],
               "p50_ms": agg["p50_ms"], "p95_ms": agg["p95_ms"], "p99_ms": agg["p99_ms"],
               "rps": agg["rps"], "failure_pct": 100.0 * agg["failures"] / max(agg["requests"], 1),
               "db_cpu": db.get("cpu_avg"), "api_cpu": api.get("cpu_avg"),
               "api_mem_mib": api.get("mem_mib_max"), "db_mem_mib": db.get("mem_mib_max"),
               "get_client_p95_ms": d["locust"].get("GET /orders/[id]", {}).get("p95_ms")}
        rps = agg["rps"]
        for key in ("db", "api"):  # % de 1 nucleo x 10 / (req/s) = ms de CPU por requisicao
            cpu = row[f"{key}_cpu"]
            row[f"{key}_cpu_ms_per_req"] = cpu * 10 / rps if cpu is not None and rps else np.nan
        metrics_file = done.parent / "api_metrics.json"
        if metrics_file.exists():
            m = json.loads(metrics_file.read_text(encoding="utf-8"))
            for op, key in (("get_order", "get"), ("create_order", "create")):
                if op in m:
                    row[f"{key}_db_p50_ms"] = m[op]["p50_ms"]
                    row[f"{key}_db_p95_ms"] = m[op]["p95_ms"]
        rows.append(row)
    df = pd.DataFrame(rows)
    for col, _ in METRICS:
        if col not in df:
            df[col] = np.nan
    return df


# ------------------------------------------------------------------ estatistica
def iqr_filter(values):
    if len(values) < 4:
        return values
    q1, q3 = np.percentile(values, [25, 75])
    spread = 1.5 * (q3 - q1)
    return values[(values >= q1 - spread) & (values <= q3 + spread)]


def cliffs_delta(a, b):
    greater = sum(x > y for x in a for y in b)
    lower = sum(x < y for x in a for y in b)
    return (greater - lower) / (len(a) * len(b))


def cohens_d(a, b):
    pooled = np.sqrt(((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1)) / (len(a) + len(b) - 2))
    return (a.mean() - b.mean()) / pooled if pooled else 0.0


def magnitude(effect, kind):
    e = abs(effect)
    limits = (0.147, 0.33, 0.474) if kind == "delta de Cliff" else (0.2, 0.5, 0.8)
    return "desprezível" if e < limits[0] else "pequeno" if e < limits[1] else "médio" if e < limits[2] else "grande"


def compare(a, b):
    """a = MySQL, b = MongoDB (valores ja sem outliers)."""
    out = {"n_mysql": len(a), "n_mongo": len(b), "mysql_median": float(np.median(a)),
           "mongo_median": float(np.median(b))}
    out["diff_pct"] = (out["mongo_median"] - out["mysql_median"]) / out["mysql_median"] * 100 \
        if out["mysql_median"] else np.nan
    if np.ptp(np.concatenate([a, b])) == 0:  # todos os valores iguais
        return {**out, "sw_p_mysql": np.nan, "sw_p_mongo": np.nan, "test": "valores identicos",
                "statistic": np.nan, "p": 1.0, "effect_name": "", "effect": 0.0, "magnitude": "desprezível"}
    sw_a = stats.shapiro(a).pvalue if np.ptp(a) > 0 else 0.0
    sw_b = stats.shapiro(b).pvalue if np.ptp(b) > 0 else 0.0
    if sw_a > 0.05 and sw_b > 0.05:
        res = stats.ttest_ind(a, b, equal_var=False)
        test, stat, p = "t de Welch", float(res.statistic), float(res.pvalue)
        kind, effect = "d de Cohen", cohens_d(a, b)
    else:
        res = stats.mannwhitneyu(a, b, alternative="two-sided")
        test, stat, p = "Mann-Whitney U", float(res.statistic), float(res.pvalue)
        kind, effect = "delta de Cliff", cliffs_delta(a, b)
    return {**out, "sw_p_mysql": sw_a, "sw_p_mongo": sw_b, "test": test, "statistic": stat, "p": p,
            "effect_name": kind, "effect": effect, "magnitude": magnitude(effect, kind)}


def holm(p_values):
    p = np.asarray(p_values, dtype=float)
    order = np.argsort(p)
    adjusted = np.empty_like(p)
    running = 0.0
    for rank, idx in enumerate(order):
        running = max(running, (len(p) - rank) * p[idx])
        adjusted[idx] = min(1.0, running)
    return adjusted


def values(df, backend, users, col):
    v = df[(df.backend == backend) & (df.users == users)][col].dropna().to_numpy(float)
    return iqr_filter(v)


def run_tests(df):
    rows = []
    for users in sorted(df.users.unique()):
        for col, label in METRICS:
            a, b = values(df, "mysql", users, col), values(df, "mongo", users, col)
            if len(a) >= 3 and len(b) >= 3:
                rows.append({"users": int(users), "metric": col, "label": label, **compare(a, b)})
    tests = pd.DataFrame(rows)
    if not tests.empty:
        tests["p_holm"] = holm(tests["p"])
        tests["significant"] = tests["p_holm"] < 0.05
    return tests


def build_summary(df):
    rows = []
    for backend in ("mysql", "mongo"):
        for users in sorted(df.users.unique()):
            for col, label in METRICS:
                raw = df[(df.backend == backend) & (df.users == users)][col].dropna().to_numpy(float)
                if len(raw) == 0:
                    continue
                kept = iqr_filter(raw)
                q1, med, q3 = np.percentile(kept, [25, 50, 75])
                rows.append({"backend": backend, "users": int(users), "metric": col, "n_total": len(raw),
                             "n_kept": len(kept), "median": med, "q1": q1, "q3": q3,
                             "mean": kept.mean(), "sd": kept.std(ddof=1) if len(kept) > 1 else 0.0})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ saidas
def fmt(x):
    return "-" if pd.isna(x) else (f"{x:,.0f}" if abs(x) >= 100 else f"{x:.2f}").replace(",", ".")


def df_to_md(df):
    header = "| " + " | ".join(map(str, df.columns)) + " |"
    divider = "|" + "|".join("---" for _ in df.columns) + "|"
    body = ["| " + " | ".join(str(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join([header, divider, *body])


def fmt_p(p):
    return "<0,0001" if p < 1e-4 else f"{p:.4f}".replace(".", ",")


def write_markdown(summary, tests, static, path):
    lines = ["# Resultados dos ensaios", ""]
    labels = dict(METRICS)
    for col in KEY_TABLES:
        sub = summary[summary.metric == col]
        if sub.empty:
            continue
        lines += [f"## {labels[col]}", "",
                  "| Usuários | MySQL: mediana [Q1–Q3] | MongoDB: mediana [Q1–Q3] | Δ MongoDB vs MySQL | Teste | p (Holm) | Efeito |",
                  "|---:|---|---|---:|---|---:|---|"]
        for users in sorted(sub.users.unique()):
            cells = []
            for backend in ("mysql", "mongo"):
                r = sub[(sub.backend == backend) & (sub.users == users)]
                cells.append("-" if r.empty else f"{fmt(r.iloc[0]['median'])} [{fmt(r.iloc[0]['q1'])}–{fmt(r.iloc[0]['q3'])}]")
            t = tests[(tests.metric == col) & (tests.users == users)] if not tests.empty else tests
            if t is not None and not t.empty:
                t = t.iloc[0]
                extra = [f"{t['diff_pct']:+.0f}%", t["test"], fmt_p(t["p_holm"]),
                         f"{t['effect']:+.2f} ({t['magnitude']})"]
            else:
                extra = ["-", "-", "-", "-"]
            lines.append(f"| {users} | {cells[0]} | {cells[1]} | " + " | ".join(extra) + " |")
        lines.append("")
    if static is not None and not static.empty:
        lines += ["## Esforço de implementação (H3)", "", df_to_md(static), ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def line_figure(summary, columns, title, ylabel, path, log_y=False):
    fig, axes = plt.subplots(1, len(columns), figsize=(6 * len(columns), 4.2), squeeze=False)
    for ax, (col, sub_title) in zip(axes[0], columns):
        for backend in ("mysql", "mongo"):
            s = summary[(summary.backend == backend) & (summary.metric == col)].sort_values("users")
            if s.empty:
                continue
            ax.errorbar(s.users, s["median"], yerr=[s["median"] - s.q1, s.q3 - s["median"]], marker="o",
                        capsize=3, label=LABEL[backend], color=COLOR[backend])
        ax.set_xscale("log")
        ax.set_xticks(sorted(summary.users.unique()))
        ax.set_xticklabels(sorted(summary.users.unique()))
        if log_y:
            ax.set_yscale("log")
        ax.set_xlabel("Usuários simultâneos")
        ax.set_ylabel(ylabel)
        ax.set_title(sub_title)
        ax.grid(alpha=0.3)
        ax.legend()
    fig.suptitle(title)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def static_metrics(root):
    try:
        from radon.complexity import cc_visit
        from radon.raw import analyze
    except ImportError:
        print("aviso: radon nao instalado; pulando SLOC e complexidade ciclomatica")
        return None, None
    rows, blocks_rows = [], []
    app = root / "api" / "app"
    # modulos de persistencia de cada paradigma; o gerador de ids (ids.py) so existe porque o
    # MongoDB nao tem AUTO_INCREMENT, entao conta como esforco do MongoDB
    files = {"mysql": [app / "repositories" / "mysql_repository.py"],
             "mongo": [app / "repositories" / "mongo_repository.py", app / "ids.py"]}
    for backend, paths in files.items():
        sloc = lloc = comments = 0
        blocks = []
        for path in paths:
            source = path.read_text(encoding="utf-8")
            raw = analyze(source)
            sloc, lloc, comments = sloc + raw.sloc, lloc + raw.lloc, comments + raw.comments
            for b in cc_visit(source):
                blocks.extend(b.methods if hasattr(b, "methods") else [b])
        cc = [b.complexity for b in blocks]
        rows.append({"Banco": LABEL[backend], "Arquivos": " + ".join(p.name for p in paths),
                     "SLOC": sloc, "LLOC": lloc, "Comentários": comments, "Funções": len(cc),
                     "CC total": sum(cc), "CC média": round(sum(cc) / len(cc), 2), "CC máxima": max(cc)})
        blocks_rows += [{"Banco": LABEL[backend], "Função": b.name, "CC": b.complexity} for b in blocks]
    return pd.DataFrame(rows), pd.DataFrame(blocks_rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    args = parser.parse_args()
    root = args.root
    out = root / "results" / "analysis"
    out.mkdir(parents=True, exist_ok=True)

    df = load_runs(root / "results" / "raw")
    if df.empty:
        sys.exit("Nenhum ensaio concluido em results/raw.")
    df.sort_values(["users", "backend", "trial"]).to_csv(out / "dataset.csv", index=False)
    print("Ensaios concluídos por grupo (esperado: 30 em cada):")
    print(df.pivot_table(index="users", columns="backend", values="trial", aggfunc="count").fillna(0).astype(int))

    summary = build_summary(df)
    tests = run_tests(df)
    static, static_blocks = static_metrics(root)
    summary.to_csv(out / "summary.csv", index=False)
    tests.to_csv(out / "tests.csv", index=False)
    if static is not None:
        static.to_csv(out / "sloc_cc.csv", index=False)
        static_blocks.to_csv(out / "cc_por_funcao.csv", index=False)
    write_markdown(summary, tests, static, out / "resultados.md")

    line_figure(summary, [("p50_ms", "p50"), ("p95_ms", "p95"), ("p99_ms", "p99")],
                "Latência (visão do cliente)", "ms", out / "fig_latencia.png", log_y=True)
    line_figure(summary, [("rps", "Vazão")], "Vazão", "req/s", out / "fig_vazao.png")
    line_figure(summary, [("db_cpu", "Banco"), ("api_cpu", "API")], "CPU dos contêineres",
                "% de 1 núcleo", out / "fig_cpu.png")
    line_figure(summary, [("db_mem_mib", "Banco"), ("api_mem_mib", "API")], "Memória dos contêineres",
                "MiB", out / "fig_memoria.png")
    line_figure(summary, [("get_db_p50_ms", "p50"), ("get_db_p95_ms", "p95")],
                "Tempo na camada de persistência (leitura de pedido)", "ms", out / "fig_persistencia.png",
                log_y=True)

    if not tests.empty:
        print("\nComparações significativas (p com correção de Holm < 0,05):")
        sig = tests[tests.significant][["users", "label", "mysql_median", "mongo_median", "diff_pct", "test", "p_holm"]]
        print(sig.to_string(index=False) if not sig.empty else "  nenhuma até agora")
    print(f"\nArquivos gerados em {out}")


if __name__ == "__main__":
    main()
