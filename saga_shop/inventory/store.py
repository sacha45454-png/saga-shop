"""Хранилище Inventory Service (отдельная база данных inventory.db)."""

from __future__ import annotations

from .catalog import CATALOG
from ..common import dumps, loads, new_id, open_connection, utc_now


class InventoryError(Exception):
    """Базовая ошибка склада."""


class ProductNotFound(InventoryError):
    def __init__(self, product_id: str) -> None:
        super().__init__(f"Товар не найден: {product_id}")
        self.product_id = product_id


class InsufficientStock(InventoryError):
    def __init__(self, product_id: str, name: str, requested: int, available: int) -> None:
        super().__init__(f"Недостаточно товара {product_id}: запрошено {requested}, доступно {available}")
        self.product_id = product_id
        self.name = name
        self.requested = requested
        self.available = available


class ReservationNotFound(InventoryError):
    def __init__(self, order_id: str) -> None:
        super().__init__(f"Резерв для заказа не найден: {order_id}")
        self.order_id = order_id


class InventoryStore:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path

    def initialize(self) -> None:
        conn = open_connection(self.db_path)
        try:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS products (
                    product_id  TEXT PRIMARY KEY,
                    name        TEXT NOT NULL,
                    price_rub   INTEGER NOT NULL CHECK (price_rub > 0),
                    stock       INTEGER NOT NULL CHECK (stock >= 0),
                    position    INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS reservations (
                    reservation_id TEXT PRIMARY KEY,
                    order_id       TEXT NOT NULL UNIQUE,
                    status         TEXT NOT NULL CHECK (status IN ('RESERVED', 'RELEASED')),
                    items_json     TEXT NOT NULL,
                    total_rub      INTEGER NOT NULL CHECK (total_rub >= 0),
                    created_at     TEXT NOT NULL,
                    updated_at     TEXT NOT NULL
                );
                """
            )
            conn.execute("BEGIN IMMEDIATE")
            try:
                for position, product in enumerate(CATALOG):
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO products (product_id, name, price_rub, stock, position)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            product["product_id"],
                            product["name"],
                            product["price_rub"],
                            product["stock"],
                            position,
                        ),
                    )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        finally:
            conn.close()

    def list_products(self) -> list[dict]:
        conn = open_connection(self.db_path)
        try:
            rows = conn.execute(
                "SELECT product_id, name, price_rub, stock FROM products ORDER BY position"
            ).fetchall()
            return [
                {
                    "product_id": row["product_id"],
                    "name": row["name"],
                    "price_rub": row["price_rub"],
                    "stock": row["stock"],
                }
                for row in rows
            ]
        finally:
            conn.close()

    def get_reservation(self, order_id: str) -> dict | None:
        conn = open_connection(self.db_path)
        try:
            row = conn.execute(
                "SELECT * FROM reservations WHERE order_id = ?", (order_id,)
            ).fetchone()
            return self._reservation_to_dict(row) if row is not None else None
        finally:
            conn.close()

    def reserve(self, order_id: str, items: list[dict]) -> dict:
        """Зарезервировать товар. Идемпотентно по order_id."""
        totals: dict[str, int] = {}
        for item in items:
            product_id = item["product_id"]
            totals[product_id] = totals.get(product_id, 0) + int(item["quantity"])

        conn = open_connection(self.db_path)
        try:
            conn.execute("BEGIN IMMEDIATE")
            try:
                existing = conn.execute(
                    "SELECT * FROM reservations WHERE order_id = ?", (order_id,)
                ).fetchone()
                if existing is not None:
                    conn.execute("COMMIT")
                    return self._reservation_to_dict(existing)

                lines: list[dict] = []
                for product_id, quantity in totals.items():
                    product = conn.execute(
                        "SELECT product_id, name, price_rub, stock FROM products WHERE product_id = ?",
                        (product_id,),
                    ).fetchone()
                    if product is None:
                        raise ProductNotFound(product_id)
                    if product["stock"] < quantity:
                        raise InsufficientStock(
                            product_id,
                            product["name"],
                            quantity,
                            product["stock"],
                        )
                    lines.append(
                        {
                            "product_id": product_id,
                            "name": product["name"],
                            "quantity": quantity,
                            "unit_price_rub": product["price_rub"],
                            "line_total_rub": product["price_rub"] * quantity,
                        }
                    )

                total_rub = sum(line["line_total_rub"] for line in lines)
                now = utc_now()
                reservation_id = new_id("res")
                for line in lines:
                    conn.execute(
                        "UPDATE products SET stock = stock - ? WHERE product_id = ?",
                        (line["quantity"], line["product_id"]),
                    )
                conn.execute(
                    """
                    INSERT INTO reservations
                        (reservation_id, order_id, status, items_json, total_rub, created_at, updated_at)
                    VALUES (?, ?, 'RESERVED', ?, ?, ?, ?)
                    """,
                    (
                        reservation_id,
                        order_id,
                        dumps(lines),
                        total_rub,
                        now,
                        now,
                    ),
                )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise

            row = conn.execute(
                "SELECT * FROM reservations WHERE order_id = ?", (order_id,)
            ).fetchone()
            return self._reservation_to_dict(row)
        finally:
            conn.close()

    def release(self, order_id: str) -> dict:
        """Компенсация резерва: вернуть товар на склад. Идемпотентно."""
        conn = open_connection(self.db_path)
        try:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute(
                    "SELECT * FROM reservations WHERE order_id = ?", (order_id,)
                ).fetchone()
                if row is None:
                    raise ReservationNotFound(order_id)
                if row["status"] == "RELEASED":
                    conn.execute("COMMIT")
                    return self._reservation_to_dict(row)

                items = loads(row["items_json"])
                for item in items:
                    conn.execute(
                        "UPDATE products SET stock = stock + ? WHERE product_id = ?",
                        (item["quantity"], item["product_id"]),
                    )
                now = utc_now()
                conn.execute(
                    "UPDATE reservations SET status = 'RELEASED', updated_at = ? WHERE order_id = ?",
                    (now, order_id),
                )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise

            released = conn.execute(
                "SELECT * FROM reservations WHERE order_id = ?", (order_id,)
            ).fetchone()
            return self._reservation_to_dict(released)
        finally:
            conn.close()

    @staticmethod
    def _reservation_to_dict(row) -> dict:
        return {
            "reservation_id": row["reservation_id"],
            "order_id": row["order_id"],
            "status": row["status"],
            "items": loads(row["items_json"]),
            "total_rub": row["total_rub"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }
