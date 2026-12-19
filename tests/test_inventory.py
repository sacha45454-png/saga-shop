"""Модульные тесты Inventory Service."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from saga_shop.inventory.app import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(db_path=str(tmp_path / "inventory.db"))
    with TestClient(app) as test_client:
        yield test_client


def stock_of(client: TestClient, product_id: str) -> int:
    products = client.get("/inventory/products").json()
    return next(product["stock"] for product in products if product["product_id"] == product_id)


def test_catalog_is_seeded_with_five_products(client: TestClient) -> None:
    response = client.get("/inventory/products")
    assert response.status_code == 200
    products = response.json()
    assert [product["product_id"] for product in products] == [
        "keyboard",
        "mouse",
        "monitor",
        "laptop",
        "headset",
    ]
    keyboard = products[0]
    assert keyboard == {
        "product_id": "keyboard",
        "name": "Механическая клавиатура",
        "price_rub": 6500,
        "stock": 12,
    }
    assert client.get("/health").json() == {"status": "ok", "service": "inventory"}


def test_reserve_decrements_stock_and_is_idempotent(client: TestClient) -> None:
    before = stock_of(client, "keyboard")
    payload = {
        "order_id": "ord_test_reserve",
        "items": [{"product_id": "keyboard", "quantity": 2}],
    }

    first = client.post("/inventory/reservations", json=payload)
    assert first.status_code == 201
    body = first.json()
    assert body["status"] == "RESERVED"
    assert body["total_rub"] == 13000
    assert body["items"] == [
        {
            "product_id": "keyboard",
            "name": "Механическая клавиатура",
            "quantity": 2,
            "unit_price_rub": 6500,
            "line_total_rub": 13000,
        }
    ]
    assert stock_of(client, "keyboard") == before - 2

    second = client.post("/inventory/reservations", json=payload)
    assert second.status_code == 201
    assert second.json()["reservation_id"] == body["reservation_id"]
    assert second.json()["status"] == "RESERVED"
    assert stock_of(client, "keyboard") == before - 2

    stored = client.get("/inventory/reservations/ord_test_reserve")
    assert stored.status_code == 200
    assert stored.json()["reservation_id"] == body["reservation_id"]


def test_reserve_aggregates_duplicate_positions_and_sums_total(client: TestClient) -> None:
    response = client.post(
        "/inventory/reservations",
        json={
            "order_id": "ord_test_aggregate",
            "items": [
                {"product_id": "mouse", "quantity": 2},
                {"product_id": "keyboard", "quantity": 1},
                {"product_id": "mouse", "quantity": 1},
            ],
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["total_rub"] == 3 * 3200 + 6500
    assert [(item["product_id"], item["quantity"]) for item in body["items"]] == [
        ("mouse", 3),
        ("keyboard", 1),
    ]


def test_insufficient_stock_rolls_back_all_items(client: TestClient) -> None:
    mouse_before = stock_of(client, "mouse")
    monitor_before = stock_of(client, "monitor")

    response = client.post(
        "/inventory/reservations",
        json={
            "order_id": "ord_test_shortage",
            "items": [
                {"product_id": "mouse", "quantity": 1},
                {"product_id": "monitor", "quantity": 100},
            ],
        },
    )

    assert response.status_code == 409
    detail = response.json()["detail"]
    assert detail["code"] == "insufficient_stock"
    assert detail["product_id"] == "monitor"
    assert detail["requested"] == 100
    assert detail["available"] == monitor_before
    assert stock_of(client, "mouse") == mouse_before
    assert stock_of(client, "monitor") == monitor_before
    assert client.get("/inventory/reservations/ord_test_shortage").status_code == 404


def test_release_restores_stock_exactly_once(client: TestClient) -> None:
    before = stock_of(client, "headset")
    reserved = client.post(
        "/inventory/reservations",
        json={
            "order_id": "ord_test_release",
            "items": [{"product_id": "headset", "quantity": 4}],
        },
    )
    assert reserved.status_code == 201
    assert stock_of(client, "headset") == before - 4

    released = client.post("/inventory/reservations/ord_test_release/release")
    assert released.status_code == 200
    assert released.json()["status"] == "RELEASED"
    assert stock_of(client, "headset") == before

    repeated = client.post("/inventory/reservations/ord_test_release/release")
    assert repeated.status_code == 200
    assert repeated.json()["status"] == "RELEASED"
    assert stock_of(client, "headset") == before

    missing = client.post("/inventory/reservations/ord_test_no_reservation/release")
    assert missing.status_code == 404
    assert missing.json()["detail"]["code"] == "reservation_not_found"


def test_unknown_product_returns_404(client: TestClient) -> None:
    mouse_before = stock_of(client, "mouse")
    response = client.post(
        "/inventory/reservations",
        json={
            "order_id": "ord_test_unknown",
            "items": [
                {"product_id": "mouse", "quantity": 1},
                {"product_id": "teapot", "quantity": 1},
            ],
        },
    )
    assert response.status_code == 404
    detail = response.json()["detail"]
    assert detail["code"] == "product_not_found"
    assert detail["product_id"] == "teapot"
    assert stock_of(client, "mouse") == mouse_before
    assert client.get("/inventory/reservations/ord_test_unknown").status_code == 404


def test_request_validation(client: TestClient) -> None:
    invalid_payloads = [
        {"order_id": "ord_v1", "items": []},
        {"order_id": "ord_v2", "items": [{"product_id": "mouse", "quantity": 0}]},
        {"order_id": "ord_v3", "items": [{"product_id": "mouse", "quantity": 1, "discount": 10}]},
        {"order_id": "ord_v4", "items": [{"product_id": "", "quantity": 1}]},
    ]
    for payload in invalid_payloads:
        assert client.post("/inventory/reservations", json=payload).status_code == 422
