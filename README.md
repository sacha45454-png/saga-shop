# SagaShop — оркестрированная Saga для оформления заказа

[![CI](https://github.com/sacha45454-png/saga-shop/actions/workflows/ci.yml/badge.svg)](https://github.com/sacha45454-png/saga-shop/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-async-009688)
![Tests](https://img.shields.io/badge/tests-25-brightgreen)
![Docker Compose](https://img.shields.io/badge/Docker%20Compose-ready-2496ED)

**SagaShop** — сервис оформления заказа, построенный на паттерне **Saga с оркестрацией**. Заказ проходит через 4 независимых FastAPI-сервиса с собственными базами SQLite, а при отказе на любом шаге оркестратор запускает компенсирующие операции в обратном порядке — без распределённых транзакций (2PC).

## Архитектура

```text
                 ┌───────────────────────────────────────────────┐
HTTP / Swagger → │ orders :8080  — публичный API, оркестратор Saga │
                 └───────┬───────────────┬───────────────┬───────┘
                         │ HTTP          │ HTTP          │ HTTP
                 ┌───────▼───────┐ ┌─────▼─────────┐ ┌───▼───────────┐
                 │ inventory     │ │ payments      │ │ shipping      │
                 │ :8002         │ │ :8003         │ │ :8004         │
                 │ SQLite        │ │ SQLite        │ │ SQLite        │
                 └───────────────┘ └───────────────┘ └───────────────┘
```

- **orders** — публичный REST API, веб-панель наблюдения и оркестратор саги.
- **inventory** — каталог товаров, резервы и компенсация `release`.
- **payments** — авторизация платежей (лимит 50 000 ₽) и возврат `refund`.
- **shipping** — создание доставки; города Магадан, Норильск и Якутск не поддерживаются.

## Как работает Saga

Шаги вперёд: `inventory.reserve` → `payment.authorize` → `shipping.create`. Если шаг завершился ошибкой, оркестратор выполняет компенсации для уже пройденных шагов и фиксирует итог в журнале `saga_steps`.

| Сценарий | Итог | Компенсации |
|---|---|---|
| Успех: клавиатура + 2 мыши, Москва | `COMPLETED`, 12 900 ₽ | — |
| Банк отклонил платёж (ноутбук 78 000 ₽ > лимита) | `REJECTED`, `payment_declined` | `inventory.release` |
| Город не поддерживается (Магадан) | `CANCELLED`, `unsupported_destination` | `payment.refund`, `inventory.release` |
| Недостаточно товара (100 мышей при остатке 20) | `REJECTED`, `insufficient_stock` | не требуются — отказ на первом шаге |

## Стек

Python 3.11 · FastAPI · Pydantic · httpx · SQLite · Uvicorn · Docker Compose · pytest · GitHub Actions · uv

## Быстрый старт

Нужны Git, Docker и Docker Compose v2:

```bash
git clone https://github.com/sacha45454-png/saga-shop.git
cd saga-shop
docker compose up --build -d --wait
```

- Веб-панель: <http://localhost:8080>
- Swagger UI: <http://localhost:8080/docs>
- Health-check: <http://localhost:8080/health>

Пример заказа:

```bash
curl -s -X POST http://localhost:8080/api/orders \
  -H "Content-Type: application/json" \
  -d '{
    "customer_name": "Александр",
    "items": [
      {"product_id": "keyboard", "quantity": 1},
      {"product_id": "mouse", "quantity": 2}
    ],
    "address": {"city": "Москва", "street": "Невский проспект, 1"}
  }'
```

В ответе будет `"status": "COMPLETED"`, `"total_rub": 12900` и журнал `steps` с шагами саги и компенсаций. Остановить стенд: `docker compose down` (вместе с данными — `docker compose down -v`).

## API (orders service, `:8080`)

| Метод | Путь | Описание |
|---|---|---|
| `GET` | `/health` | проверка сервиса |
| `GET` | `/` | веб-панель наблюдения за заказами |
| `GET` | `/docs` | Swagger UI |
| `GET` | `/api/products` | каталог и остатки (прокси к `inventory`) |
| `POST` | `/api/orders` | оформить заказ (`201 Created`) |
| `GET` | `/api/orders` | список последних заказов |
| `GET` | `/api/orders/{order_id}` | заказ, шаги саги и компенсации |

Внутренние сервисы доступны только внутри Docker-сети: `inventory:8002`, `payments:8003`, `shipping:8004`.

## Тесты и CI

```bash
uv sync --locked
uv run --locked pytest -q
```

25 тестов: юнит-тесты сервисов и сквозные сценарии саги. В CI на GitHub Actions запускаются `pytest` и отдельный Docker Compose smoke-тест: 4 сценария саги, валидация `422`/`404` и проверка, что заказ сохраняется после перезапуска `orders`.

## Материалы

- [Полный отчёт с логами и скриншотами](docs/REPORT.md)
- [Презентация (PDF, 13 слайдов)](presentation/slides.pdf)
- [Текст выступления](presentation/speech.md)
- [Скриншоты](docs/screenshots)

![SagaShop dashboard](docs/screenshots/dashboard-success.png)

## Структура

```text
saga_shop/
├── orders/      # публичный API, оркестратор Saga, веб-панель
├── inventory/   # каталог, резервы, компенсация release
├── payments/    # авторизация платежей, refund
└── shipping/    # создание доставки
tests/           # unit + e2e тесты
docs/            # отчёт, логи, скриншоты
presentation/    # слайды и текст выступления
```
