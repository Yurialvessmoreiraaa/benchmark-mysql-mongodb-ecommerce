"""
seed_reference.py - cria no MongoDB as colecoes de referencia (customers, products, coupons)
copiando os dados que ja estao no MySQL. Elas servem apenas para a criacao de pedidos
(POST /orders), que precisa consultar cliente, endereco, produto e cupom nos dois bancos.

Uso (apos o seed.py):  python data-generation/seed_reference.py
"""
from collections import defaultdict
from pathlib import Path

import pymysql
from bson.decimal128 import Decimal128
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parent.parent
BATCH = 5_000


def load_env():
    env = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            env[key.strip()] = value.strip()
    return env


def insert(col, docs):
    for i in range(0, len(docs), BATCH):
        col.insert_many(docs[i:i + BATCH], ordered=False)


def main():
    env = load_env()
    my = pymysql.connect(host="127.0.0.1", port=3306, user="root",
                         password=env["MYSQL_ROOT_PASSWORD"], database="ecommerce",
                         charset="utf8mb4", cursorclass=pymysql.cursors.DictCursor)
    db = MongoClient("mongodb://127.0.0.1:27017")["ecommerce"]
    for name in ("customers", "products", "coupons"):
        db[name].drop()
    cur = my.cursor()

    cur.execute("SELECT id, user_id, street, number, complement, district, city, state_code, "
                "postal_code, country_code FROM addresses ORDER BY id")
    by_user = defaultdict(list)
    for a in cur.fetchall():
        by_user[a["user_id"]].append({
            "address_id": a["id"], "street": a["street"], "number": a["number"],
            "complement": a["complement"], "district": a["district"], "city": a["city"],
            "state_code": a["state_code"], "postal_code": a["postal_code"],
            "country_code": a["country_code"]})
    cur.execute("SELECT id, name, email, phone, document_number FROM users ORDER BY id")
    customers = [{"_id": u["id"], "name": u["name"], "email": u["email"], "phone": u["phone"],
                  "document_number": u["document_number"], "addresses": by_user[u["id"]]}
                 for u in cur.fetchall()]
    insert(db["customers"], customers)

    cur.execute("SELECT p.id, p.category_id, p.sku, p.name, p.price, "
                "CASE WHEN pc.parent_id IS NULL THEN pc.name "
                "ELSE CONCAT(pp.name, ' > ', pc.name) END AS category "
                "FROM products p JOIN product_categories pc ON pc.id = p.category_id "
                "LEFT JOIN product_categories pp ON pp.id = pc.parent_id ORDER BY p.id")
    products = [{"_id": p["id"], "category_id": p["category_id"], "sku": p["sku"],
                 "name": p["name"], "price": Decimal128(p["price"]), "category": p["category"]}
                for p in cur.fetchall()]
    insert(db["products"], products)

    cur.execute("SELECT id, code, discount_type, discount_value, min_order_amount, is_active "
                "FROM coupons ORDER BY id")
    coupons = [{"_id": c["id"], "code": c["code"], "discount_type": c["discount_type"],
                "discount_value": Decimal128(c["discount_value"]),
                "min_order_amount": Decimal128(c["min_order_amount"]),
                "is_active": c["is_active"]} for c in cur.fetchall()]
    insert(db["coupons"], coupons)
    db["coupons"].create_index("code", unique=True, name="uq_code")  # paridade com UNIQUE do MySQL

    cur.execute("SELECT (SELECT COUNT(*) FROM users) u, (SELECT COUNT(*) FROM addresses) a, "
                "(SELECT COUNT(*) FROM products) p, (SELECT COUNT(*) FROM coupons) c")
    ref = cur.fetchone()
    n_addr = sum(len(c["addresses"]) for c in customers)
    print(f"{'':12}{'MySQL':>10}{'MongoDB':>10}")
    print(f"{'clientes':12}{ref['u']:>10}{db['customers'].count_documents({}):>10}")
    print(f"{'enderecos':12}{ref['a']:>10}{n_addr:>10}")
    print(f"{'produtos':12}{ref['p']:>10}{db['products'].count_documents({}):>10}")
    print(f"{'cupons':12}{ref['c']:>10}{db['coupons'].count_documents({}):>10}")
    ok = (ref["u"] == len(customers) and ref["a"] == n_addr
          and ref["p"] == len(products) and ref["c"] == len(coupons))
    print("[OK] colecoes de referencia identicas ao MySQL" if ok else "[ERRO] divergencia")


if __name__ == "__main__":
    main()
