"""Gera load-tests/customer_addresses.csv (um endereco valido por cliente) a partir do MySQL.
Uso: python load-tests/make_test_data.py"""
import csv
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parent.parent


def load_env():
    env = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            env[key.strip()] = value.strip()
    return env


def main():
    my = pymysql.connect(host="127.0.0.1", port=3306, user="root",
                         password=load_env()["MYSQL_ROOT_PASSWORD"], database="ecommerce")
    cur = my.cursor()
    cur.execute("SELECT user_id, MIN(id) FROM addresses GROUP BY user_id ORDER BY user_id")
    rows = cur.fetchall()
    out = Path(__file__).with_name("customer_addresses.csv")
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["customer_id", "address_id"])
        writer.writerows(rows)
    print(f"[OK] {len(rows)} clientes gravados em {out.name}")


if __name__ == "__main__":
    main()
