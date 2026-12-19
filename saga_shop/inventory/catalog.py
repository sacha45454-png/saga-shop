"""Стартовый каталог склада.

Цены и остатки хранятся в БД каждого сервиса. Каталог засевается только при
первом запуске (INSERT OR IGNORE), поэтому остатки сохраняются между
перезапусками контейнера.
"""

CATALOG: list[dict[str, object]] = [
    {
        "product_id": "keyboard",
        "name": "Механическая клавиатура",
        "price_rub": 6500,
        "stock": 12,
    },
    {
        "product_id": "mouse",
        "name": "Беспроводная мышь",
        "price_rub": 3200,
        "stock": 20,
    },
    {
        "product_id": "monitor",
        "name": "Монитор 27″",
        "price_rub": 32000,
        "stock": 5,
    },
    {
        "product_id": "laptop",
        "name": "Ноутбук 14″",
        "price_rub": 78000,
        "stock": 3,
    },
    {
        "product_id": "headset",
        "name": "Наушники с микрофоном",
        "price_rub": 5400,
        "stock": 15,
    },
]
