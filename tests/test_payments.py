"""Модульные тесты Payments Service."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from saga_shop.payments.app import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(db_path=str(tmp_path / "payments.db"))
    with TestClient(app) as test_client:
        yield test_client


def test_authorize_and_idempotent_replay(client: TestClient) -> None:
    payload = {"order_id": "ord_pay_ok", "amount_rub": 12900, "currency": "RUB"}

    first = client.post("/payments", json=payload)
    assert first.status_code == 201
    payment = first.json()
    assert payment["payment_id"].startswith("pay_")
    assert payment["status"] == "AUTHORIZED"
    assert payment["reason"] is None
    assert payment["amount_rub"] == 12900

    replay = client.post("/payments", json=payload)
    assert replay.status_code == 201
    assert replay.json()["payment_id"] == payment["payment_id"]
    assert replay.json()["status"] == "AUTHORIZED"

    stored = client.get("/payments/ord_pay_ok")
    assert stored.status_code == 200
    assert stored.json() == replay.json()


def test_limit_boundary_and_declined_payment(client: TestClient) -> None:
    at_limit = client.post(
        "/payments", json={"order_id": "ord_pay_limit_ok", "amount_rub": 50000}
    )
    assert at_limit.status_code == 201
    assert at_limit.json()["status"] == "AUTHORIZED"

    over_limit = client.post(
        "/payments", json={"order_id": "ord_pay_over", "amount_rub": 50001}
    )
    assert over_limit.status_code == 201
    body = over_limit.json()
    assert body["status"] == "DECLINED"
    assert body["reason"] == "limit_exceeded"

    refund = client.post("/payments/ord_pay_over/refund")
    assert refund.status_code == 409
    assert refund.json()["detail"]["code"] == "refund_not_allowed"
    assert client.get("/payments/ord_pay_over").json()["status"] == "DECLINED"


def test_refund_authorized_payment_is_idempotent(client: TestClient) -> None:
    created = client.post(
        "/payments", json={"order_id": "ord_pay_refund", "amount_rub": 2500}
    )
    assert created.status_code == 201
    payment_id = created.json()["payment_id"]

    refunded = client.post("/payments/ord_pay_refund/refund")
    assert refunded.status_code == 200
    assert refunded.json()["status"] == "REFUNDED"
    assert refunded.json()["payment_id"] == payment_id

    replay = client.post("/payments/ord_pay_refund/refund")
    assert replay.status_code == 200
    assert replay.json()["status"] == "REFUNDED"
    assert client.get("/payments/ord_pay_refund").json()["status"] == "REFUNDED"


def test_unknown_payment_returns_404(client: TestClient) -> None:
    get_response = client.get("/payments/ord_missing")
    assert get_response.status_code == 404
    assert get_response.json()["detail"]["code"] == "payment_not_found"

    refund_response = client.post("/payments/ord_missing/refund")
    assert refund_response.status_code == 404
    assert refund_response.json()["detail"]["code"] == "payment_not_found"


def test_request_validation(client: TestClient) -> None:
    invalid_payloads = [
        {"order_id": "ord_v1", "amount_rub": 0},
        {"order_id": "ord_v2", "amount_rub": 1000, "currency": "RUB", "extra": True},
        {"order_id": "ord_v3", "amount_rub": 1000, "currency": "ROUBLE"},
        {"amount_rub": 1000},
    ]
    for payload in invalid_payloads:
        assert client.post("/payments", json=payload).status_code == 422
    assert client.post("/payments").status_code == 422
    assert client.get("/health").json() == {"status": "ok", "service": "payments"}


def test_limit_can_be_configured(tmp_path) -> None:
    app = create_app(db_path=str(tmp_path / "payments-small.db"), limit_rub=100)
    with TestClient(app) as client:
        declined = client.post(
            "/payments", json={"order_id": "ord_small_over", "amount_rub": 101}
        )
        assert declined.json()["status"] == "DECLINED"
        accepted = client.post(
            "/payments", json={"order_id": "ord_small_ok", "amount_rub": 100}
        )
        assert accepted.json()["status"] == "AUTHORIZED"
