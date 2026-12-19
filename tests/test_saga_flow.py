"""E2E-тесты саги: четыре живых сервиса, настоящие HTTP-вызовы и отдельные БД."""

from __future__ import annotations

import httpx


def get_products(base: dict[str, str]) -> dict[str, dict]:
    response = httpx.get(f"{base['orders']}/api/products", timeout=5.0)
    assert response.status_code == 200
    return {product["product_id"]: product for product in response.json()}


def post_order(
    base: dict[str, str],
    *,
    customer_name: str,
    items: list[dict],
    city: str = "Москва",
    street: str = "Тестовая улица, 1",
    expect: int = 201,
) -> dict:
    response = httpx.post(
        f"{base['orders']}/api/orders",
        json={
            "customer_name": customer_name,
            "items": items,
            "address": {"city": city, "street": street},
        },
        timeout=10.0,
    )
    assert response.status_code == expect, response.text
    return response.json()


def steps_of(order: dict) -> list[tuple[str, str, str]]:
    return [(step["step"], step["kind"], step["status"]) for step in order["steps"]]


def test_successful_order_completes_all_steps(live_services: dict[str, str]) -> None:
    before = get_products(live_services)
    order = post_order(
        live_services,
        customer_name="Тест Успешный",
        items=[
            {"product_id": "keyboard", "quantity": 1},
            {"product_id": "mouse", "quantity": 2},
        ],
    )

    assert order["status"] == "COMPLETED"
    assert order["reason"] is None
    assert order["total_rub"] == 6500 + 2 * 3200
    assert order["address"] == {"city": "Москва", "street": "Тестовая улица, 1"}
    order_id = order["order_id"]
    assert order_id.startswith("ord_")

    assert steps_of(order) == [
        ("inventory.reserve", "forward", "ok"),
        ("payment.authorize", "forward", "ok"),
        ("shipping.create", "forward", "ok"),
        ("saga.result", "result", "completed"),
    ]
    steps_text = " | ".join(step["detail"] for step in order["steps"])
    assert "Резерв res_" in steps_text
    assert "Платёж pay_" in steps_text
    assert "Доставка shp_" in steps_text

    after = get_products(live_services)
    assert after["keyboard"]["stock"] == before["keyboard"]["stock"] - 1
    assert after["mouse"]["stock"] == before["mouse"]["stock"] - 2

    payment = httpx.get(f"{live_services['payments']}/payments/{order_id}", timeout=5.0)
    assert payment.status_code == 200
    assert payment.json()["status"] == "AUTHORIZED"
    assert payment.json()["amount_rub"] == 12900

    shipment = httpx.get(f"{live_services['shipping']}/shipments/{order_id}", timeout=5.0)
    assert shipment.status_code == 200
    assert shipment.json()["status"] == "CREATED"

    reservation = httpx.get(
        f"{live_services['inventory']}/inventory/reservations/{order_id}", timeout=5.0
    )
    assert reservation.status_code == 200
    assert reservation.json()["status"] == "RESERVED"

    fetched = httpx.get(f"{live_services['orders']}/api/orders/{order_id}", timeout=5.0)
    assert fetched.status_code == 200
    assert fetched.json() == order

    history = httpx.get(f"{live_services['orders']}/api/orders", timeout=5.0)
    assert history.status_code == 200
    assert any(item["order_id"] == order_id for item in history.json())


def test_payment_declined_compensates_inventory(live_services: dict[str, str]) -> None:
    before = get_products(live_services)["laptop"]["stock"]
    order = post_order(
        live_services,
        customer_name="Тест Отказ Банка",
        items=[{"product_id": "laptop", "quantity": 1}],
    )

    assert order["status"] == "REJECTED"
    assert order["reason"] == "payment_declined"
    assert order["total_rub"] == 78000
    assert steps_of(order) == [
        ("inventory.reserve", "forward", "ok"),
        ("payment.authorize", "forward", "failed"),
        ("inventory.release", "compensation", "ok"),
        ("saga.result", "result", "rejected"),
    ]
    assert "превышен лимит" in order["steps"][1]["detail"]
    assert order["steps"][1]["detail"].startswith("payment_declined")

    order_id = order["order_id"]
    assert get_products(live_services)["laptop"]["stock"] == before

    payment = httpx.get(f"{live_services['payments']}/payments/{order_id}", timeout=5.0)
    assert payment.status_code == 200
    assert payment.json()["status"] == "DECLINED"
    assert payment.json()["reason"] == "limit_exceeded"

    reservation = httpx.get(
        f"{live_services['inventory']}/inventory/reservations/{order_id}", timeout=5.0
    )
    assert reservation.json()["status"] == "RELEASED"

    shipment = httpx.get(f"{live_services['shipping']}/shipments/{order_id}", timeout=5.0)
    assert shipment.status_code == 404


def test_shipping_failure_compensates_payment_and_inventory(
    live_services: dict[str, str],
) -> None:
    before = get_products(live_services)["monitor"]["stock"]
    order = post_order(
        live_services,
        customer_name="Тест Отказ Доставки",
        items=[{"product_id": "monitor", "quantity": 1}],
        city="Магадан",
        street="Портовый переулок, 3",
    )

    assert order["status"] == "CANCELLED"
    assert order["reason"] == "unsupported_destination"
    assert order["total_rub"] == 32000
    assert steps_of(order) == [
        ("inventory.reserve", "forward", "ok"),
        ("payment.authorize", "forward", "ok"),
        ("shipping.create", "forward", "failed"),
        ("payment.refund", "compensation", "ok"),
        ("inventory.release", "compensation", "ok"),
        ("saga.result", "result", "cancelled"),
    ]
    assert "Магадан" in order["steps"][2]["detail"]

    order_id = order["order_id"]
    assert get_products(live_services)["monitor"]["stock"] == before

    payment = httpx.get(f"{live_services['payments']}/payments/{order_id}", timeout=5.0)
    assert payment.status_code == 200
    assert payment.json()["status"] == "REFUNDED"

    shipment = httpx.get(f"{live_services['shipping']}/shipments/{order_id}", timeout=5.0)
    assert shipment.status_code == 200
    assert shipment.json()["status"] == "REJECTED"
    assert shipment.json()["reason"] == "unsupported_destination"

    reservation = httpx.get(
        f"{live_services['inventory']}/inventory/reservations/{order_id}", timeout=5.0
    )
    assert reservation.json()["status"] == "RELEASED"


def test_insufficient_stock_rejects_without_side_effects(live_services: dict[str, str]) -> None:
    before = get_products(live_services)["mouse"]["stock"]
    order = post_order(
        live_services,
        customer_name="Тест Нет Товара",
        items=[{"product_id": "mouse", "quantity": 100}],
        city="Санкт-Петербург",
    )

    assert order["status"] == "REJECTED"
    assert order["reason"] == "insufficient_stock"
    assert order["total_rub"] == 0
    assert steps_of(order) == [
        ("inventory.reserve", "forward", "failed"),
        ("saga.result", "result", "rejected"),
    ]
    assert "insufficient_stock" in order["steps"][0]["detail"]
    assert "запрошено 100" in order["steps"][0]["detail"]

    order_id = order["order_id"]
    assert get_products(live_services)["mouse"]["stock"] == before
    assert (
        httpx.get(f"{live_services['payments']}/payments/{order_id}", timeout=5.0).status_code
        == 404
    )
    assert (
        httpx.get(f"{live_services['shipping']}/shipments/{order_id}", timeout=5.0).status_code
        == 404
    )


def test_unknown_product_and_validation_and_404(live_services: dict[str, str]) -> None:
    headset_before = get_products(live_services)["headset"]["stock"]

    unknown = post_order(
        live_services,
        customer_name="Тест Неизвестный Товар",
        items=[
            {"product_id": "headset", "quantity": 1},
            {"product_id": "teapot", "quantity": 1},
        ],
    )
    assert unknown["status"] == "REJECTED"
    assert unknown["reason"] == "product_not_found"
    assert steps_of(unknown) == [
        ("inventory.reserve", "forward", "failed"),
        ("saga.result", "result", "rejected"),
    ]
    assert "teapot" in unknown["steps"][0]["detail"]
    assert get_products(live_services)["headset"]["stock"] == headset_before

    # Валидация входа: 422 от FastAPI.
    invalid = httpx.post(
        f"{live_services['orders']}/api/orders",
        json={"customer_name": "Без товаров", "items": [], "address": {"city": "Москва", "street": "Улица"}},
        timeout=5.0,
    )
    assert invalid.status_code == 422
    invalid_quantity = httpx.post(
        f"{live_services['orders']}/api/orders",
        json={
            "customer_name": "Нулевое количество",
            "items": [{"product_id": "mouse", "quantity": 0}],
            "address": {"city": "Москва", "street": "Улица"},
        },
        timeout=5.0,
    )
    assert invalid_quantity.status_code == 422

    missing = httpx.get(f"{live_services['orders']}/api/orders/ord_unknown", timeout=5.0)
    assert missing.status_code == 404
    assert missing.json()["detail"]["code"] == "order_not_found"


def test_ui_docs_and_health_are_available(live_services: dict[str, str]) -> None:
    base = live_services["orders"]
    for service in ("inventory", "payments", "shipping", "orders"):
        response = httpx.get(f"{live_services[service]}/health", timeout=5.0)
        assert response.status_code == 200
        assert response.json() == {"status": "ok", "service": service}

    index = httpx.get(f"{base}/", timeout=5.0)
    assert index.status_code == 200
    assert "text/html" in index.headers["content-type"]
    assert "SagaShop" in index.text
    assert "Сценарии саги" in index.text

    docs = httpx.get(f"{base}/docs", timeout=5.0)
    assert docs.status_code == 200
    assert "Swagger UI" in docs.text

    openapi = httpx.get(f"{base}/openapi.json", timeout=5.0)
    assert openapi.status_code == 200
    schema = openapi.json()
    assert schema["info"]["title"].startswith("SagaShop")
    assert "/api/orders" in schema["paths"]
    assert "/api/orders/{order_id}" in schema["paths"]
    assert "/api/products" in schema["paths"]

    swagger_json = httpx.get(f"{base}/openapi.json", timeout=5.0).json()
    assert swagger_json["paths"]["/api/orders"]["post"]["responses"]["201"]["description"]
