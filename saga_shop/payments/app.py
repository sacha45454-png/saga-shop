"""HTTP-сервис платежей (Payments Service)."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from ..common import env_int, env_str
from .store import PaymentNotFound, PaymentsStore, RefundNotAllowed


class PaymentCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: str = Field(min_length=3, max_length=80)
    amount_rub: int = Field(ge=1, le=10_000_000)
    currency: str = Field(default="RUB", min_length=3, max_length=3)


def create_app(db_path: str | None = None, limit_rub: int | None = None) -> FastAPI:
    raw_db = db_path or env_str("PAYMENTS_DB_PATH", "/data/payments.db")
    resolved_limit = limit_rub if limit_rub is not None else env_int("PAYMENT_LIMIT_RUB", 50_000)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        store = PaymentsStore(raw_db, resolved_limit)
        store.initialize()
        app.state.store = store
        yield

    app = FastAPI(
        title="SagaShop · Payments Service",
        description=(
            "Платежи: авторизация и компенсирующий возврат. Своя БД payments.db. "
            "Платежи выше PAYMENT_LIMIT_RUB отклоняются (имитация отказа банка)."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    @app.get("/health", tags=["service"])
    def health() -> dict:
        return {"status": "ok", "service": "payments"}

    @app.get("/payments/{order_id}", tags=["payments"])
    def get_payment(order_id: str, request: Request) -> dict:
        payment = request.app.state.store.get(order_id)
        if payment is None:
            raise HTTPException(
                status_code=404,
                detail={"code": "payment_not_found", "message": "Платёж для заказа не найден"},
            )
        return payment

    @app.post("/payments", status_code=201, tags=["payments"])
    def authorize(payload: PaymentCreateIn, request: Request) -> dict:
        return request.app.state.store.authorize(
            payload.order_id, payload.amount_rub, payload.currency
        )

    @app.post("/payments/{order_id}/refund", tags=["payments"])
    def refund(order_id: str, request: Request) -> dict:
        try:
            return request.app.state.store.refund(order_id)
        except PaymentNotFound as exc:
            raise HTTPException(
                status_code=404,
                detail={"code": "payment_not_found", "message": "Платёж для заказа не найден"},
            ) from exc
        except RefundNotAllowed as exc:
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "refund_not_allowed",
                    "message": "Отклонённый платёж нельзя вернуть: деньги не списывались",
                },
            ) from exc

    return app


app = create_app()
