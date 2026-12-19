"""Orders Service: оркестратор Saga, REST API и веб-панель наблюдения."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse

from ..common import env_float, env_str
from .orchestrator import OrderOrchestrator
from .schemas import OrderCreate, OrderOut, OrderSummaryOut, ProductOut
from .store import OrdersStore

STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app(
    db_path: str | None = None,
    inventory_url: str | None = None,
    payments_url: str | None = None,
    shipping_url: str | None = None,
    timeout: float | None = None,
) -> FastAPI:
    resolved_db = db_path or env_str("ORDERS_DB_PATH", "/data/orders.db")
    resolved_inventory = inventory_url or env_str("INVENTORY_URL", "http://127.0.0.1:8002")
    resolved_payments = payments_url or env_str("PAYMENTS_URL", "http://127.0.0.1:8003")
    resolved_shipping = shipping_url or env_str("SHIPPING_URL", "http://127.0.0.1:8004")
    resolved_timeout = (
        timeout if timeout is not None else env_float("ORCHESTRATOR_TIMEOUT_SECONDS", 5.0)
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        store = OrdersStore(resolved_db)
        store.initialize()
        orchestrator = OrderOrchestrator(
            store=store,
            inventory_url=resolved_inventory,
            payments_url=resolved_payments,
            shipping_url=resolved_shipping,
            timeout=resolved_timeout,
        )
        app.state.store = store
        app.state.orchestrator = orchestrator
        try:
            yield
        finally:
            await orchestrator.aclose()

    app = FastAPI(
        title="SagaShop · Orders (Saga Orchestrator)",
        description=(
            "Оформление заказа через оркестрированную Saga: склад → оплата → доставка "
            "с компенсациями при отказе. Своя БД orders.db."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    @app.get("/health", tags=["service"])
    def health() -> dict:
        return {"status": "ok", "service": "orders"}

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html", media_type="text/html; charset=utf-8")

    @app.get("/api/products", response_model=list[ProductOut], tags=["catalog"])
    async def products(request: Request) -> list[dict]:
        try:
            return await request.app.state.orchestrator.list_products()
        except (httpx.HTTPError, ValueError) as exc:
            raise HTTPException(
                status_code=503,
                detail={
                    "code": "inventory_unavailable",
                    "message": "Склад временно недоступен",
                },
            ) from exc

    @app.post("/api/orders", status_code=201, response_model=OrderOut, tags=["orders"])
    async def create_order(payload: OrderCreate, request: Request) -> dict:
        return await request.app.state.orchestrator.place_order(payload)

    @app.get("/api/orders", response_model=list[OrderSummaryOut], tags=["orders"])
    def list_orders(
        request: Request,
        limit: int = Query(default=20, ge=1, le=100),
    ) -> list[dict]:
        return request.app.state.store.list_orders(limit)

    @app.get("/api/orders/{order_id}", response_model=OrderOut, tags=["orders"])
    def get_order(order_id: str, request: Request) -> dict:
        order = request.app.state.store.get_order(order_id)
        if order is None:
            raise HTTPException(
                status_code=404,
                detail={"code": "order_not_found", "message": "Заказ не найден"},
            )
        return order

    return app


app = create_app()
