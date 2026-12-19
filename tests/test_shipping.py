"""Модульные тесты Shipping Service."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from saga_shop.shipping.app import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(db_path=str(tmp_path / "shipping.db"))
    with TestClient(app) as test_client:
        yield test_client


def test_create_shipment_and_idempotent_replay(client: TestClient) -> None:
    payload = {
        "order_id": "ord_ship_ok",
        "address": {"city": "Москва", "street": "Невский проспект, 28"},
    }
    first = client.post("/shipments", json=payload)
    assert first.status_code == 201
    shipment = first.json()
    assert shipment["shipment_id"].startswith("shp_")
    assert shipment["status"] == "CREATED"
    assert shipment["reason"] is None
    assert shipment["address"] == {"city": "Москва", "street": "Невский проспект, 28"}

    replay = client.post(
        "/shipments",
        json={
            "order_id": "ord_ship_ok",
            "address": {"city": "Казань", "street": "Другая улица, 1"},
        },
    )
    assert replay.status_code == 201
    assert replay.json()["shipment_id"] == shipment["shipment_id"]
    assert replay.json()["address"] == shipment["address"]
    assert client.get("/shipments/ord_ship_ok").json() == replay.json()


def test_unsupported_city_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/shipments",
        json={
            "order_id": "ord_ship_bad_city",
            "address": {"city": "  магадан ", "street": "Портовая, 1"},
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "REJECTED"
    assert body["reason"] == "unsupported_destination"
    assert body["address"]["city"] == "магадан"

    cancel = client.post("/shipments/ord_ship_bad_city/cancel")
    assert cancel.status_code == 409
    assert cancel.json()["detail"]["code"] == "cancel_not_allowed"
    assert client.get("/shipments/ord_ship_bad_city").json()["status"] == "REJECTED"


def test_cancel_created_shipment_is_idempotent(client: TestClient) -> None:
    created = client.post(
        "/shipments",
        json={
            "order_id": "ord_ship_cancel",
            "address": {"city": "Казань", "street": "Баумана, 5"},
        },
    )
    assert created.status_code == 201
    shipment_id = created.json()["shipment_id"]

    cancelled = client.post("/shipments/ord_ship_cancel/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"
    assert cancelled.json()["shipment_id"] == shipment_id

    replay = client.post("/shipments/ord_ship_cancel/cancel")
    assert replay.status_code == 200
    assert replay.json()["status"] == "CANCELLED"

    missing = client.post("/shipments/ord_ship_missing/cancel")
    assert missing.status_code == 404
    assert missing.json()["detail"]["code"] == "shipment_not_found"


def test_unknown_shipment_returns_404(client: TestClient) -> None:
    response = client.get("/shipments/ord_missing")
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "shipment_not_found"


def test_request_validation(client: TestClient) -> None:
    invalid_payloads = [
        {"order_id": "ord_v1", "address": {"city": "", "street": "Улица"}},
        {"order_id": "ord_v2", "address": {"city": "Москва", "street": ""}},
        {"order_id": "ord_v3", "address": {"city": "Москва", "street": "Улица", "flat": 1}},
        {"order_id": "ord_v4", "address": {"city": "Москва"}},
        {"address": {"city": "Москва", "street": "Улица"}},
    ]
    for payload in invalid_payloads:
        assert client.post("/shipments", json=payload).status_code == 422
    assert client.get("/health").json() == {"status": "ok", "service": "shipping"}


def test_custom_unsupported_cities(tmp_path) -> None:
    app = create_app(
        db_path=str(tmp_path / "shipping-custom.db"),
        unsupported_cities=["Тверь"],
    )
    with TestClient(app) as client:
        rejected = client.post(
            "/shipments",
            json={
                "order_id": "ord_custom_reject",
                "address": {"city": "тверь", "street": "Советская, 1"},
            },
        )
        assert rejected.json()["status"] == "REJECTED"
        assert rejected.json()["reason"] == "unsupported_destination"

        accepted = client.post(
            "/shipments",
            json={
                "order_id": "ord_custom_ok",
                "address": {"city": "Магадан", "street": "Портовая, 1"},
            },
        )
        assert accepted.json()["status"] == "CREATED"
