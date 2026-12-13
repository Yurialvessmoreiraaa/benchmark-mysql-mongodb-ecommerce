"""Repositorio MongoDB: pedido como documento aninhado. Ler um pedido e um find_one."""
from __future__ import annotations

import os

from bson.decimal128 import Decimal128
from pymongo import AsyncMongoClient

from .. import config
from ..domain import NotFound, ORDER_STATUS_IDS, utcnow
from ..ids import IdGenerator
from ..pricing import CENT, price_order
from .base import OrderRepository


def _from_doc(doc):
    """Converte o documento BSON no mesmo formato de dicionario do MySQL.
    Apenas os Decimal128 precisam ser convertidos; o restante ja chega como tipos Python."""
    coupon = doc.get("coupon")
    return {
        "order_id": doc["_id"], "status": doc["status"],
        "subtotal": doc["subtotal"].to_decimal(),
        "discount_amount": doc["discount_amount"].to_decimal(),
        "shipping_cost": doc["shipping_cost"].to_decimal(),
        "total_amount": doc["total_amount"].to_decimal(),
        "notes": doc["notes"], "payment_method": doc["payment_method"],
        "payment_status": doc["payment_status"],
        "created_at": doc["created_at"], "updated_at": doc["updated_at"],
        "customer": doc["customer"],
        "coupon": ({**coupon, "discount_value": coupon["discount_value"].to_decimal(),
                    "min_order_amount": coupon["min_order_amount"].to_decimal()}
                   if coupon else None),
        "items": [{**it,
                   "unit_price_at_purchase": it["unit_price_at_purchase"].to_decimal(),
                   "discount_applied": it["discount_applied"].to_decimal(),
                   "line_total": it["line_total"].to_decimal()} for it in doc["items"]],
        "status_history": doc["status_history"],
    }


class MongoOrderRepository(OrderRepository):
    async def start(self):
        # w=1 + journal=True: confirmacao so apos gravar o journal em disco,
        # equivalente a innodb_flush_log_at_trx_commit=1 do MySQL.
        self.client = AsyncMongoClient(config.MONGO_URI, maxPoolSize=config.POOL_SIZE,
                                       minPoolSize=config.POOL_MIN, w=1, journal=True)
        db = self.client[config.MONGO_DB]
        self.orders, self.customers = db["orders"], db["customers"]
        self.products, self.coupons = db["products"], db["coupons"]
        await self.client.admin.command("ping")

        # O MongoDB nao tem AUTO_INCREMENT: a aplicacao gera os ids (ver ids.py),
        # de forma segura para varios workers e sem ida ao banco.
        self._ids = IdGenerator(node=os.getpid())

    async def stop(self):
        await self.client.close()

    async def get_order(self, order_id):
        doc = await self.orders.find_one({"_id": order_id})
        return _from_doc(doc) if doc else None

    async def list_customer_orders(self, customer_id, limit):
        cursor = self.orders.find({"customer.customer_id": customer_id},
                                  projection={"status": 1, "total_amount": 1, "created_at": 1}
                                  ).sort("created_at", -1).limit(limit)
        return [{"order_id": d["_id"], "status": d["status"],
                 "total_amount": d["total_amount"].to_decimal(), "created_at": d["created_at"]}
                for d in await cursor.to_list(length=limit)]

    async def create_order(self, data):
        customer = await self.customers.find_one({"_id": data.customer_id})
        if customer is None:
            raise NotFound("cliente ou endereco nao encontrado")
        address = next((a for a in customer["addresses"]
                        if a["address_id"] == data.shipping_address_id), None)
        if address is None:
            raise NotFound("cliente ou endereco nao encontrado")

        ids = [i.product_id for i in data.items]
        found = await self.products.find({"_id": {"$in": ids}}).to_list(length=len(ids))
        products = {p["_id"]: p for p in found}
        if len(products) != len(set(ids)):
            raise NotFound("produto nao encontrado")

        coupon_doc, coupon = None, None
        if data.coupon_code:
            coupon_doc = await self.coupons.find_one({"code": data.coupon_code, "is_active": 1})
            if coupon_doc is None:
                raise NotFound("cupom nao encontrado")
            coupon = {"discount_type": coupon_doc["discount_type"],
                      "discount_value": coupon_doc["discount_value"].to_decimal(),
                      "min_order_amount": coupon_doc["min_order_amount"].to_decimal()}

        lines = [(products[i.product_id]["price"].to_decimal(), i.quantity) for i in data.items]
        line_totals, subtotal, discount, total = price_order(lines, coupon, data.shipping_cost)

        now = utcnow()
        order_id = self._ids.next()
        items = []
        for item, line_total in zip(data.items, line_totals):
            p = products[item.product_id]
            items.append({
                "order_item_id": self._ids.next(), "product_id": p["_id"],
                "quantity": item.quantity, "unit_price_at_purchase": p["price"],
                "discount_applied": Decimal128("0.00"), "line_total": Decimal128(line_total),
                "product_snapshot": {"product_id": p["_id"], "category_id": p["category_id"],
                                     "sku": p["sku"], "name": p["name"],
                                     "category": p["category"]}})
        doc = {
            "_id": order_id, "status": "pending", "subtotal": Decimal128(subtotal),
            "discount_amount": Decimal128(discount),
            "shipping_cost": Decimal128(data.shipping_cost.quantize(CENT)),
            "total_amount": Decimal128(total), "notes": data.notes,
            "payment_method": data.payment_method, "payment_status": "pending",
            "created_at": now, "updated_at": now,
            "customer": {
                "customer_id": customer["_id"], "name": customer["name"],
                "email": customer["email"], "phone": customer["phone"],
                "document_number": customer["document_number"],
                "shipping_address": {k: address[k] for k in (
                    "street", "number", "complement", "district", "city",
                    "state_code", "postal_code", "country_code")}},
            "items": items,
            "status_history": [{"status_id": ORDER_STATUS_IDS["pending"], "status": "pending",
                                "changed_at": now, "changed_by": None, "notes": "Pedido criado"}],
        }
        if coupon_doc:
            doc["coupon"] = {"code": coupon_doc["code"],
                             "discount_type": coupon_doc["discount_type"],
                             "discount_value": coupon_doc["discount_value"],
                             "min_order_amount": coupon_doc["min_order_amount"]}
        await self.orders.insert_one(doc)
        return {"order_id": order_id, "status": "pending", "total_amount": total}

    async def update_status(self, order_id, status, notes):
        now = utcnow()
        result = await self.orders.update_one(
            {"_id": order_id},
            {"$set": {"status": status, "updated_at": now},
             "$push": {"status_history": {"status_id": ORDER_STATUS_IDS[status], "status": status,
                                          "changed_at": now, "changed_by": None,
                                          "notes": notes}}})
        return result.matched_count > 0

    async def delete_order(self, order_id):
        result = await self.orders.delete_one({"_id": order_id})
        return result.deleted_count > 0
