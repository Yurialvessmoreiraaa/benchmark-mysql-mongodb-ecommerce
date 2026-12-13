"""Contratos HTTP (Pydantic). Os dois bancos usam exatamente os mesmos modelos."""
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

OrderStatus = Literal["pending", "processing", "shipped", "delivered", "cancelled"]
PaymentMethod = Literal["credit_card", "debit_card", "pix", "boleto"]


# ---- entrada
class OrderItemIn(BaseModel):
    product_id: int = Field(ge=1)
    quantity: int = Field(ge=1, le=100)


class OrderCreate(BaseModel):
    customer_id: int = Field(ge=1)
    shipping_address_id: int = Field(ge=1)
    items: list[OrderItemIn] = Field(min_length=1, max_length=10)
    payment_method: PaymentMethod
    coupon_code: str | None = None
    shipping_cost: Decimal = Field(default=Decimal("15.00"), ge=0, max_digits=10, decimal_places=2)
    notes: str | None = Field(default=None, max_length=255)


class StatusChange(BaseModel):
    status: OrderStatus
    notes: str | None = Field(default=None, max_length=255)


# ---- saida
class Address(BaseModel):
    street: str
    number: str
    complement: str | None
    district: str
    city: str
    state_code: str
    postal_code: str
    country_code: str


class Customer(BaseModel):
    customer_id: int
    name: str
    email: str
    phone: str
    document_number: str
    shipping_address: Address


class Coupon(BaseModel):
    code: str
    discount_type: str
    discount_value: Decimal
    min_order_amount: Decimal


class ProductSnapshot(BaseModel):
    product_id: int
    category_id: int
    sku: str
    name: str
    category: str


class OrderItem(BaseModel):
    order_item_id: int
    product_id: int
    quantity: int
    unit_price_at_purchase: Decimal
    discount_applied: Decimal
    line_total: Decimal
    product_snapshot: ProductSnapshot


class StatusEntry(BaseModel):
    status_id: int
    status: str
    changed_at: datetime
    changed_by: int | None
    notes: str | None


class OrderOut(BaseModel):
    order_id: int
    status: str
    subtotal: Decimal
    discount_amount: Decimal
    shipping_cost: Decimal
    total_amount: Decimal
    notes: str | None
    payment_method: str
    payment_status: str
    created_at: datetime
    updated_at: datetime
    customer: Customer
    coupon: Coupon | None
    items: list[OrderItem]
    status_history: list[StatusEntry]


class OrderSummary(BaseModel):
    order_id: int
    status: str
    total_amount: Decimal
    created_at: datetime


class OrderCreated(BaseModel):
    order_id: int
    status: str
    total_amount: Decimal


class StatusChanged(BaseModel):
    order_id: int
    status: str
