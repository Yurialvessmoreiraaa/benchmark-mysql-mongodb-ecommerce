"""Constantes de dominio, excecoes e utilitarios compartilhados pelos dois repositorios."""
from datetime import datetime, timezone

# Mesmos ids carregados pelo seed.py nas tabelas de dominio do MySQL
ORDER_STATUS_IDS = {"pending": 1, "processing": 2, "shipped": 3, "delivered": 4, "cancelled": 5}
PAYMENT_METHOD_IDS = {"credit_card": 1, "debit_card": 2, "pix": 3, "boleto": 4}
PENDING_PAYMENT_STATUS_ID = 1


class NotFound(Exception):
    """Entidade referenciada nao existe (pedido, cliente, endereco, produto ou cupom)."""


class BusinessError(Exception):
    """Regra de negocio violada (por exemplo, valor minimo do cupom)."""


def utcnow():
    """UTC sem fuso e sem microssegundos, igual aos dados gerados pelo seed."""
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
