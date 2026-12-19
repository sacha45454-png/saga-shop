"""HTTP-сервис доставки (Shipping Service)."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from ..common import env_list, env_str
from .store import CancelNotAllowed, ShipmentNotFound, ShippingStore


class AddressIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    city: str = Field(min_length=1, max_length=100)
    street: str = Field(min_length=1, max_length=200)


class ShipmentCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: str = Field(min_length=3, max_length=80)
    address: AddressIn


def create_app(
    db_path: str | None = None,
    unsupported_cities: list[str] | None = None,
) -> FastAPI:
    resolved_db = db_path or env_str("SHIPPING_DB_PATH", "/data/shipping.db")
    resolved_unsupported = (
        unsupported_cities
        if unsupported_cities is not None
        else env_list("SHIPPING_UNSUPPORTED_CITIES", "Магадан,Норильск,Якутск")
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        store = ShippingStore(resolved_db, resolved_unsupported)
        store.initialize()
        app.state.store = store
        yield

    app = FastAPI(
        title="SagaShop · Shipping Service",
        description=(
            "Доставка: создание и компенсирующая отмена. Своя БД shipping.db. "
            "Города из SHIPPING_UNSUPPORTED_CITIES получают статус REJECTED."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    @app.get("/health", tags=["service"])
    def health() -> dict:
        return {"status": "ok", "service": "shipping"}

    @app.get("/shipments/{order_id}", tags=["shipping"])
    def get_shipment(order_id: str, request: Request) -> dict:
        shipment = request.app.state.store.get(order_id)
        if shipment is None:
            raise HTTPException(
                status_code=404,
                detail={"code": "shipment_not_found", "message": "Доставка для заказа не найдена"},
            )
        return shipment

    @app.post("/shipments", status_code=201, tags=["shipping"])
    def create_shipment(payload: ShipmentCreateIn, request: Request) -> dict:
        return request.app.state.store.create(
            payload.order_id, payload.address.city, payload.address.street
        )

    @app.post("/shipments/{order_id}/cancel", tags=["shipping"])
    def cancel_shipment(order_id: str, request: Request) -> dict:
        try:
            return request.app.state.store.cancel(order_id)
        except ShipmentNotFound as exc:
            raise HTTPException(
                status_code=404,
                detail={"code": "shipment_not_found", "message": "Доставка для заказа не найдена"},
            ) from exc
        except CancelNotAllowed as exc:
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "cancel_not_allowed",
                    "message": "Отклонённую доставку отменять не нужно: она не создавалась",
                },
            ) from exc

    return app


app = create_app()
