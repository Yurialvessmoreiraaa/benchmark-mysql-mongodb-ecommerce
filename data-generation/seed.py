"""
seed.py - geracao deterministica e carga isonomica do MySQL e do MongoDB.

Uso (a partir da raiz do projeto, com o venv ativo):
    python data-generation/seed.py                              # carga completa
    python data-generation/seed.py --users 1000 --orders 5000   # teste rapido
    python data-generation/seed.py --verify-only                # so confere os bancos
"""
import argparse
import json
import random
import sys
import time
import unicodedata
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pymysql
from bson.decimal128 import Decimal128
from faker import Faker
from pymongo import MongoClient

SEED = 42
BATCH_SIZE = 5_000
N_PRODUCTS = 1_000
N_COUPONS = 50
REF_DATE = datetime(2026, 10, 1)  # data fixa: o resultado nao depende do relogio
ROOT = Path(__file__).resolve().parent.parent
PASSWORD_HASH = "$2b$12$" + "x" * 53  # placeholder de 60 caracteres (nao ha senhas reais)

# Tabelas de dominio: as mesmas listas existem no validador do mongo-init.js
ORDER_STATUSES = {1: "pending", 2: "processing", 3: "shipped", 4: "delivered", 5: "cancelled"}
PAYMENT_METHODS = {1: "credit_card", 2: "debit_card", 3: "pix", 4: "boleto"}
PAYMENT_STATUSES = {1: "pending", 2: "approved", 3: "refused", 4: "refunded"}
STATUS_PATH = {1: [1], 2: [1, 2], 3: [1, 2, 3], 4: [1, 2, 3, 4], 5: [1, 5]}
STATUS_NOTES = {1: "Pedido criado", 2: "Pagamento aprovado", 3: "Pedido enviado",
                4: "Pedido entregue", 5: "Pedido cancelado"}

CATALOG = {
    "Eletrônicos": ["Áudio", "Celulares", "Câmeras"],
    "Informática": ["Notebooks", "Periféricos", "Armazenamento"],
    "Casa e Cozinha": ["Eletroportáteis", "Utensílios", "Decoração"],
    "Moda": ["Camisetas", "Calçados", "Acessórios"],
    "Esportes": ["Fitness", "Ciclismo", "Camping"],
    "Beleza": ["Perfumaria", "Cabelos", "Skincare"],
    "Livros": ["Tecnologia", "Ficção", "Negócios"],
    "Brinquedos": ["Jogos", "Pelúcias", "Educativos"],
}
LINES = ["Pro", "Plus", "Lite", "Max", "Eco", "Prime"]
ORDER_NOTES = [None, None, None, "Entregar após 18h", "Deixar com o porteiro", "Presente"]

SQL_LOOKUP = "INSERT INTO {} (id, label) VALUES (%s, %s)"
SQL_CATEGORY = "INSERT INTO product_categories (id, parent_id, name, slug) VALUES (%s,%s,%s,%s)"
SQL_PRODUCT = ("INSERT INTO products (id, category_id, sku, name, description, price, cost_price, "
               "stock_quantity, weight_kg, is_active, created_at, updated_at) "
               "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)")
SQL_COUPON = ("INSERT INTO coupons (id, code, discount_type, discount_value, min_order_amount, "
              "max_uses, used_count, valid_from, valid_until, is_active) "
              "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)")
SQL_USER = ("INSERT INTO users (id, name, email, phone, document_number, password_hash, is_active, "
            "created_at, updated_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)")
SQL_ADDRESS = ("INSERT INTO addresses (id, user_id, street, number, complement, district, city, "
               "state_code, postal_code, country_code, is_default) "
               "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)")
SQL_ORDER = ("INSERT INTO orders (id, user_id, shipping_address_id, coupon_id, status_id, "
             "payment_method_id, payment_status_id, subtotal, discount_amount, shipping_cost, "
             "total_amount, notes, created_at, updated_at) "
             "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)")
SQL_ITEM = ("INSERT INTO order_items (id, order_id, product_id, category_id_snapshot, sku_snapshot, "
            "product_name_snapshot, quantity, unit_price_at_purchase, discount_applied, line_total) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)")
SQL_HISTORY = ("INSERT INTO order_status_history (id, order_id, status_id, changed_at, changed_by, "
               "notes) VALUES (%s,%s,%s,%s,%s,%s)")


def dec(cents):
    """Centavos inteiros -> Decimal com 2 casas (sem float em nenhum momento)."""
    return Decimal(cents).scaleb(-2)


def d128(cents):
    return Decimal128(dec(cents))


def slugify(text):
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return ascii_text.lower().replace(" ", "-")


def load_env():
    env = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            env[key.strip()] = value.strip()
    return env


def bulk(cur, sql, rows):
    for i in range(0, len(rows), BATCH_SIZE):
        cur.executemany(sql, rows[i:i + BATCH_SIZE])


# ----------------------------------------------------------------- dimensoes
def build_catalog():
    categories, leaf = [], {}
    cid = 0
    for root, children in CATALOG.items():
        cid += 1
        root_id = cid
        categories.append((root_id, None, root, slugify(root)))
        for child in children:
            cid += 1
            categories.append((cid, root_id, child, slugify(f"{root}-{child}")))
            leaf[cid] = f"{root} > {child}"
    return categories, leaf


def build_products(rng, leaf):
    leaf_ids = sorted(leaf)
    products = []
    for pid in range(1, N_PRODUCTS + 1):
        cat = rng.choice(leaf_ids)
        child = leaf[cat].split(" > ")[1]
        price = rng.randint(1990, 249900)  # centavos
        products.append({
            "id": pid, "category_id": cat, "sku": f"SKU-{pid:06d}",
            "name": f"{child} {rng.choice(LINES)} {pid:04d}",
            "description": f"Produto sintético da categoria {leaf[cat]}.",
            "price": price, "cost": price * rng.randint(55, 80) // 100,
            "stock": rng.randint(0, 5000), "weight": rng.randint(50, 15000),
            "created": REF_DATE - timedelta(days=rng.randint(730, 1460)),
        })
    return products


def build_coupons(rng):
    coupons = []
    for cid in range(1, N_COUPONS + 1):
        if cid % 2:
            ctype, value = "percentage", rng.choice([5, 10, 15, 20]) * 100  # 10% -> 10.00
        else:
            ctype, value = "fixed", rng.choice([1000, 2000, 5000])
        coupons.append({"id": cid, "code": f"PROMO{cid:02d}", "type": ctype, "value": value,
                        "min": rng.choice([5000, 10000, 20000, 30000])})
    return coupons


def build_users(rng, fake, n_users):
    users, addresses, user_addrs = [], [], []
    addr_id = 0
    for uid in range(1, n_users + 1):
        created = REF_DATE - timedelta(days=rng.randint(730, 1460), seconds=rng.randint(0, 86399))
        users.append({
            "id": uid, "name": fake.name(),
            "email": f"{fake.user_name()}{uid}@{fake.free_email_domain()}",  # uid garante unicidade
            "phone": fake.phone_number(), "document": fake.cpf(), "created": created,
        })
        mine = []
        for k in range(2 if rng.random() < 0.3 else 1):
            addr_id += 1
            addresses.append({
                "id": addr_id, "user_id": uid, "street": fake.street_name(),
                "number": str(fake.building_number()),
                "complement": rng.choice([None, None, "Apto 12", "Casa", "Fundos"]),
                "district": fake.bairro(), "city": fake.city(),
                "state_code": fake.estado_sigla(), "postal_code": fake.postcode(),
                "country_code": "BR", "is_default": 1 if k == 0 else 0,
            })
            mine.append(addr_id)
        user_addrs.append(mine)
    return users, addresses, user_addrs


# -------------------------------------------------------------------- pedidos
class OrderFactory:
    """Gera, para cada pedido, as linhas relacionais e o documento MongoDB equivalente."""

    def __init__(self, rng, n_users, users, addresses, user_addrs, products, coupons, leaf):
        self.rng, self.n_users = rng, n_users
        self.users, self.addresses, self.user_addrs = users, addresses, user_addrs
        self.products, self.coupons, self.leaf = products, coupons, leaf
        self.item_id = 0
        self.history_id = 0
        self.checksum_cents = 0
        self.total_items = 0

    def build(self, first_id, last_id):
        rng = self.rng
        orders, items, history, docs = [], [], [], []
        for oid in range(first_id, last_id + 1):
            uid = rng.randint(1, self.n_users)
            user = self.users[uid - 1]
            addr = self.addresses[rng.choice(self.user_addrs[uid - 1]) - 1]
            created = REF_DATE - timedelta(seconds=rng.randint(0, 730 * 86400))

            subtotal, order_items = 0, []
            for idx in rng.sample(range(len(self.products)), rng.randint(1, 5)):
                p = self.products[idx]
                qty = rng.randint(1, 4)
                line = p["price"] * qty
                subtotal += line
                self.item_id += 1
                order_items.append((self.item_id, p, qty, line))

            coupon, discount = None, 0
            if rng.random() < 0.3:
                c = rng.choice(self.coupons)
                if subtotal >= c["min"]:
                    coupon = c
                    if c["type"] == "percentage":
                        discount = (subtotal * (c["value"] // 100) + 50) // 100
                    else:
                        discount = min(c["value"], subtotal)
            shipping = rng.choice([0, 1500, 2500, 3990])
            total = subtotal - discount + shipping
            self.checksum_cents += total
            self.total_items += len(order_items)

            status_id = rng.choices([1, 2, 3, 4, 5], weights=[10, 10, 15, 55, 10])[0]
            pay_method = rng.randint(1, 4)
            if status_id == 1:
                pay_status = 1
            elif status_id == 5:
                pay_status = rng.choice([3, 4])
            else:
                pay_status = 2
            notes = rng.choice(ORDER_NOTES)

            t = created
            hist_docs = []
            for step, sid in enumerate(STATUS_PATH[status_id]):
                if step > 0:
                    t += timedelta(minutes=rng.randint(5, 2880))
                by = uid if sid == 5 else None  # None = alteracao feita pelo sistema
                self.history_id += 1
                history.append((self.history_id, oid, sid, t, by, STATUS_NOTES[sid]))
                hist_docs.append({"status_id": sid, "status": ORDER_STATUSES[sid],
                                  "changed_at": t, "changed_by": by, "notes": STATUS_NOTES[sid]})
            updated = t

            orders.append((oid, uid, addr["id"], coupon["id"] if coupon else None, status_id,
                           pay_method, pay_status, dec(subtotal), dec(discount), dec(shipping),
                           dec(total), notes, created, updated))

            item_docs = []
            for item_id, p, qty, line in order_items:
                items.append((item_id, oid, p["id"], p["category_id"], p["sku"], p["name"], qty,
                              dec(p["price"]), dec(0), dec(line)))
                item_docs.append({
                    "order_item_id": item_id, "product_id": p["id"], "quantity": qty,
                    "unit_price_at_purchase": d128(p["price"]), "discount_applied": d128(0),
                    "line_total": d128(line),
                    "product_snapshot": {"product_id": p["id"], "category_id": p["category_id"],
                                         "sku": p["sku"], "name": p["name"],
                                         "category": self.leaf[p["category_id"]]},
                })

            doc = {
                "_id": oid, "status": ORDER_STATUSES[status_id],
                "subtotal": d128(subtotal), "discount_amount": d128(discount),
                "shipping_cost": d128(shipping), "total_amount": d128(total), "notes": notes,
                "payment_method": PAYMENT_METHODS[pay_method],
                "payment_status": PAYMENT_STATUSES[pay_status],
                "created_at": created, "updated_at": updated,
                "customer": {
                    "customer_id": uid, "name": user["name"], "email": user["email"],
                    "phone": user["phone"], "document_number": user["document"],
                    "shipping_address": {k: addr[k] for k in (
                        "street", "number", "complement", "district", "city",
                        "state_code", "postal_code", "country_code")},
                },
                "items": item_docs, "status_history": hist_docs,
            }
            if coupon:
                doc["coupon"] = {"code": coupon["code"], "discount_type": coupon["type"],
                                 "discount_value": d128(coupon["value"]),
                                 "min_order_amount": d128(coupon["min"])}
            docs.append(doc)
        return orders, items, history, docs


# ------------------------------------------------------------------- execucao
def reset(my, cur, col):
    cur.execute("SET FOREIGN_KEY_CHECKS = 0")
    for table in ["order_status_history", "order_items", "orders", "coupons", "addresses",
                  "users", "products", "product_categories", "payment_statuses",
                  "payment_methods", "order_statuses"]:
        cur.execute(f"TRUNCATE TABLE {table}")
    cur.execute("SET FOREIGN_KEY_CHECKS = 1")
    my.commit()
    col.delete_many({})


def load_dimensions(my, cur, categories, products, coupons, users, addresses):
    for table, mapping in [("order_statuses", ORDER_STATUSES),
                           ("payment_methods", PAYMENT_METHODS),
                           ("payment_statuses", PAYMENT_STATUSES)]:
        cur.executemany(SQL_LOOKUP.format(table), list(mapping.items()))
    bulk(cur, SQL_CATEGORY, categories)
    bulk(cur, SQL_PRODUCT, [(p["id"], p["category_id"], p["sku"], p["name"], p["description"],
                             dec(p["price"]), dec(p["cost"]), p["stock"], Decimal(p["weight"]).scaleb(-3),
                             1, p["created"], p["created"]) for p in products])
    bulk(cur, SQL_COUPON, [(c["id"], c["code"], c["type"], dec(c["value"]), dec(c["min"]),
                            1_000_000, 0, REF_DATE - timedelta(days=800),
                            REF_DATE + timedelta(days=365), 1) for c in coupons])
    bulk(cur, SQL_USER, [(u["id"], u["name"], u["email"], u["phone"], u["document"], PASSWORD_HASH,
                          1, u["created"], u["created"]) for u in users])
    bulk(cur, SQL_ADDRESS, [(a["id"], a["user_id"], a["street"], a["number"], a["complement"],
                             a["district"], a["city"], a["state_code"], a["postal_code"],
                             a["country_code"], a["is_default"]) for a in addresses])
    my.commit()


def verify(cur, col, expected_cents=None):
    cur.execute("SELECT COUNT(*), SUM(total_amount) FROM orders")
    my_orders, my_total = cur.fetchone()
    cur.execute("SELECT COUNT(*) FROM order_items")
    (my_items,) = cur.fetchone()
    agg = list(col.aggregate([{"$group": {"_id": None, "n": {"$sum": 1},
                                           "total": {"$sum": "$total_amount"},
                                           "items": {"$sum": {"$size": "$items"}}}}]))[0]
    mongo_orders, mongo_total, mongo_items = agg["n"], agg["total"].to_decimal(), agg["items"]

    print("\n=== Verificacao de integridade da amostra ===")
    print(f"{'':16}{'MySQL':>18}{'MongoDB':>18}")
    print(f"{'pedidos':16}{my_orders:>18}{mongo_orders:>18}")
    print(f"{'itens':16}{my_items:>18}{mongo_items:>18}")
    print(f"{'soma total_amount':16}{str(my_total):>18}{str(mongo_total):>18}")
    ok = my_orders == mongo_orders and my_items == mongo_items and my_total == mongo_total
    if expected_cents is not None:
        ok = ok and my_total == dec(expected_cents)
        print(f"{'esperado (Python)':16}{str(dec(expected_cents)):>18}")
    print("[OK] bancos identicos" if ok else "[ERRO] bancos divergentes")
    return ok, {"orders": my_orders, "items": my_items, "sum_total_amount": str(my_total)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--users", type=int, default=100_000)
    parser.add_argument("--orders", type=int, default=500_000)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()

    env = load_env()
    my = pymysql.connect(host="127.0.0.1", port=3306, user="root",
                         password=env["MYSQL_ROOT_PASSWORD"], database="ecommerce",
                         charset="utf8mb4", autocommit=False)
    col = MongoClient("mongodb://127.0.0.1:27017")["ecommerce"]["orders"]
    cur = my.cursor()

    if args.verify_only:
        sys.exit(0 if verify(cur, col)[0] else 1)

    rng = random.Random(SEED)
    Faker.seed(SEED)
    fake = Faker("pt_BR")
    start = time.time()

    print(f"[INFO] gerando dimensoes em memoria ({args.users} clientes)...")
    categories, leaf = build_catalog()
    products = build_products(rng, leaf)
    coupons = build_coupons(rng)
    users, addresses, user_addrs = build_users(rng, fake, args.users)
    print(f"[INFO] dimensoes prontas em {time.time() - start:.0f}s; limpando bancos e carregando...")

    reset(my, cur, col)
    load_dimensions(my, cur, categories, products, coupons, users, addresses)

    factory = OrderFactory(rng, args.users, users, addresses, user_addrs, products, coupons, leaf)
    t_mysql = t_mongo = 0.0
    for n, first in enumerate(range(1, args.orders + 1, BATCH_SIZE)):
        last = min(first + BATCH_SIZE - 1, args.orders)
        orders, items, history, docs = factory.build(first, last)

        t = time.perf_counter()
        cur.executemany(SQL_ORDER, orders)
        cur.executemany(SQL_ITEM, items)
        cur.executemany(SQL_HISTORY, history)
        my.commit()
        t_mysql += time.perf_counter() - t

        t = time.perf_counter()
        col.insert_many(docs, ordered=False)
        t_mongo += time.perf_counter() - t

        if n % 10 == 9 or last == args.orders:
            print(f"[INFO] pedidos {last}/{args.orders} ({last / args.orders:.0%}) "
                  f"- {time.time() - start:.0f}s")

    cur.execute("UPDATE coupons c SET used_count = "
                "(SELECT COUNT(*) FROM orders o WHERE o.coupon_id = c.id)")
    my.commit()

    ok, counts = verify(cur, col, factory.checksum_cents)
    report = {"seed": SEED, "users": args.users, "orders": args.orders, "batch_size": BATCH_SIZE,
              **counts, "mysql_insert_s": round(t_mysql, 1), "mongo_insert_s": round(t_mongo, 1),
              "total_s": round(time.time() - start, 1), "identical": ok}
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "seed_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"[INFO] relatorio salvo em results/seed_report.json ({report['total_s']}s no total)")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
