#!/usr/bin/env python3
"""Живая проверка развёрнутого SagaShop по HTTP.

Примеры:
    uv run --locked python -X utf8 scripts/demo_check.py --base-url http://127.0.0.1:8001
    uv run --locked python -X utf8 scripts/demo_check.py --base-url http://127.0.0.1:8080

Скрипт выполняет 4 сценария саги и проверяет инварианты (остатки, статусы,
компенсации, 422/404, доступность UI и Swagger). Возвращает код 0 при успехе.
"""

from __future__ import annotations

import argparse
import sys

import httpx


def main() -> int:
    parser = argparse.ArgumentParser(description="Live-проверка SagaShop")
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:8001",
        help="адрес Orders Service (локально 8001, Docker Compose 8080)",
    )
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    client = httpx.Client(base_url=base, timeout=10.0)

    def stock_map() -> dict[str, int]:
        response = client.get("/api/products")
        assert response.status_code == 200, response.text
        return {item["product_id"]: item["stock"] for item in response.json()}

    def place(
        customer: str,
        items: list[dict],
        city: str = "Москва",
        street: str = "Невский проспект, 28",
    ) -> dict:
        response = client.post(
            "/api/orders",
            json={
                "customer_name": customer,
                "items": items,
                "address": {"city": city, "street": street},
            },
        )
        assert response.status_code == 201, response.text
        return response.json()

    def step_pairs(order: dict) -> list[tuple[str, str, str]]:
        return [(step["step"], step["kind"], step["status"]) for step in order["steps"]]

    print(f"SagaShop live check: {base}")
    health = client.get("/health")
    assert health.status_code == 200 and health.json()["status"] == "ok", health.text
    print("health:", health.json())

    for path, marker in (("/", "SagaShop"), ("/docs", "Swagger UI"), ("/openapi.json", "/api/orders")):
        response = client.get(path)
        assert response.status_code == 200 and marker in response.text, (path, response.status_code)
    print("UI, Swagger UI and OpenAPI are available")

    before = stock_map()
    print("stock before:", before)

    # 1. Успешная сага.
    success = place(
        "Проверка · успех",
        [{"product_id": "keyboard", "quantity": 1}, {"product_id": "mouse", "quantity": 2}],
    )
    assert success["status"] == "COMPLETED" and success["reason"] is None
    assert success["total_rub"] == 12900
    assert step_pairs(success) == [
        ("inventory.reserve", "forward", "ok"),
        ("payment.authorize", "forward", "ok"),
        ("shipping.create", "forward", "ok"),
        ("saga.result", "result", "completed"),
    ]
    after_success = stock_map()
    assert after_success["keyboard"] == before["keyboard"] - 1
    assert after_success["mouse"] == before["mouse"] - 2
    fetched = client.get(f"/api/orders/{success['order_id']}").json()
    assert fetched == success
    print(
        "1. success:",
        success["order_id"],
        success["status"],
        f"total={success['total_rub']}",
        "steps=" + " -> ".join(f"{s[0]}[{s[2]}]" for s in step_pairs(success)),
    )

    # 2. Банк отклонил платёж — склад компенсирован.
    declined = place("Проверка · отказ банка", [{"product_id": "laptop", "quantity": 1}])
    assert declined["status"] == "REJECTED" and declined["reason"] == "payment_declined"
    assert declined["total_rub"] == 78000
    assert step_pairs(declined) == [
        ("inventory.reserve", "forward", "ok"),
        ("payment.authorize", "forward", "failed"),
        ("inventory.release", "compensation", "ok"),
        ("saga.result", "result", "rejected"),
    ]
    assert stock_map()["laptop"] == before["laptop"]
    print(
        "2. payment declined:",
        declined["order_id"],
        declined["status"],
        f"reason={declined['reason']}",
        "steps=" + " -> ".join(f"{s[0]}[{s[2]}]" for s in step_pairs(declined)),
    )

    # 3. Доставка не приняла город — возврат платежа и резерва.
    cancelled = place(
        "Проверка · отказ доставки",
        [{"product_id": "monitor", "quantity": 1}],
        city="Магадан",
        street="Портовый переулок, 3",
    )
    assert cancelled["status"] == "CANCELLED" and cancelled["reason"] == "unsupported_destination"
    assert step_pairs(cancelled) == [
        ("inventory.reserve", "forward", "ok"),
        ("payment.authorize", "forward", "ok"),
        ("shipping.create", "forward", "failed"),
        ("payment.refund", "compensation", "ok"),
        ("inventory.release", "compensation", "ok"),
        ("saga.result", "result", "cancelled"),
    ]
    assert stock_map()["monitor"] == before["monitor"]
    print(
        "3. shipping rejected:",
        cancelled["order_id"],
        cancelled["status"],
        f"reason={cancelled['reason']}",
        "steps=" + " -> ".join(f"{s[0]}[{s[2]}]" for s in step_pairs(cancelled)),
    )

    # 4. Недостаточно товара — отказ на первом шаге, без побочных эффектов.
    shortage = place("Проверка · нет товара", [{"product_id": "mouse", "quantity": 100}])
    assert shortage["status"] == "REJECTED" and shortage["reason"] == "insufficient_stock"
    assert shortage["total_rub"] == 0
    assert step_pairs(shortage) == [
        ("inventory.reserve", "forward", "failed"),
        ("saga.result", "result", "rejected"),
    ]
    assert stock_map()["mouse"] == after_success["mouse"]
    print(
        "4. insufficient stock:",
        shortage["order_id"],
        shortage["status"],
        f"reason={shortage['reason']}",
        "steps=" + " -> ".join(f"{s[0]}[{s[2]}]" for s in step_pairs(shortage)),
    )

    # 5. Валидация и 404.
    invalid = client.post(
        "/api/orders",
        json={
            "customer_name": "Проверка · валидация",
            "items": [],
            "address": {"city": "Москва", "street": "Улица"},
        },
    )
    assert invalid.status_code == 422, invalid.text
    missing = client.get("/api/orders/ord_does_not_exist")
    assert missing.status_code == 404 and missing.json()["detail"]["code"] == "order_not_found"
    unknown_product = place("Проверка · неизвестный товар", [{"product_id": "teapot", "quantity": 1}])
    assert unknown_product["reason"] == "product_not_found"
    print("5. validation 422, unknown order 404, unknown product rejected")

    print("OK: все сценарии SagaShop прошли")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AssertionError as error:
        print(f"FAILED: {error}", file=sys.stderr)
        raise SystemExit(1)
