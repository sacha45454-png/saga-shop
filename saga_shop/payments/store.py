"""Хранилище Payments Service (отдельная база данных payments.db)."""

from __future__ import annotations

from ..common import new_id, open_connection, utc_now


class PaymentError(Exception):
    """Базовая ошибка платежей."""


class PaymentNotFound(PaymentError):
    def __init__(self, order_id: str) -> None:
        super().__init__(f"Платёж для заказа не найден: {order_id}")
        self.order_id = order_id


class RefundNotAllowed(PaymentError):
    def __init__(self, order_id: str) -> None:
        super().__init__(f"Нельзя вернуть отклонённый платёж: {order_id}")
        self.order_id = order_id


class PaymentsStore:
    def __init__(self, db_path: str, limit_rub: int) -> None:
        self.db_path = db_path
        self.limit_rub = limit_rub

    def initialize(self) -> None:
        conn = open_connection(self.db_path)
        try:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS payments (
                    payment_id TEXT PRIMARY KEY,
                    order_id   TEXT NOT NULL UNIQUE,
                    amount_rub INTEGER NOT NULL CHECK (amount_rub > 0),
                    currency   TEXT NOT NULL,
                    status     TEXT NOT NULL CHECK (status IN ('AUTHORIZED', 'DECLINED', 'REFUNDED')),
                    reason     TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
        finally:
            conn.close()

    def get(self, order_id: str) -> dict | None:
        conn = open_connection(self.db_path)
        try:
            row = conn.execute(
                "SELECT * FROM payments WHERE order_id = ?", (order_id,)
            ).fetchone()
            return self._to_dict(row) if row is not None else None
        finally:
            conn.close()

    def authorize(self, order_id: str, amount_rub: int, currency: str) -> dict:
        """Авторизовать платёж. Идемпотентно по order_id."""
        conn = open_connection(self.db_path)
        try:
            conn.execute("BEGIN IMMEDIATE")
            try:
                existing = conn.execute(
                    "SELECT * FROM payments WHERE order_id = ?", (order_id,)
                ).fetchone()
                if existing is not None:
                    conn.execute("COMMIT")
                    return self._to_dict(existing)

                now = utc_now()
                payment_id = new_id("pay")
                if amount_rub > self.limit_rub:
                    status = "DECLINED"
                    reason = "limit_exceeded"
                else:
                    status = "AUTHORIZED"
                    reason = None
                conn.execute(
                    """
                    INSERT INTO payments
                        (payment_id, order_id, amount_rub, currency, status, reason, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (payment_id, order_id, amount_rub, currency, status, reason, now, now),
                )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise

            row = conn.execute(
                "SELECT * FROM payments WHERE order_id = ?", (order_id,)
            ).fetchone()
            return self._to_dict(row)
        finally:
            conn.close()

    def refund(self, order_id: str) -> dict:
        """Компенсация платежа. Идемпотентно по order_id."""
        conn = open_connection(self.db_path)
        try:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute(
                    "SELECT * FROM payments WHERE order_id = ?", (order_id,)
                ).fetchone()
                if row is None:
                    raise PaymentNotFound(order_id)
                if row["status"] == "REFUNDED":
                    conn.execute("COMMIT")
                    return self._to_dict(row)
                if row["status"] == "DECLINED":
                    raise RefundNotAllowed(order_id)

                conn.execute(
                    "UPDATE payments SET status = 'REFUNDED', updated_at = ? WHERE order_id = ?",
                    (utc_now(), order_id),
                )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise

            refunded = conn.execute(
                "SELECT * FROM payments WHERE order_id = ?", (order_id,)
            ).fetchone()
            return self._to_dict(refunded)
        finally:
            conn.close()

    @staticmethod
    def _to_dict(row) -> dict:
        return {
            "payment_id": row["payment_id"],
            "order_id": row["order_id"],
            "amount_rub": row["amount_rub"],
            "currency": row["currency"],
            "status": row["status"],
            "reason": row["reason"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }
