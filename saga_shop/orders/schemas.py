"""Pydantic-схемы Orders Service."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class OrderItemIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: str = Field(min_length=1, max_length=64)
    quantity: int = Field(ge=1, le=1000)


class AddressIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    city: str = Field(min_length=1, max_length=100)
    street: str = Field(min_length=1, max_length=200)


class AddressOut(BaseModel):
    city: str
    street: str


class OrderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    customer_name: str = Field(min_length=1, max_length=120)
    items: list[OrderItemIn] = Field(min_length=1, max_length=20)
    address: AddressIn


class SagaStepOut(BaseModel):
    step: str
    kind: Literal["forward", "compensation", "result"]
    status: str
    detail: str
    created_at: str


class OrderSummaryOut(BaseModel):
    order_id: str
    customer_name: str
    status: Literal["PENDING", "COMPLETED", "REJECTED", "CANCELLED"]
    reason: str | None
    total_rub: int
    created_at: str
    updated_at: str


class OrderOut(OrderSummaryOut):
    items: list[OrderItemIn]
    address: AddressOut
    steps: list[SagaStepOut]


class ProductOut(BaseModel):
    product_id: str
    name: str
    price_rub: int
    stock: int
