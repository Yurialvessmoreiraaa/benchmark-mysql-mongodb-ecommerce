"""Repositorio MySQL: modelo relacional em 3FN. Remontar um pedido exige JOINs."""
from __future__ import annotations

import aiomysql
from pymysql.constants import CLIENT

from .. import config
from ..domain import (NotFound, ORDER_STATUS_IDS, PAYMENT_METHOD_IDS,
                      PENDING_PAYMENT_STATUS_ID, utcnow)
from ..pricing import price_order
from .base import OrderRepository

# Consulta 1: cabecalho do pedido com 6 JOINs (status, pagamento, cliente, endereco, cupom)
HEADER_SQL = """
SELECT o.id AS order_id, os.label AS status, o.subtotal, o.discount_amount, o.shipping_cost,
       o.total_amount, o.notes, pm.label AS payment_method, ps.label AS payment_status,
       o.created_at, o.updated_at,
       u.id AS customer_id, u.name AS customer_name, u.email AS customer_email,
       u.phone AS customer_phone, u.document_number,
       a.street, a.number, a.complement, a.district, a.city, a.state_code,
       a.postal_code, a.country_code,
       c.code AS coupon_code, c.discount_type, c.discount_value, c.min_order_amount
FROM orders o
JOIN order_statuses os   ON os.id = o.status_id
JOIN payment_methods pm  ON pm.id = o.payment_method_id
JOIN payment_statuses ps ON ps.id = o.payment_status_id
JOIN users u             ON u.id  = o.user_id
JOIN addresses a         ON a.id  = o.shipping_address_id
LEFT JOIN coupons c      ON c.id  = o.coupon_id
WHERE o.id = %s
"""

# Consulta 2: itens, com a hierarquia de categorias (auto-juncao de product_categories)
ITEMS_SQL = """
SELECT oi.id AS order_item_id, oi.product_id, oi.quantity, oi.unit_price_at_purchase,
       oi.discount_applied, oi.line_total,
       oi.category_id_snapshot AS category_id, oi.sku_snapshot AS sku,
       oi.product_name_snapshot AS name,
       CASE WHEN pc.parent_id IS NULL THEN pc.name
            ELSE CONCAT(pp.name, ' > ', pc.name) END AS category
FROM order_items oi
JOIN product_categories pc      ON pc.id = oi.category_id_snapshot
LEFT JOIN product_categories pp ON pp.id = pc.parent_id
WHERE oi.order_id = %s
ORDER BY oi.id
"""

# Consulta 3: historico de status
HISTORY_SQL = """
SELECT h.status_id, s.label AS status, h.changed_at, h.changed_by, h.notes
FROM order_status_history h
JOIN order_statuses s ON s.id = h.status_id
WHERE h.order_id = %s
ORDER BY h.id
"""

LIST_SQL = """
SELECT o.id AS order_id, os.label AS status, o.total_amount, o.created_at
FROM orders o
JOIN order_statuses os ON os.id = o.status_id
WHERE o.user_id = %s
ORDER BY o.created_at DESC
LIMIT %s
"""

INSERT_ORDER = ("INSERT INTO orders (user_id, shipping_address_id, coupon_id, status_id, "
                "payment_method_id, payment_status_id, subtotal, discount_amount, shipping_cost, "
                "total_amount, notes, created_at, updated_at) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)")
INSERT_ITEM = ("INSERT INTO order_items (order_id, product_id, category_id_snapshot, sku_snapshot, "
               "product_name_snapshot, quantity, unit_price_at_purchase, discount_applied, "
               "line_total) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)")
INSERT_HISTORY = ("INSERT INTO order_status_history (order_id, status_id, changed_at, changed_by, "
                  "notes) VALUES (%s,%s,%s,%s,%s)")


def _assemble(h, items, history):
    """Remonta o pedido normalizado no mesmo formato de dicionario do MongoDB."""
    coupon = None
    if h["coupon_code"] is not None:
        coupon = {"code": h["coupon_code"], "discount_type": h["discount_type"],
                  "discount_value": h["discount_value"], "min_order_amount": h["min_order_amount"]}
    return {
        "order_id": h["order_id"], "status": h["status"], "subtotal": h["subtotal"],
        "discount_amount": h["discount_amount"], "shipping_cost": h["shipping_cost"],
        "total_amount": h["total_amount"], "notes": h["notes"],
        "payment_method": h["payment_method"], "payment_status": h["payment_status"],
        "created_at": h["created_at"], "updated_at": h["updated_at"],
        "customer": {
            "customer_id": h["customer_id"], "name": h["customer_name"],
            "email": h["customer_email"], "phone": h["customer_phone"],
            "document_number": h["document_number"],
            "shipping_address": {
                "street": h["street"], "number": h["number"], "complement": h["complement"],
                "district": h["district"], "city": h["city"], "state_code": h["state_code"],
                "postal_code": h["postal_code"], "country_code": h["country_code"]},
        },
        "coupon": coupon,
        "items": [{
            "order_item_id": i["order_item_id"], "product_id": i["product_id"],
            "quantity": i["quantity"], "unit_price_at_purchase": i["unit_price_at_purchase"],
            "discount_applied": i["discount_applied"], "line_total": i["line_total"],
            "product_snapshot": {"product_id": i["product_id"], "category_id": i["category_id"],
                                 "sku": i["sku"], "name": i["name"], "category": i["category"]},
        } for i in items],
        "status_history": list(history),
    }


class MySQLOrderRepository(OrderRepository):
    async def start(self):
        self.pool = await aiomysql.create_pool(
            host=config.MYSQL_HOST, port=config.MYSQL_PORT, user=config.MYSQL_USER,
            password=config.MYSQL_PASSWORD, db=config.MYSQL_DB, charset="utf8mb4",
            minsize=config.POOL_MIN, maxsize=config.POOL_SIZE, autocommit=True,
            cursorclass=aiomysql.DictCursor,
            client_flag=CLIENT.FOUND_ROWS)  # rowcount = linhas casadas, nao so alteradas

    async def stop(self):
        self.pool.close()
        await self.pool.wait_closed()

    async def get_order(self, order_id):
        async with self.pool.acquire() as conn, conn.cursor() as cur:
            await cur.execute(HEADER_SQL, (order_id,))
            header = await cur.fetchone()
            if header is None:
                return None
            await cur.execute(ITEMS_SQL, (order_id,))
            items = await cur.fetchall()
            await cur.execute(HISTORY_SQL, (order_id,))
            history = await cur.fetchall()
        return _assemble(header, items, history)

    async def list_customer_orders(self, customer_id, limit):
        async with self.pool.acquire() as conn, conn.cursor() as cur:
            await cur.execute(LIST_SQL, (customer_id, limit))
            return list(await cur.fetchall())

    async def create_order(self, data):
        async with self.pool.acquire() as conn, conn.cursor() as cur:
            await cur.execute("SELECT 1 AS ok FROM addresses WHERE id = %s AND user_id = %s",
                              (data.shipping_address_id, data.customer_id))
            if await cur.fetchone() is None:
                raise NotFound("cliente ou endereco nao encontrado")

            ids = [i.product_id for i in data.items]
            marks = ",".join(["%s"] * len(ids))
            await cur.execute(f"SELECT id, category_id, sku, name, price FROM products "
                              f"WHERE id IN ({marks})", ids)
            products = {r["id"]: r for r in await cur.fetchall()}
            if len(products) != len(set(ids)):
                raise NotFound("produto nao encontrado")

            coupon = None
            if data.coupon_code:
                await cur.execute("SELECT id, discount_type, discount_value, min_order_amount "
                                  "FROM coupons WHERE code = %s AND is_active = 1",
                                  (data.coupon_code,))
                coupon = await cur.fetchone()
                if coupon is None:
                    raise NotFound("cupom nao encontrado")

            lines = [(products[i.product_id]["price"], i.quantity) for i in data.items]
            line_totals, subtotal, discount, total = price_order(lines, coupon, data.shipping_cost)
            now = utcnow()

            await conn.begin()
            try:
                await cur.execute(INSERT_ORDER, (
                    data.customer_id, data.shipping_address_id, coupon["id"] if coupon else None,
                    ORDER_STATUS_IDS["pending"], PAYMENT_METHOD_IDS[data.payment_method],
                    PENDING_PAYMENT_STATUS_ID, subtotal, discount, data.shipping_cost,
                    total, data.notes, now, now))
                order_id = cur.lastrowid
                await cur.executemany(INSERT_ITEM, [
                    (order_id, i.product_id, products[i.product_id]["category_id"],
                     products[i.product_id]["sku"], products[i.product_id]["name"], i.quantity,
                     products[i.product_id]["price"], 0, line_total)
                    for i, line_total in zip(data.items, line_totals)])
                await cur.execute(INSERT_HISTORY, (order_id, ORDER_STATUS_IDS["pending"], now,
                                                   None, "Pedido criado"))
                await conn.commit()
            except Exception:
                await conn.rollback()
                raise
        return {"order_id": order_id, "status": "pending", "total_amount": total}

    async def update_status(self, order_id, status, notes):
        now = utcnow()
        async with self.pool.acquire() as conn, conn.cursor() as cur:
            await conn.begin()
            try:
                await cur.execute("UPDATE orders SET status_id = %s, updated_at = %s WHERE id = %s",
                                  (ORDER_STATUS_IDS[status], now, order_id))
                if cur.rowcount == 0:
                    await conn.rollback()
                    return False
                await cur.execute(INSERT_HISTORY, (order_id, ORDER_STATUS_IDS[status], now,
                                                   None, notes))
                await conn.commit()
            except Exception:
                await conn.rollback()
                raise
        return True

    async def delete_order(self, order_id):
        async with self.pool.acquire() as conn, conn.cursor() as cur:
            await cur.execute("DELETE FROM orders WHERE id = %s", (order_id,))  # CASCADE
            return cur.rowcount > 0
