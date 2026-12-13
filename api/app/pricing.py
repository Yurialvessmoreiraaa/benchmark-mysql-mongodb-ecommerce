"""Regra de precificacao compartilhada: o mesmo codigo roda sobre MySQL e MongoDB."""
from decimal import Decimal, ROUND_HALF_UP

from .domain import BusinessError

CENT = Decimal("0.01")


def price_order(lines, coupon, shipping):
    """lines: [(preco_unitario: Decimal, quantidade: int)].
    coupon: None ou dict com discount_type, discount_value e min_order_amount (Decimal).
    Retorna (totais_por_linha, subtotal, desconto, total)."""
    line_totals = [(price * qty).quantize(CENT) for price, qty in lines]
    subtotal = sum(line_totals, Decimal("0.00"))
    discount = Decimal("0.00")
    if coupon is not None:
        if subtotal < coupon["min_order_amount"]:
            raise BusinessError("pedido abaixo do valor minimo do cupom")
        if coupon["discount_type"] == "percentage":
            discount = (subtotal * coupon["discount_value"] / 100).quantize(CENT, ROUND_HALF_UP)
        else:
            discount = min(coupon["discount_value"], subtotal)
    shipping = shipping.quantize(CENT)
    return line_totals, subtotal, discount, subtotal - discount + shipping
