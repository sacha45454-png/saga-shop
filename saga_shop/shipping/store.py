"""Хранилище Shipping Service (отдельная база данных shipping.db)."""

from __future__ import annotations

from ..common import new_id, open_connection, utc_now


class ShipmentError(Exception):
    """Базовая ошибка доставки."""


class ShipmentNotFound(ShipmentError):
    def __init__(self, order_id: str) -> None:
        super().__init__(f"Доставка для заказа не найдена: {order_id}")
        self.order_id = order_id


class CancelNotAllowed(ShipmentError):
    def __init__(self, order_id: str) -> None:
        super().__init__(f"Нельзя отменить отклонённую доставку: {order_id}")
        self.order_id = order_id


class ShippingStore:
    def __init__(self, db_path: str, unsupported_cities: list[str]) -> None:
        self.db_path = db_path
        self.unsupported_cities = {self._normalize(city) for city in unsupported_cities}

    @staticmethod
    def _normalize(city: str) -> str:
        return city.strip().casefold()

    def initialize(self) -> None:
        conn = open_connection(self.db_path)
        try:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS shipments (
                    shipment_id TEXT PRIMARY KEY,
                    order_id    TEXT NOT NULL UNIQUE,
                    city        TEXT NOT NULL,
                    street      TEXT NOT NULL,
                    status      TEXT NOT NULL CHECK (status IN ('CREATED', 'REJECTED', 'CANCELLED')),
                    reason      TEXT,
                    created_at  TEXT NOT NULL,
                    updated_at  TEXT NOT NULL
                );
                """
            )
        finally:
            conn.close()

    def get(self, order_id: str) -> dict | None:
        conn = open_connection(self.db_path)
        try:
            row = conn.execute(
                "SELECT * FROM shipments WHERE order_id = ?", (order_id,)
            ).fetchone()
            return self._to_dict(row) if row is not None else None
        finally:
            conn.close()

    def create(self, order_id: str, city: str, street: str) -> dict:
        """Создать доставку. Идемпотентно по order_id.

        Если город не обслуживается, фиксируется запись REJECTED с причиной
        unsupported_destination — оркестратор запустит компенсации.
        """
        conn = open_connection(self.db_path)
        try:
            conn.execute("BEGIN IMMEDIATE")
            try:
                existing = conn.execute(
                    "SELECT * FROM shipments WHERE order_id = ?", (order_id,)
                ).fetchone()
                if existing is not None:
                    conn.execute("COMMIT")
                    return self._to_dict(existing)

                now = utc_now()
                shipment_id = new_id("shp")
                city_clean = city.strip()
                if self._normalize(city_clean) in self.unsupported_cities:
                    status = "REJECTED"
                    reason = "unsupported_destination"
                else:
                    status = "CREATED"
                    reason = None
                conn.execute(
                    """
                    INSERT INTO shipments
                        (shipment_id, order_id, city, street, status, reason, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (shipment_id, order_id, city_clean, street.strip(), status, reason, now, now),
                )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise

            row = conn.execute(
                "SELECT * FROM shipments WHERE order_id = ?", (order_id,)
            ).fetchone()
            return self._to_dict(row)
        finally:
            conn.close()

    def cancel(self, order_id: str) -> dict:
        """Компенсация доставки. Идемпотентно."""
        conn = open_connection(self.db_path)
        try:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute(
                    "SELECT * FROM shipments WHERE order_id = ?", (order_id,)
                ).fetchone()
                if row is None:
                    raise ShipmentNotFound(order_id)
                if row["status"] == "CANCELLED":
                    conn.execute("COMMIT")
                    return self._to_dict(row)
                if row["status"] == "REJECTED":
                    raise CancelNotAllowed(order_id)

                conn.execute(
                    "UPDATE shipments SET status = 'CANCELLED', updated_at = ? WHERE order_id = ?",
                    (utc_now(), order_id),
                )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise

            cancelled = conn.execute(
                "SELECT * FROM shipments WHERE order_id = ?", (order_id,)
            ).fetchone()
            return self._to_dict(cancelled)
        finally:
            conn.close()

    @staticmethod
    def _to_dict(row) -> dict:
        return {
            "shipment_id": row["shipment_id"],
            "order_id": row["order_id"],
            "address": {"city": row["city"], "street": row["street"]},
            "status": row["status"],
            "reason": row["reason"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }
