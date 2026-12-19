"""HTTP-сервис склада (Inventory Service)."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from .store import (
    InsufficientStock,
    InventoryStore,
    ProductNotFound,
    ReservationNotFound,
)


class ReservationItemIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: str = Field(min_length=1, max_length=64)
    quantity: int = Field(ge=1, le=1000)


class ReservationCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: str = Field(min_length=3, max_length=80)
    items: list[ReservationItemIn] = Field(min_length=1, max_length=20)


def create_app(db_path: str | None = None) -> FastAPI:
    resolved_db = db_path or os.getenv("INVENTORY_DB_PATH", "/data/inventory.db")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        store = InventoryStore(resolved_db)
        store.initialize()
        app.state.store = store
        yield

    app = FastAPI(
        title="SagaShop · Inventory Service",
        description="Склад: каталог, резервы и компенсация резервов. Своя БД inventory.db.",
        version="1.0.0",
        lifespan=lifespan,
    )

    @app.get("/health", tags=["service"])
    def health() -> dict:
        return {"status": "ok", "service": "inventory"}

    @app.get("/inventory/products", tags=["inventory"])
    def list_products(request: Request) -> list[dict]:
        return request.app.state.store.list_products()

    @app.get("/inventory/reservations/{order_id}", tags=["inventory"])
    def get_reservation(order_id: str, request: Request) -> dict:
        reservation = request.app.state.store.get_reservation(order_id)
        if reservation is None:
            raise HTTPException(
                status_code=404,
                detail={"code": "reservation_not_found", "message": "Резерв для заказа не найден"},
            )
        return reservation

    @app.post("/inventory/reservations", status_code=201, tags=["inventory"])
    def reserve(payload: ReservationCreateIn, request: Request) -> dict:
        try:
            return request.app.state.store.reserve(
                payload.order_id,
                [item.model_dump() for item in payload.items],
            )
        except ProductNotFound as exc:
            raise HTTPException(
                status_code=404,
                detail={
                    "code": "product_not_found",
                    "product_id": exc.product_id,
                    "message": f"Товар {exc.product_id} отсутствует в каталоге",
                },
            ) from exc
        except InsufficientStock as exc:
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "insufficient_stock",
                    "product_id": exc.product_id,
                    "requested": exc.requested,
                    "available": exc.available,
                    "message": (
                        f"Недостаточно товара «{exc.name}»: запрошено {exc.requested}, "
                        f"на складе {exc.available}"
                    ),
                },
            ) from exc

    @app.post("/inventory/reservations/{order_id}/release", tags=["inventory"])
    def release(order_id: str, request: Request) -> dict:
        try:
            return request.app.state.store.release(order_id)
        except ReservationNotFound as exc:
            raise HTTPException(
                status_code=404,
                detail={
                    "code": "reservation_not_found",
                    "message": "Резерв для заказа не найден — компенсировать нечего",
                },
            ) from exc

    return app


app = create_app()
