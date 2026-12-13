"""Interface do padrao Repository: as rotas HTTP so conhecem esta classe."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..schemas import OrderCreate


class OrderRepository(ABC):
    @abstractmethod
    async def start(self) -> None: ...

    @abstractmethod
    async def stop(self) -> None: ...

    @abstractmethod
    async def create_order(self, data: OrderCreate) -> dict:
        """Retorna {"order_id", "status", "total_amount"}. Levanta NotFound ou BusinessError."""

    @abstractmethod
    async def get_order(self, order_id: int) -> dict | None:
        """Pedido completo (cliente, endereco, cupom, itens, historico) ou None."""

    @abstractmethod
    async def list_customer_orders(self, customer_id: int, limit: int) -> list[dict]:
        """Resumos dos pedidos mais recentes do cliente."""

    @abstractmethod
    async def update_status(self, order_id: int, status: str, notes: str | None) -> bool:
        """Muda o status e registra no historico. False se o pedido nao existe."""

    @abstractmethod
    async def delete_order(self, order_id: int) -> bool:
        """Remove o pedido e seus itens/historico. False se nao existe."""
