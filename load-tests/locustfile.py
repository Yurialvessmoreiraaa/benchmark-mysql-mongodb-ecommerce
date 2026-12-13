"""
locustfile.py - cenario de carga unico, usado identicamente nos dois bancos.
Somente o --host muda (porta 8001 = MySQL, 8002 = MongoDB).

Mix de operacoes (pesos): 50 GET pedido | 25 GET pedidos do cliente | 12 POST pedido |
                           8 PATCH status | 5 DELETE pedido
PATCH e DELETE atuam apenas em pedidos criados pelo proprio usuario virtual, para que a
carga base (pedidos 1..500000) permaneca identica entre os ensaios.
Cada usuario virtual usa um gerador aleatorio proprio, com semente fixa: a sequencia de
requisicoes de cada usuario e a mesma nos dois bancos.
"""
import csv
import itertools
import json
import random
from pathlib import Path

from locust import FastHttpUser, between, task

SEED = 42
N_ORDERS = 500_000
N_CUSTOMERS = 100_000
N_PRODUCTS = 1_000
N_COUPONS = 50
METHODS = ["credit_card", "debit_card", "pix", "boleto"]
NEW_STATUSES = ["processing", "shipped", "delivered", "cancelled"]


def load_addresses():
    """customer_id -> id de um endereco desse cliente (gerado por make_test_data.py)."""
    path = Path(__file__).with_name("customer_addresses.csv")
    with path.open(encoding="utf-8") as f:
        rows = list(csv.reader(f))[1:]
    return {int(customer): int(address) for customer, address in rows}


ADDRESS_OF = load_addresses()
_user_numbers = itertools.count(1)


class ShopUser(FastHttpUser):  # cliente HTTP leve: o gerador nao pode ser o gargalo
    wait_time = between(0.1, 0.5)  # tempo de "reflexao" do usuario, em segundos

    def on_start(self):
        self.rng = random.Random(SEED * 1000 + next(_user_numbers))
        self.created = []  # ids dos pedidos criados por este usuario

    @task(50)
    def get_order(self):
        order_id = self.rng.randint(1, N_ORDERS)
        self.client.get(f"/orders/{order_id}", name="GET /orders/[id]")

    @task(25)
    def list_customer_orders(self):
        customer_id = self.rng.randint(1, N_CUSTOMERS)
        self.client.get(f"/customers/{customer_id}/orders?limit=10",
                        name="GET /customers/[id]/orders")

    @task(12)
    def create_order(self):
        customer_id = self.rng.randint(1, N_CUSTOMERS)
        items = [{"product_id": self.rng.randint(1, N_PRODUCTS),
                  "quantity": self.rng.randint(1, 4)}
                 for _ in range(self.rng.randint(1, 5))]
        body = {"customer_id": customer_id, "shipping_address_id": ADDRESS_OF[customer_id],
                "items": items, "payment_method": self.rng.choice(METHODS)}
        if self.rng.random() < 0.2:
            body["coupon_code"] = f"PROMO{self.rng.randint(1, N_COUPONS):02d}"
        with self.client.post("/orders", json=body, name="POST /orders",
                              catch_response=True) as response:
            if response.status_code == 201:
                self.created.append(json.loads(response.text)["order_id"])
                response.success()
            elif response.status_code == 422 and "cupom" in response.text:
                response.success()  # pedido abaixo do minimo do cupom: resposta esperada
            else:
                response.failure(f"HTTP {response.status_code}")

    @task(8)
    def update_status(self):
        if not self.created:
            return
        order_id = self.rng.choice(self.created)
        self.client.patch(f"/orders/{order_id}/status",
                          json={"status": self.rng.choice(NEW_STATUSES)},
                          name="PATCH /orders/[id]/status")

    @task(5)
    def delete_order(self):
        if not self.created:
            return
        order_id = self.created.pop(self.rng.randrange(len(self.created)))
        self.client.delete(f"/orders/{order_id}", name="DELETE /orders/[id]")
