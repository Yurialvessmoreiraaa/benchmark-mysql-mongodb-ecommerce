"""
warmup.py - pre-aquecimento controlado do cache dos bancos.

Le todos os dados e indices, para que cada ensaio comece com o cache cheio nos DOIS bancos
(o conjunto de dados cabe nos 4 GB de cache de cada motor). Sem isso, o estado inicial do
cache dependeria de qual leitura aconteceu antes (por exemplo, a conferencia da soma le a
colecao inteira do MongoDB, mas so a tabela orders do MySQL).

Uso:  python load-tests/warmup.py --backend mysql|mongo|both
"""
import argparse
import time
from pathlib import Path

import pymysql
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parent.parent


def load_env():
    env = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            env[key.strip()] = value.strip()
    return env


def warm_mysql():
    my = pymysql.connect(host="127.0.0.1", port=3306, user="root",
                         password=load_env()["MYSQL_ROOT_PASSWORD"], database="ecommerce")
    cur = my.cursor()
    # Cada indice (PRIMARY = dados da tabela; os demais = indices das chaves estrangeiras)
    cur.execute("SELECT DISTINCT table_name, index_name FROM information_schema.statistics "
                "WHERE table_schema = 'ecommerce' ORDER BY table_name, index_name")
    pairs = cur.fetchall()
    start = time.time()
    for table, index in pairs:
        cur.execute(f"SELECT COUNT(*) FROM `{table}` FORCE INDEX (`{index}`)")
        cur.fetchall()
    print(f"[warm-up] MySQL: {len(pairs)} indices lidos em {time.time() - start:.1f}s")


def warm_mongo():
    db = MongoClient("mongodb://127.0.0.1:27017")["ecommerce"]
    start = time.time()
    list(db["orders"].aggregate([{"$group": {"_id": None, "s": {"$sum": "$total_amount"}}}]))
    db["orders"].count_documents({"customer.customer_id": {"$gte": 0}}, hint="idx_customer_id")
    list(db["customers"].aggregate([{"$group": {"_id": None, "n": {"$sum": {"$size": "$addresses"}}}}]))
    list(db["products"].aggregate([{"$group": {"_id": None, "s": {"$sum": "$price"}}}]))
    db["coupons"].count_documents({})
    print(f"[warm-up] MongoDB: colecoes lidas em {time.time() - start:.1f}s")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", choices=["mysql", "mongo", "both"], default="both")
    args = parser.parse_args()
    if args.backend in ("mysql", "both"):
        warm_mysql()
    if args.backend in ("mongo", "both"):
        warm_mongo()


if __name__ == "__main__":
    main()
