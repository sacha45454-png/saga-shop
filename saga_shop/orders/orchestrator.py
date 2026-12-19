"""Оркестратор саги оформления заказа.

Сценарий (шаги вперёд):
  1. Inventory  — зарезервировать товар (идемпотентно по order_id).
  2. Payments   — авторизовать платёж на сумму резерва (идемпотентно по order_id).
  3. Shipping   — создать доставку (идемпотентно по order_id).

Компенсации в обратном порядке:
  * отказ Payment или Inventory → освободить резерв;
  * отказ Shipping → вернуть платёж, затем освободить резерв.
"""

from __future__ import annotations

import httpx

from ..common import new_id
from .schemas import OrderCreate
from .store import OrdersStore

REASON_TITLES: dict[str, str] = {
    "insufficient_stock": "недостаточно товара на складе",
    "product_not_found": "товар не найден в каталоге",
    "inventory_unavailable": "склад недоступен",
    "payment_declined": "банк отклонил платёж",
    "payment_unavailable": "платёжный сервис недоступен",
    "unsupported_destination": "доставка в этот город не выполняется",
    "shipping_unavailable": "служба доставки недоступна",
}


def format_rub(amount: int) -> str:
    return f"{amount:,}".replace(",", " ") + " ₽"


def _response_error(response: httpx.Response) -> tuple[str, dict]:
    """Достать машиночитаемый код ошибки из detail FastAPI."""
    try:
        payload = response.json()
    except ValueError:
        return f"http_{response.status_code}", {}
    detail = payload.get("detail") if isinstance(payload, dict) else None
    if isinstance(detail, dict):
        return str(detail.get("code") or f"http_{response.status_code}"), detail
    return f"http_{response.status_code}", {}


class OrderOrchestrator:
    def __init__(
        self,
        store: OrdersStore,
        inventory_url: str,
        payments_url: str,
        shipping_url: str,
        timeout: float = 5.0,
    ) -> None:
        self.store = store
        self.inventory_url = inventory_url.rstrip("/")
        self.payments_url = payments_url.rstrip("/")
        self.shipping_url = shipping_url.rstrip("/")
        self._client = httpx.AsyncClient(timeout=timeout)

    async def aclose(self) -> None:
        await self._client.aclose()

    async def list_products(self) -> list[dict]:
        response = await self._client.get(f"{self.inventory_url}/inventory/products")
        response.raise_for_status()
        return response.json()

    async def place_order(self, payload: OrderCreate) -> dict:
        order_id = new_id("ord")
        items = [item.model_dump() for item in payload.items]
        city = payload.address.city.strip()
        street = payload.address.street.strip()
        self.store.create_order(
            order_id,
            payload.customer_name.strip(),
            items,
            city,
            street,
        )

        # ---------- Шаг 1. Резерв на складе ----------
        try:
            response = await self._client.post(
                f"{self.inventory_url}/inventory/reservations",
                json={"order_id": order_id, "items": items},
            )
        except httpx.HTTPError as exc:
            self.store.add_step(
                order_id,
                "inventory.reserve",
                "forward",
                "failed",
                f"inventory_unavailable · Склад недоступен: {type(exc).__name__}",
            )
            return self._finish(order_id, "REJECTED", "inventory_unavailable")

        if response.status_code != 201:
            code, detail = _response_error(response)
            if code == "insufficient_stock":
                reason = "insufficient_stock"
                text = (
                    "insufficient_stock · Недостаточно товара "
                    f"«{detail.get('product_id', '?')}»: запрошено {detail.get('requested', '?')}, "
                    f"доступно {detail.get('available', '?')}"
                )
            elif code == "product_not_found":
                reason = "product_not_found"
                text = (
                    "product_not_found · Товар "
                    f"«{detail.get('product_id', '?')}» отсутствует в каталоге"
                )
            else:
                reason = "inventory_unavailable"
                text = f"{code} · Склад вернул HTTP {response.status_code}"
            self.store.add_step(order_id, "inventory.reserve", "forward", "failed", text)
            return self._finish(order_id, "REJECTED", reason)

        reservation = response.json()
        reservation_id = reservation["reservation_id"]
        total_rub = int(reservation["total_rub"])
        self.store.set_total(order_id, total_rub)
        positions = len(reservation.get("items", []))
        self.store.add_step(
            order_id,
            "inventory.reserve",
            "forward",
            "ok",
            f"Резерв {reservation_id} на {format_rub(total_rub)} · позиций: {positions}",
        )

        # ---------- Шаг 2. Авторизация платежа ----------
        try:
            response = await self._client.post(
                f"{self.payments_url}/payments",
                json={"order_id": order_id, "amount_rub": total_rub, "currency": "RUB"},
            )
        except httpx.HTTPError as exc:
            self.store.add_step(
                order_id,
                "payment.authorize",
                "forward",
                "failed",
                f"payment_unavailable · Платёжный сервис недоступен: {type(exc).__name__}",
            )
            await self._release_inventory(order_id, reservation_id)
            return self._finish(order_id, "REJECTED", "payment_unavailable")

        payment = None
        if response.status_code in (200, 201):
            try:
                payment = response.json()
            except ValueError:
                payment = None

        if payment is None or payment.get("status") != "AUTHORIZED":
            if payment is not None and payment.get("status") == "DECLINED":
                reason = "payment_declined"
                pay_reason = payment.get("reason") or "declined"
                if pay_reason == "limit_exceeded":
                    text = (
                        f"payment_declined · Банк отклонил платёж на {format_rub(total_rub)}: "
                        "превышен лимит"
                    )
                else:
                    text = (
                        f"payment_declined · Банк отклонил платёж на {format_rub(total_rub)} "
                        f"({pay_reason})"
                    )
            else:
                if response.status_code in (200, 201):
                    code = "payment_error"
                else:
                    code, _ = _response_error(response)
                reason = "payment_unavailable"
                text = f"{code} · Платёжный сервис вернул HTTP {response.status_code}"
            self.store.add_step(order_id, "payment.authorize", "forward", "failed", text)
            await self._release_inventory(order_id, reservation_id)
            return self._finish(order_id, "REJECTED", reason)

        payment_id = payment["payment_id"]
        self.store.add_step(
            order_id,
            "payment.authorize",
            "forward",
            "ok",
            f"Платёж {payment_id} авторизован на {format_rub(total_rub)}",
        )

        # ---------- Шаг 3. Доставка ----------
        try:
            response = await self._client.post(
                f"{self.shipping_url}/shipments",
                json={"order_id": order_id, "address": {"city": city, "street": street}},
            )
        except httpx.HTTPError as exc:
            self.store.add_step(
                order_id,
                "shipping.create",
                "forward",
                "failed",
                f"shipping_unavailable · Служба доставки недоступна: {type(exc).__name__}",
            )
            await self._refund_payment(order_id, payment_id)
            await self._release_inventory(order_id, reservation_id)
            return self._finish(order_id, "CANCELLED", "shipping_unavailable")

        shipment = None
        if response.status_code in (200, 201):
            try:
                shipment = response.json()
            except ValueError:
                shipment = None

        if shipment is None or shipment.get("status") != "CREATED":
            if shipment is not None and shipment.get("status") == "REJECTED":
                reason = shipment.get("reason") or "shipping_rejected"
                if reason == "unsupported_destination":
                    text = (
                        "unsupported_destination · Доставка в город "
                        f"«{city}» не выполняется"
                    )
                else:
                    text = f"{reason} · Служба доставки отклонила заказ"
            else:
                if response.status_code in (200, 201):
                    code = "shipping_error"
                else:
                    code, _ = _response_error(response)
                reason = "shipping_unavailable"
                text = f"{code} · Служба доставки вернула HTTP {response.status_code}"
            self.store.add_step(order_id, "shipping.create", "forward", "failed", text)
            await self._refund_payment(order_id, payment_id)
            await self._release_inventory(order_id, reservation_id)
            return self._finish(order_id, "CANCELLED", reason)

        shipment_id = shipment["shipment_id"]
        self.store.add_step(
            order_id,
            "shipping.create",
            "forward",
            "ok",
            f"Доставка {shipment_id} создана · {city}, {street}",
        )
        return self._finish(order_id, "COMPLETED", None)

    async def _release_inventory(self, order_id: str, reservation_id: str) -> bool:
        try:
            response = await self._client.post(
                f"{self.inventory_url}/inventory/reservations/{order_id}/release"
            )
        except httpx.HTTPError as exc:
            self.store.add_step(
                order_id,
                "inventory.release",
                "compensation",
                "failed",
                f"Компенсация не выполнена: {type(exc).__name__}",
            )
            return False
        if response.status_code == 200:
            self.store.add_step(
                order_id,
                "inventory.release",
                "compensation",
                "ok",
                f"Резерв {reservation_id} снят, товар возвращён на склад",
            )
            return True
        code, _ = _response_error(response)
        self.store.add_step(
            order_id,
            "inventory.release",
            "compensation",
            "failed",
            f"Компенсация не выполнена: {code} (HTTP {response.status_code})",
        )
        return False

    async def _refund_payment(self, order_id: str, payment_id: str) -> bool:
        try:
            response = await self._client.post(
                f"{self.payments_url}/payments/{order_id}/refund"
            )
        except httpx.HTTPError as exc:
            self.store.add_step(
                order_id,
                "payment.refund",
                "compensation",
                "failed",
                f"Компенсация не выполнена: {type(exc).__name__}",
            )
            return False
        if response.status_code == 200:
            self.store.add_step(
                order_id,
                "payment.refund",
                "compensation",
                "ok",
                f"Платёж {payment_id} возвращён клиенту (REFUNDED)",
            )
            return True
        code, _ = _response_error(response)
        self.store.add_step(
            order_id,
            "payment.refund",
            "compensation",
            "failed",
            f"Компенсация не выполнена: {code} (HTTP {response.status_code})",
        )
        return False

    def _finish(self, order_id: str, status: str, reason: str | None) -> dict:
        self.store.finish_order(order_id, status, reason)
        if status == "COMPLETED":
            detail = (
                "Все шаги выполнены: товар зарезервирован, платёж авторизован, "
                "доставка создана"
            )
            step_status = "completed"
        elif status == "REJECTED":
            title = REASON_TITLES.get(reason or "", reason or "причина не указана")
            detail = f"Заказ отклонён: {title} ({reason})"
            step_status = "rejected"
        else:
            title = REASON_TITLES.get(reason or "", reason or "причина не указана")
            detail = f"Заказ отменён: {title} ({reason}); запущены компенсации"
            step_status = "cancelled"
        self.store.add_step(order_id, "saga.result", "result", step_status, detail)
        order = self.store.get_order(order_id)
        assert order is not None
        return order
