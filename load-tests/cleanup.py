"""Remove os pedidos criados durante um teste (id > 500000) e, opcionalmente, confere se a base
voltou exatamente ao estado da carga original (results/seed_report.json).

Uso: python load-tests/cleanup.py                          # os dois bancos, com conferencia
     python load-tests/cleanup.py --backend mysql --no-verify   # so apaga (rapido, nao le a base)
"""
import argparse
import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEED_ORDERS = 500_000


def load_env():
    env = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            env[key.strip()] = value.strip()
    return env


def mysql_connect():
    import pymysql
    return pymysql.connect(host="127.0.0.1", port=3306, user="root",
                           password=load_env()["MYSQL_ROOT_PASSWORD"], database="ecommerce")


def mongo_orders():
    from pymongo import MongoClient
    return MongoClient("mongodb://127.0.0.1:27017")["ecommerce"]["orders"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", choices=["mysql", "mongo", "both"], default="both")
    parser.add_argument("--no-verify", action="store_true")
    args = parser.parse_args()
    use_mysql = args.backend in ("mysql", "both")
    use_mongo = args.backend in ("mongo", "both")

    state = {}
    if use_mysql:
        my = mysql_connect()
        cur = my.cursor()
        cur.execute("DELETE FROM orders WHERE id > %s", (SEED_ORDERS,))  # CASCADE nos filhos
        my.commit()
        state["MySQL"] = (cur, None)
    if use_mongo:
        col = mongo_orders()
        removed = col.delete_many({"_id": {"$gt": SEED_ORDERS}}).deleted_count
        print(f"removidos do MongoDB: {removed}")
        state["MongoDB"] = (None, col)
    if args.no_verify:
        return

    report = json.loads((ROOT / "results" / "seed_report.json").read_text(encoding="utf-8"))
    expected = Decimal(report["sum_total_amount"])
    ok = True
    for name, (cur, col) in state.items():
        if cur is not None:
            cur.execute("SELECT COUNT(*), SUM(total_amount) FROM orders")
            n, total = cur.fetchone()
        else:
            agg = list(col.aggregate([{"$group": {"_id": None, "n": {"$sum": 1},
                                                   "total": {"$sum": "$total_amount"}}}]))[0]
            n, total = agg["n"], agg["total"].to_decimal()
        print(f"{name:8} pedidos {n:>8}   soma {total}")
        ok = ok and n == report["orders"] and total == expected
    print("[OK] base identica a carga original" if ok else "[ERRO] base diferente da carga original")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
