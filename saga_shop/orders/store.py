"""Хранилище Orders Service (отдельная база данных orders.db)."""

from __future__ import annotations

from ..common import dumps, loads, open_connection, utc_now


class OrdersStore:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path

    def initialize(self) -> None:
        conn = open_connection(self.db_path)
        try:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS orders (
                    order_id      TEXT PRIMARY KEY,
                    customer_name TEXT NOT NULL,
                    items_json    TEXT NOT NULL,
                    city          TEXT NOT NULL,
                    street        TEXT NOT NULL,
                    status        TEXT NOT NULL CHECK (status IN ('PENDING', 'COMPLETED', 'REJECTED', 'CANCELLED')),
                    reason        TEXT,
                    total_rub     INTEGER NOT NULL DEFAULT 0 CHECK (total_rub >= 0),
                    created_at    TEXT NOT NULL,
                    updated_at    TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS saga_steps (
                    id         INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_id   TEXT NOT NULL REFERENCES orders(order_id) ON DELETE CASCADE,
                    step       TEXT NOT NULL,
                    kind       TEXT NOT NULL CHECK (kind IN ('forward', 'compensation', 'result')),
                    status     TEXT NOT NULL,
                    detail     TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_saga_steps_order ON saga_steps(order_id, id);
                """
            )
        finally:
            conn.close()

    def create_order(
        self,
        order_id: str,
        customer_name: str,
        items: list[dict],
        city: str,
        street: str,
    ) -> None:
        now = utc_now()
        conn = open_connection(self.db_path)
        try:
            conn.execute(
                """
                INSERT INTO orders
                    (order_id, customer_name, items_json, city, street, status, reason, total_rub, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, 'PENDING', NULL, 0, ?, ?)
                """,
                (order_id, customer_name, dumps(items), city, street, now, now),
            )
        finally:
            conn.close()

    def set_total(self, order_id: str, total_rub: int) -> None:
        conn = open_connection(self.db_path)
        try:
            conn.execute(
                "UPDATE orders SET total_rub = ?, updated_at = ? WHERE order_id = ?",
                (total_rub, utc_now(), order_id),
            )
        finally:
            conn.close()

    def finish_order(self, order_id: str, status: str, reason: str | None) -> None:
        conn = open_connection(self.db_path)
        try:
            conn.execute(
                "UPDATE orders SET status = ?, reason = ?, updated_at = ? WHERE order_id = ?",
                (status, reason, utc_now(), order_id),
            )
        finally:
            conn.close()

    def add_step(
        self,
        order_id: str,
        step: str,
        kind: str,
        status: str,
        detail: str,
    ) -> None:
        conn = open_connection(self.db_path)
        try:
            conn.execute(
                """
                INSERT INTO saga_steps (order_id, step, kind, status, detail, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (order_id, step, kind, status, detail, utc_now()),
            )
        finally:
            conn.close()

    def get_order(self, order_id: str) -> dict | None:
        conn = open_connection(self.db_path)
        try:
            row = conn.execute(
                "SELECT * FROM orders WHERE order_id = ?", (order_id,)
            ).fetchone()
            if row is None:
                return None
            steps = conn.execute(
                "SELECT step, kind, status, detail, created_at FROM saga_steps WHERE order_id = ? ORDER BY id",
                (order_id,),
            ).fetchall()
            return self._order_to_dict(row, steps)
        finally:
            conn.close()

    def list_orders(self, limit: int = 20) -> list[dict]:
        conn = open_connection(self.db_path)
        try:
            rows = conn.execute(
                """
                SELECT order_id, customer_name, status, reason, total_rub, created_at, updated_at
                FROM orders
                ORDER BY rowid DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [
                {
                    "order_id": row["order_id"],
                    "customer_name": row["customer_name"],
                    "status": row["status"],
                    "reason": row["reason"],
                    "total_rub": row["total_rub"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
                for row in rows
            ]
        finally:
            conn.close()

    @staticmethod
    def _order_to_dict(row, steps) -> dict:
        return {
            "order_id": row["order_id"],
            "customer_name": row["customer_name"],
            "items": loads(row["items_json"]),
            "address": {"city": row["city"], "street": row["street"]},
            "status": row["status"],
            "reason": row["reason"],
            "total_rub": row["total_rub"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "steps": [
                {
                    "step": step["step"],
                    "kind": step["kind"],
                    "status": step["status"],
                    "detail": step["detail"],
                    "created_at": step["created_at"],
                }
                for step in steps
            ],
        }
