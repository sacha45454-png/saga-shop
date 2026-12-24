# SagaShop — паттерн Saga: распределённые транзакции без 2PC

**Автор:** Кожевников Александр Николаевич, GitHub: [sacha45454-png](https://github.com/sacha45454-png)  
**Дисциплина:** «Программирование», 5 семестр (ПРОГ-5)  

[![CI](https://github.com/sacha45454-png/saga-shop/actions/workflows/ci.yml/badge.svg)](https://github.com/sacha45454-png/saga-shop/actions/workflows/ci.yml)

Учебный проект по теме **«Результаты исследования паттернов»** (дисциплина PROG-5, вариант 5): микросервисный паттерн **Saga** с **оркестрацией** на примере оформления заказа в интернет-магазине.

Четыре независимых FastAPI-сервиса (`orders`, `inventory`, `payments`, `shipping`), у каждого своя база SQLite. Оркестратор в сервисе заказов проводит сагу из трёх шагов вперёд — резерв товара → авторизация платежа → создание доставки — и при отказе на любом шаге запускает **компенсирующие операции** в обратном порядке. В проекте есть веб-панель наблюдения, Swagger UI, 25 автотестов, `Dockerfile`, `compose.yaml`, CI на GitHub Actions, презентация и текст выступления.

- Презентация: [`presentation/slides.pdf`](presentation/slides.pdf) (13 слайдов, 16:9), исходник [`presentation/slides.pptx`](presentation/slides.pptx)
- Текст выступления: [`presentation/speech.md`](presentation/speech.md) (хронометраж ~6–7 минут, привязан к слайдам)
- Генератор презентации: [`presentation/build_slides.py`](presentation/build_slides.py) (`python-pptx`, воспроизводимая сборка всех 13 слайдов)
- Логи и скриншоты: [`docs/logs/`](docs/logs), [`docs/screenshots/`](docs/screenshots)

## Содержание

- [Проблема: транзакция через несколько сервисов](#проблема-транзакция-через-несколько-сервисов)
- [Паттерн Saga](#паттерн-saga)
- [Сценарии SagaShop](#сценарии-sagashop)
- [Архитектура](#архитектура)
- [Структура репозитория](#структура-репозитория)
- [Быстрый старт: Docker Compose](#быстрый-старт-docker-compose)
- [Локальный запуск без Docker](#локальный-запуск-без-docker)
- [Переменные окружения](#переменные-окружения)
- [API](#api)
- [Как устроена Saga в коде](#как-устроена-saga-в-коде)
- [Веб-панель и Swagger UI](#веб-панель-и-swagger-ui)
- [Результаты проверки](#результаты-проверки)
- [Тесты pytest](#тесты-pytest)
- [Docker Compose и Dockerfile](#docker-compose-и-dockerfile)
- [CI: GitHub Actions](#ci-github-actions)
- [Ограничения прототипа и направления развития](#ограничения-прототипа-и-направления-развития)
- [Источники](#источники)

## Проблема: транзакция через несколько сервисов

В монолите оформить заказ просто: одна база, одна ACID-транзакция. Зарезервировали товар, списали деньги, создали доставку — зафиксировали. Любой сбой откатывает всё целиком.

В микросервисах склад, платежи и доставка — отдельные сервисы со своими базами данных. Одна транзакция их не охватывает. Возникают вопросы:

- что делать, если товар уже зарезервирован (остаток на складе уменьшен), а банк отклонил платёж?
- что делать, если деньги уже списаны, а служба доставки не приняла город?
- как не оставить систему в состоянии, где товар «завис» в резерве, а деньги списаны без заказа?

Распределённые транзакции вроде двухфазной фиксации (2PC / XA) в микросервисах на практике почти не применяют: на время протокола блокируются данные у всех участников, требуется их одновременная доступность, а координатор становится единой точкой отказа и узким местом. Паттерн **Saga** решает ту же задачу иначе: вместо одной большой транзакции — цепочка **локальных транзакций** и **компенсаций**.

## Паттерн Saga

**Saga** — последовательность локальных транзакций $T_1, T_2, \dots, T_n$, выполняемых в разных сервисах. Каждый сервис фиксирует свой шаг сразу в собственной базе. Если шаг $T_i$ завершился отказом, для уже выполненных шагов $T_{i-1}, \dots, T_1$ запускаются компенсирующие транзакции $C_{i-1}, \dots, C_1$ в строго обратном порядке. Если отказ произошёл на первом шаге, компенсировать нечего.

### Компенсация — не rollback

| | Rollback (ACID) | Компенсация (Saga) |
|---|---|---|
| Что это | откат незафиксированных изменений | новое бизнес-действие, противоположное выполненному |
| Видимость | промежуточных изменений не видно | промежуточные шаги уже зафиксированы и видны |
| Пример | `ROLLBACK` транзакции SQL | `payment.refund` (статус `REFUNDED`), `inventory.release` (статус `RELEASED`) |
| История | операция «как будто не выполнялась» | в базе остаются оба факта: списание и возврат |
| Ограничения | работает только внутри одной БД | нельзя «откатить» отправленное письмо или уехавший курьер; такие шаги ставят в конец саги |
| Требование | — | шаги и компенсации должны быть **идемпотентны**: повторы при сбоях сети не должны ломать состояние |

Именно поэтому в журнале SagaShop отказ платежа не удаляется: платёж навсегда остаётся в `payments.db` со статусом `DECLINED` (деньги не списывались), а резерв на складе переходит в `RELEASED` отдельным шагом-компенсацией.

### Оркестрация и хореография

| | Хореография | Оркестрация (выбрана в проекте) |
|---|---|---|
| Кто знает сценарий | все участники понемногу: каждый слушает события и решает, что делать дальше | один оркестратор |
| Связность | слабая | оркестратор знает всех участников (выше связность) |
| Читаемость и отладка | сценарий «размазан» по сервисам | весь сценарий в одном методе `OrderOrchestrator.place_order` |
| Тестирование | нужно поднимать несколько участников с событиями | достаточно одного e2e-теста через HTTP |
| Риск | неявные циклы и дублирующая логика | «божественный сервис» и единая точка отказа |

В учебном проекте четыре небольших сервиса, а главная ценность — наглядность, поэтому выбран вариант с **оркестратором** в сервисе `orders`.

## Сценарии SagaShop

Каталог и стартовые остатки:

| `product_id` | Товар | Цена | Остаток |
|---|---|---:|---:|
| `keyboard` | Механическая клавиатура | 6 500 ₽ | 12 |
| `mouse` | Беспроводная мышь | 3 200 ₽ | 20 |
| `monitor` | Монитор 27″ | 32 000 ₽ | 5 |
| `laptop` | Ноутбук 14″ | 78 000 ₽ | 3 |
| `headset` | Наушники с микрофоном | 5 400 ₽ | 15 |

Учебные ограничения участников (настраиваются переменными окружения):

- **Банк** (`payments`): `PAYMENT_LIMIT_RUB=50000` — платёж на сумму больше 50 000 ₽ получает статус `DECLINED` с причиной `limit_exceeded`.
- **Доставка** (`shipping`): `SHIPPING_UNSUPPORTED_CITIES=Магадан,Норильск,Якутск` — заказ в один из этих городов получает статус `REJECTED` с причиной `unsupported_destination`.

Четыре демонстрационных сценария:

| № | Заказ | Что происходит | Итог | Компенсации |
|---|---|---|---|---|
| 1 | `keyboard` ×1 + `mouse` ×2 → Москва, 12 900 ₽ | `inventory.reserve` ok → `payment.authorize` ok → `shipping.create` ok | `COMPLETED` | нет; остатки: клавиатура 12 → 11, мышь 20 → 18 |
| 2 | `laptop` ×1 → Москва, 78 000 ₽ | `inventory.reserve` ok → `payment.authorize` **failed** (`DECLINED · limit_exceeded`) → `inventory.release` ok | `REJECTED`, причина `payment_declined` | 1: резерв снят; остаток ноутбуков 3 → 3; платёж остался `DECLINED` |
| 3 | `monitor` ×1 → Магадан, 32 000 ₽ | `inventory.reserve` ok → `payment.authorize` ok → `shipping.create` **failed** (`unsupported_destination`) → `payment.refund` ok → `inventory.release` ok | `CANCELLED`, причина `unsupported_destination` | 2: платёж `REFUNDED`, резерв `RELEASED`; остаток мониторов 5 → 5 |
| 4 | `mouse` ×100 при остатке 20 | `inventory.reserve` **failed** (`insufficient_stock`) | `REJECTED`, причина `insufficient_stock` | нет: отказ на первом шаге, побочных эффектов нет |

Дополнительно: неизвестный товар → `inventory.reserve` failed (`product_not_found`), заказ `REJECTED` с причиной `product_not_found`; невалидный запрос → `422`; неизвестный номер заказа → `404`.

## Архитектура

```mermaid
flowchart LR
    U["Браузер / curl / Swagger UI"] -->|"HTTP :8080 (Docker)<br/>:8001 (локально)"| O

    subgraph ORD["orders · оркестратор + REST + веб-панель"]
        O["FastAPI<br/>OrderOrchestrator.place_order"]
        ODB[("orders.db<br/>orders · saga_steps")]
        O --- ODB
    end

    O -->|"1 · POST /inventory/reservations"| I["inventory · :8002"]
    I --- IDB[("inventory.db<br/>products · reservations")]
    O -->|"2 · POST /payments"| P["payments · :8003"]
    P --- PDB[("payments.db<br/>payments")]
    O -->|"3 · POST /shipments"| S["shipping · :8004"]
    S --- SDB[("shipping.db<br/>shipments")]

    O -.->|"C₁ · POST .../release"| I
    O -.->|"C₂ · POST .../refund"| P
```

| Сервис | Порт локально | Порт в Docker | Своя БД | Ответственность |
|---|---|---|---|---|
| `orders` | 8001 | 8080 → 8001 (только он опубликован наружу) | `orders.db` | REST API, веб-панель, Swagger, оркестратор саги, журнал шагов |
| `inventory` | 8002 | только внутри сети Compose | `inventory.db` | каталог, остатки, резервы и их снятие |
| `payments` | 8003 | только внутри сети Compose | `payments.db` | авторизация платежа, лимит банка, возврат |
| `shipping` | 8004 | только внутри сети Compose | `shipping.db` | создание отправления, список недоступных городов, отмена |

Общих таблиц и «общей базы» между сервисами нет: каждый владеет только своей SQLite-базой. Взаимодействие — только по HTTP через JSON API. В Docker Compose для каждой БД выделен отдельный named volume (`orders-data`, `inventory-data`, `payments-data`, `shipping-data`), а оркестратор стартует после того, как все три участника прошли healthcheck.

## Структура репозитория

```text
.
├── .dockerignore
├── .gitattributes
├── .github/workflows/ci.yml      # CI: pytest и Docker Compose smoke-тест сценариев саги
├── .gitignore
├── .python-version               # 3.11
├── Dockerfile                    # один образ python:3.11-slim-bookworm + uv
├── compose.yaml                  # 4 сервиса, 4 named volume, healthcheck, depends_on
├── pyproject.toml                # зависимости и настройки pytest
├── uv.lock                       # зафиксированные версии зависимостей
├── README.md                     # этот отчёт
├── saga_shop/
│   ├── __init__.py
│   ├── common.py                 # утилиты: id, время, env, SQLite-соединение
│   ├── orders/
│   │   ├── app.py                # FastAPI: REST API, веб-панель, Swagger, lifespan
│   │   ├── orchestrator.py       # OrderOrchestrator — сценарий саги и компенсации
│   │   ├── schemas.py            # Pydantic-схемы заказа, шага и товара
│   │   ├── store.py              # OrdersStore: orders + журнал saga_steps
│   │   └── static/index.html     # веб-панель SagaShop (без внешних зависимостей)
│   ├── inventory/
│   │   ├── app.py                # HTTP-сервис склада
│   │   ├── catalog.py            # стартовый каталог из 5 товаров
│   │   └── store.py              # InventoryStore: reserve / release в BEGIN IMMEDIATE
│   ├── payments/
│   │   ├── app.py                # HTTP-сервис платежей
│   │   └── store.py              # PaymentsStore: authorize / refund с лимитом
│   └── shipping/
│       ├── app.py                # HTTP-сервис доставки
│       └── store.py              # ShippingStore: create / cancel, недоступные города
├── scripts/
│   ├── run_local.py              # запуск всех 4 сервисов локально без Docker
│   └── demo_check.py             # сквозная проверка живого стенда по HTTP
├── tests/
│   ├── conftest.py               # фикстура live_services: 4 uvicorn-процесса, 4 БД
│   ├── test_inventory.py         # 7 модульных тестов склада
│   ├── test_payments.py          # 6 модульных тестов платежей
│   ├── test_shipping.py          # 6 модульных тестов доставки
│   └── test_saga_flow.py         # 6 сквозных e2e-тестов всех сценариев саги
├── presentation/
│   ├── slides.pdf                # презентация, 13 слайдов
│   ├── slides.pptx               # редактируемый исходник
│   ├── speech.md                 # текст выступления
│   ├── build_slides.py           # сборка slides.pptx
│   ├── deck_lib.py               # общие примитивы оформления слайдов
│   ├── slides_part1.py           # слайды 1–7: теория и архитектура
│   ├── slides_part2.py           # слайды 8–11: код и три демо-сценария
│   └── slides_part3.py           # слайды 12–13: тесты, CI, границы, выводы
└── docs/
    ├── logs/                     # реальные логи: pytest, demo-проверка, пример ответа API, логи CI
    └── screenshots/              # скриншоты веб-панели (3 сценария) и Swagger UI
```

## Быстрый старт: Docker Compose

Требуются Git, Docker и Docker Compose v2. Команды выполняются из корня репозитория.

```bash
git clone https://github.com/sacha45454-png/saga-shop.git
cd saga-shop

docker compose up --build -d --wait   # сборка образа, старт 4 сервисов, ожидание healthcheck
docker compose ps
```

После запуска открываются:

- <http://localhost:8080/> — веб-панель SagaShop (каталог, оформление заказа, история и журнал шагов);
- <http://localhost:8080/docs> — Swagger UI сервиса заказов;
- <http://localhost:8080/api/products> — каталог (проксируется из `inventory`);
- <http://localhost:8080/health> — healthcheck.

Сквозная проверка всех сценариев по HTTP (из корня репозитория, нужен `uv`):

```bash
uv run --locked python -X utf8 scripts/demo_check.py --base-url http://localhost:8080
```

Примеры запросов:

```bash
# 1. Успешный заказ: клавиатура + 2 мыши, Москва → COMPLETED, 12 900 ₽
curl -s -X POST http://localhost:8080/api/orders \
  -H 'Content-Type: application/json' \
  -d '{"customer_name":"Александр","items":[{"product_id":"keyboard","quantity":1},{"product_id":"mouse","quantity":2}],"address":{"city":"Москва","street":"Невский проспект, 28"}}'

# 2. Банк отклонил платёж (78 000 ₽ > лимита 50 000 ₽) → REJECTED, резерв снят
curl -s -X POST http://localhost:8080/api/orders \
  -H 'Content-Type: application/json' \
  -d '{"customer_name":"Александр","items":[{"product_id":"laptop","quantity":1}],"address":{"city":"Москва","street":"Невский проспект, 28"}}'

# 3. Доставка не приняла город → CANCELLED, возврат платежа и снятие резерва
curl -s -X POST http://localhost:8080/api/orders \
  -H 'Content-Type: application/json' \
  -d '{"customer_name":"Александр","items":[{"product_id":"monitor","quantity":1}],"address":{"city":"Магадан","street":"Портовый переулок, 3"}}'

# 4. Нет на складе (100 мышей при остатке 20) → REJECTED на первом шаге
curl -s -X POST http://localhost:8080/api/orders \
  -H 'Content-Type: application/json' \
  -d '{"customer_name":"Александр","items":[{"product_id":"mouse","quantity":100}],"address":{"city":"Москва","street":"Невский проспект, 28"}}'

# История заказов и журнал конкретного заказа
curl -s 'http://localhost:8080/api/orders?limit=10'
curl -s http://localhost:8080/api/orders/ord_200161f30a5b
```

Остановить стенд (с удалением томов с данными):

```bash
docker compose down -v
```

## Локальный запуск без Docker

Нужны [uv](https://docs.astral.sh/uv/getting-started/installation/) и Python 3.11 (версия указана в `.python-version`, `uv` скачает её сам). Docker не требуется: скрипт `scripts/run_local.py` поднимает четыре процесса `uvicorn` на портах 8001–8004 и четыре SQLite-базы в каталоге `.data/` (он в `.gitignore`).

```bash
uv python install 3.11
uv sync --locked

# Запустить все 4 сервиса (Ctrl+C — корректная остановка)
uv run --locked python -X utf8 scripts/run_local.py
```

Скрипт печатает адреса и ждёт, пока все сервисы ответят на `/health`:

```text
[start] inventory http://127.0.0.1:8002  (saga_shop.inventory.app:app)
[start] payments  http://127.0.0.1:8003  (saga_shop.payments.app:app)
[start] shipping  http://127.0.0.1:8004  (saga_shop.shipping.app:app)
[start] orders    http://127.0.0.1:8001  (saga_shop.orders.app:app)

SagaShop готов:
  Веб-панель : http://127.0.0.1:8001/
  Swagger UI : http://127.0.0.1:8001/docs
  Каталог    : http://127.0.0.1:8001/api/products
Остановка: Ctrl+C
```

В другом терминале:

```bash
uv run --locked python -X utf8 scripts/demo_check.py --base-url http://127.0.0.1:8001
```

В Windows PowerShell команды те же; флаг `-X utf8` включает UTF-8 для вывода кириллицы. Порты локального стенда можно переопределить переменными `INVENTORY_PORT`, `PAYMENTS_PORT`, `SHIPPING_PORT`, `ORDERS_PORT` (см. таблицу ниже). Каталог `.data/` создаётся автоматически; чтобы начать с чистыми остатками, удалите его при остановленном стенде.

## Переменные окружения

| Переменная | Где читается | Назначение | По умолчанию |
|---|---|---|---|
| `ORDERS_DB_PATH` | `orders` | путь к SQLite-базе заказов и журнала шагов | `/data/orders.db` |
| `INVENTORY_DB_PATH` | `inventory` | путь к SQLite-базе склада | `/data/inventory.db` |
| `PAYMENTS_DB_PATH` | `payments` | путь к SQLite-базе платежей | `/data/payments.db` |
| `SHIPPING_DB_PATH` | `shipping` | путь к SQLite-базе доставки | `/data/shipping.db` |
| `INVENTORY_URL` | `orders` | базовый URL сервиса склада | `http://127.0.0.1:8002` |
| `PAYMENTS_URL` | `orders` | базовый URL сервиса платежей | `http://127.0.0.1:8003` |
| `SHIPPING_URL` | `orders` | базовый URL сервиса доставки | `http://127.0.0.1:8004` |
| `ORCHESTRATOR_TIMEOUT_SECONDS` | `orders` | таймаут HTTP-запросов оркестратора к участникам | `5` |
| `PAYMENT_LIMIT_RUB` | `payments` | учебный лимит банка: сумма больше лимита → `DECLINED` | `50000` |
| `SHIPPING_UNSUPPORTED_CITIES` | `shipping` | недоступные города через запятую (сравнение без учёта регистра) | `Магадан,Норильск,Якутск` |
| `INVENTORY_PORT`, `PAYMENTS_PORT`, `SHIPPING_PORT`, `ORDERS_PORT` | `scripts/run_local.py` | порты локального стенда без Docker | `8002`, `8003`, `8004`, `8001` |

В `compose.yaml` значения по умолчанию заданы явно:

```yaml
payments:
  environment:
    PAYMENTS_DB_PATH: /data/payments.db
    PAYMENT_LIMIT_RUB: "50000"

shipping:
  environment:
    SHIPPING_DB_PATH: /data/shipping.db
    SHIPPING_UNSUPPORTED_CITIES: "Магадан,Норильск,Якутск"

orders:
  environment:
    ORDERS_DB_PATH: /data/orders.db
    INVENTORY_URL: http://inventory:8002
    PAYMENTS_URL: http://payments:8003
    SHIPPING_URL: http://shipping:8004
    ORCHESTRATOR_TIMEOUT_SECONDS: "5"
```

При локальном запуске `scripts/run_local.py` сам выставляет `*_DB_PATH` в `.data/` и `*_URL` на `127.0.0.1`. Если сервис запускается вручную через `uvicorn`, значения по умолчанию для `*_DB_PATH` указывают на `/data/*.db` (как в контейнере), поэтому для Windows/Linux без Docker задайте пути явно.

## API

### Orders Service — публичный API (порт 8080 в Docker, 8001 локально)

| Метод и путь | Ответ | Описание |
|---|---|---|
| `GET /health` | `200 {"status":"ok","service":"orders"}` | healthcheck |
| `GET /` | `200 text/html` | веб-панель SagaShop |
| `GET /docs`, `GET /openapi.json` | `200` | Swagger UI и схема OpenAPI |
| `GET /api/products` | `200 list[ProductOut]` | каталог из `inventory`; если склад недоступен — `503 {"detail":{"code":"inventory_unavailable",...}}` |
| `POST /api/orders` | `201 OrderOut` | оформить заказ: запускает сагу целиком и возвращает итоговый заказ с журналом шагов |
| `GET /api/orders?limit=20` | `200 list[OrderSummaryOut]` | последние заказы (кратко, без шагов), `limit` от 1 до 100 |
| `GET /api/orders/{order_id}` | `200 OrderOut` или `404 {"detail":{"code":"order_not_found",...}}` | заказ целиком: позиции, адрес, статус, причина, сумма, журнал шагов |

Тело `POST /api/orders` (`OrderCreate`, лишние поля запрещены — `extra="forbid"`):

```json
{
  "customer_name": "Александр",
  "items": [
    {"product_id": "keyboard", "quantity": 1},
    {"product_id": "mouse", "quantity": 2}
  ],
  "address": {"city": "Москва", "street": "Невский проспект, 28"}
}
```

Ограничения валидации: `customer_name` — 1–120 символов; `items` — от 1 до 20 позиций, `product_id` — 1–64 символа, `quantity` — от 1 до 1000; `city` — 1–100 символов, `street` — 1–200 символов. Нарушение даёт `422 Unprocessable Entity`.

Реальный ответ `201 Created` на успешный заказ (полный файл — [`docs/logs/sample-order.json`](docs/logs/sample-order.json), стенд запускался локально 2026-12-19):

```json
{
  "order_id": "ord_200161f30a5b",
  "customer_name": "Проверка · успех",
  "status": "COMPLETED",
  "reason": null,
  "total_rub": 12900,
  "created_at": "2026-12-19T20:09:03.068Z",
  "updated_at": "2026-12-19T20:09:03.794Z",
  "items": [
    {"product_id": "keyboard", "quantity": 1},
    {"product_id": "mouse", "quantity": 2}
  ],
  "address": {"city": "Москва", "street": "Невский проспект, 28"},
  "steps": [
    {"step": "inventory.reserve", "kind": "forward", "status": "ok", "detail": "Резерв res_29f7631add59 на 12 900 ₽ · позиций: 2", "created_at": "2026-12-19T20:09:03.300Z"},
    {"step": "payment.authorize", "kind": "forward", "status": "ok", "detail": "Платёж pay_83b65c7fdd05 авторизован на 12 900 ₽", "created_at": "2026-12-19T20:09:03.462Z"},
    {"step": "shipping.create", "kind": "forward", "status": "ok", "detail": "Доставка shp_3d8f6934b9bb создана · Москва, Невский проспект, 28", "created_at": "2026-12-19T20:09:03.636Z"},
    {"step": "saga.result", "kind": "result", "status": "completed", "detail": "Все шаги выполнены: товар зарезервирован, платёж авторизован, доставка создана", "created_at": "2026-12-19T20:09:03.794Z"}
  ]
}
```

### Внутренние API участников

Эти сервисы не публикуются наружу в Docker Compose; оркестратор обращается к ним по именам `inventory:8002`, `payments:8003`, `shipping:8004`.

**Inventory Service (`inventory`)**

| Метод и путь | Ответ | Описание |
|---|---|---|
| `GET /health` | `200 {"status":"ok","service":"inventory"}` | healthcheck |
| `GET /inventory/products` | `200` | каталог: `product_id`, `name`, `price_rub`, `stock` |
| `GET /inventory/reservations/{order_id}` | `200` / `404 reservation_not_found` | резерв по заказу |
| `POST /inventory/reservations` | `201` / `404 product_not_found` / `409 insufficient_stock` | зарезервировать товар. Идемпотентно по `order_id`: повтор возвращает существующий резерв и не списывает остаток второй раз. Если хотя бы одной позиции не хватает, транзакция откатывается целиком — остатки не меняются. Тело: `{"order_id": "...", "items": [{"product_id": "...", "quantity": 1}]}` |
| `POST /inventory/reservations/{order_id}/release` | `200` / `404 reservation_not_found` | компенсация: вернуть товар на склад, статус резерва `RELEASED`. Повторный вызов идемпотентен — остаток не увеличивается дважды |

**Payments Service (`payments`)**

| Метод и путь | Ответ | Описание |
|---|---|---|
| `GET /health` | `200 {"status":"ok","service":"payments"}` | healthcheck |
| `GET /payments/{order_id}` | `200` / `404 payment_not_found` | платёж по заказу |
| `POST /payments` | `201` | авторизация. Тело: `{"order_id": "...", "amount_rub": 12900, "currency": "RUB"}`. Сумма ≤ `PAYMENT_LIMIT_RUB` → статус `AUTHORIZED`; больше лимита → `DECLINED`, `reason: "limit_exceeded"`. Идемпотентно по `order_id` |
| `POST /payments/{order_id}/refund` | `200` / `404 payment_not_found` / `409 refund_not_allowed` | компенсация: `AUTHORIZED` → `REFUNDED`. Повторный возврат идемпотентен. Отклонённый платёж (`DECLINED`) вернуть нельзя — `409 refund_not_allowed`, ведь деньги не списывались |

**Shipping Service (`shipping`)**

| Метод и путь | Ответ | Описание |
|---|---|---|
| `GET /health` | `200 {"status":"ok","service":"shipping"}` | healthcheck |
| `GET /shipments/{order_id}` | `200` / `404 shipment_not_found` | отправление по заказу |
| `POST /shipments` | `201` | создать доставку. Тело: `{"order_id": "...", "address": {"city": "...", "street": "..."}}`. Город из `SHIPPING_UNSUPPORTED_CITIES` → статус `REJECTED`, `reason: "unsupported_destination"`, иначе `CREATED`. Идемпотентно по `order_id` |
| `POST /shipments/{order_id}/cancel` | `200` / `404 shipment_not_found` / `409 cancel_not_allowed` | компенсация: `CREATED` → `CANCELLED`, повтор идемпотентен; отменять `REJECTED` не нужно (`409`) |

Во всех сервисах ошибки бизнес-логики возвращаются в едином формате FastAPI: `{"detail": {"code": "...", ...}}`; оркестратор извлекает `code` и превращает отказ в шаг журнала с причиной, а не в необработанное исключение.

## Как устроена Saga в коде

### Маршрут саги

```text
POST /api/orders
  │
  ├─ orders: создать заказ со статусом PENDING (orders.db)
  │
  ├─ 1. inventory.reserve ──── отказ (insufficient_stock / product_not_found / inventory_unavailable)
  │       │                         └─→ REJECTED, компенсаций нет
  │       └─ ok (резерв RESERVED, total_rub)
  │
  ├─ 2. payment.authorize ─── отказ (DECLINED / payment_unavailable)
  │       │                         └─→ C₁ inventory.release ──→ REJECTED (payment_declined / payment_unavailable)
  │       └─ ok (AUTHORIZED)
  │
  └─ 3. shipping.create ───── отказ (unsupported_destination / shipping_unavailable)
          │                         └─→ C₂ payment.refund ─→ C₁ inventory.release ──→ CANCELLED
          └─ ok (CREATED) ──→ COMPLETED
```

### Шаги и компенсации в журнале `saga_steps`

Каждый шаг пишется отдельной строкой в таблицу `saga_steps` (`orders.db`): `step`, `kind`, `status`, `detail`, `created_at`. Поле `kind` показывает роль записи:

| `kind` | `step` | Возможные `status` | Смысл |
|---|---|---|---|
| `forward` | `inventory.reserve` | `ok`, `failed` | шаг вперёд: резерв на складе |
| `forward` | `payment.authorize` | `ok`, `failed` | шаг вперёд: авторизация платежа |
| `forward` | `shipping.create` | `ok`, `failed` | шаг вперёд: создание доставки |
| `compensation` | `inventory.release` | `ok`, `failed` | компенсация резерва (C₁) |
| `compensation` | `payment.refund` | `ok`, `failed` | компенсация платежа (C₂) |
| `result` | `saga.result` | `completed`, `rejected`, `cancelled` | итог саги |

Итоговые статусы заказа (`orders.status`):

| Статус | Когда выставляется | Возможные `reason` |
|---|---|---|
| `PENDING` | заказ создан, сага выполняется; остаётся навсегда, если процесс оркестратора упал посреди саги (в прототипе нет автовосстановления) | — |
| `COMPLETED` | все три шага вперёд выполнены | `null` |
| `REJECTED` | отказ на складе или в платежах; при отказе платежа резерв компенсирован | `insufficient_stock`, `product_not_found`, `inventory_unavailable`, `payment_declined`, `payment_unavailable` |
| `CANCELLED` | отказ на доставке; выполнены `payment.refund` и `inventory.release` | `unsupported_destination`, `shipping_unavailable` |

### Код оркестратора

Вся логика саги — в методе `OrderOrchestrator.place_order` ([`saga_shop/orders/orchestrator.py`](saga_shop/orders/orchestrator.py)); ниже — сокращённый фрагмент, имена шагов и логика реальные:

```python
order_id = new_id("ord")
self.store.create_order(order_id, ...)                 # PENDING

# Шаг 1. Склад: резерв товара
res = await self._reserve_inventory(order_id, items)
if res.status != "RESERVED":
    return self._finish(order_id, "REJECTED", res.reason)   # компенсировать нечего

# Шаг 2. Платежи: авторизация на сумму резерва
pay = await self._authorize_payment(order_id, res.total_rub)
if pay.status != "AUTHORIZED":
    await self._release_inventory(order_id, res.id)         # C₁
    return self._finish(order_id, "REJECTED", "payment_declined")

# Шаг 3. Доставка: создание отправления
ship = await self._create_shipment(order_id, address)
if ship.status != "CREATED":
    await self._refund_payment(order_id, pay.id)            # C₂
    await self._release_inventory(order_id, res.id)         # C₁
    return self._finish(order_id, "CANCELLED", ship.reason)

return self._finish(order_id, "COMPLETED", None)
```

Фактический код дополнительно обрабатывает сетевые ошибки и таймауты (`httpx.HTTPError`), неожиданные HTTP-коды и непустые `detail.code` участников: каждый такой случай превращается в запись `failed` в журнале и соответствующий `reason`, после чего выполняются те же компенсации. После компенсаций вызывается `_finish`, который обновляет статус заказа и добавляет итоговую запись `saga.result`.

### Идемпотентность и согласованность

- **Ключ идемпотентности** во всех трёх участниках — `order_id` (`UNIQUE` в таблицах `reservations`, `payments`, `shipments`). Повторный `POST` с тем же `order_id` возвращает уже существующую запись и не выполняет побочных действий: повторный `reserve` не списывает остаток второй раз, повторный `release` не возвращает товар дважды, повторный `refund` не меняет `REFUNDED`, повторный `cancel` не меняет `CANCELLED`.
- **Атомарность на складе**: `reserve` и `release` выполняются в транзакции `BEGIN IMMEDIATE` (`isolation_level=None`, `PRAGMA busy_timeout=5000`). Проверка остатков и их списание происходят под одной блокировкой записи; при нехватке любой позиции срабатывает `ROLLBACK`, поэтому частичного резерва не возникает. Остатки защищены ограничением `CHECK (stock >= 0)`.
- **Порядок компенсаций**: строго обратный порядку прямых шагов. Отказ доставки запускает сначала `payment.refund`, затем `inventory.release`.
- **Ошибка компенсации**: если компенсирующий вызов сам завершился ошибкой (сервис недоступен или вернул не `200`), это фиксируется в журнале шагом `kind="compensation"`, `status="failed"` с пояснением `Компенсация не выполнена: ...`; оркестратор продолжает оставшиеся компенсации и завершает заказ. Автоматических повторов и ручного разбора в прототипе нет — см. [ограничения](#ограничения-прототипа-и-направления-развития).
- **Взаимодействие по HTTP**: оркестратор использует один `httpx.AsyncClient` с таймаутом `ORCHESTRATOR_TIMEOUT_SECONDS` (по умолчанию 5 с), создаётся в `lifespan` и закрывается при остановке приложения.

## Веб-панель и Swagger UI

Веб-панель встроена в `orders` (`saga_shop/orders/static/index.html`, один файл без внешних CDN): каталог с остатками, форма заказа с выбором товаров и количества, быстрые кнопки четырёх сценариев, история заказов и таймлайн журнала шагов с цветовым кодированием (зелёный — `ok`, красный — `failed`, янтарный — компенсация).

Сценарий 1 — успешный заказ (`COMPLETED`):

![Веб-панель: успешный заказ](docs/screenshots/dashboard-success.png)

Сценарий 2 — банк отклонил платёж, склад компенсирован (`REJECTED`):

![Веб-панель: отказ платежа и компенсация резерва](docs/screenshots/dashboard-payment-declined.png)

Сценарий 3 — доставка не приняла город, две компенсации (`CANCELLED`):

![Веб-панель: отказ доставки, возврат платежа и снятие резерва](docs/screenshots/dashboard-shipping-failure.png)

Swagger UI сервиса заказов (`/docs`):

![Swagger UI Orders Service](docs/screenshots/swagger.png)

Эти же скриншоты использованы на слайдах 9–11 презентации.

## Результаты проверки

Живой стенд из четырёх `uvicorn`-процессов запускался локально 2026-12-19 (Windows, Python 3.11.18, без Docker — Docker Engine в локальной среде отсутствует). Скрипт `scripts/demo_check.py --base-url http://127.0.0.1:8001` прошёл все проверки; полный вывод сохранён в [`docs/logs/demo-check.log`](docs/logs/demo-check.log):

```text
SagaShop live check: http://127.0.0.1:8001
health: {'status': 'ok', 'service': 'orders'}
UI, Swagger UI and OpenAPI are available
stock before: {'keyboard': 12, 'mouse': 20, 'monitor': 5, 'laptop': 3, 'headset': 15}
1. success: ord_200161f30a5b COMPLETED total=12900 steps=inventory.reserve[ok] -> payment.authorize[ok] -> shipping.create[ok] -> saga.result[completed]
2. payment declined: ord_4073375763df REJECTED reason=payment_declined steps=inventory.reserve[ok] -> payment.authorize[failed] -> inventory.release[ok] -> saga.result[rejected]
3. shipping rejected: ord_a536aa348f1e CANCELLED reason=unsupported_destination steps=inventory.reserve[ok] -> payment.authorize[ok] -> shipping.create[failed] -> payment.refund[ok] -> inventory.release[ok] -> saga.result[cancelled]
4. insufficient stock: ord_69a1aff35078 REJECTED reason=insufficient_stock steps=inventory.reserve[failed] -> saga.result[rejected]
5. validation 422, unknown order 404, unknown product rejected
OK: все сценарии SagaShop прошли
```

Что проверяет `demo_check.py`:

- `GET /health`, `/`, `/docs`, `/openapi.json` доступны, в HTML панели есть `SagaShop`, в Swagger — `Swagger UI`;
- сценарий 1: `COMPLETED`, `total_rub == 12900`, ровно 4 записи журнала в ожидаемом порядке, остатки `keyboard` и `mouse` уменьшились на 1 и 2, `GET /api/orders/{id}` возвращает тот же заказ;
- сценарий 2: `REJECTED`, `reason == "payment_declined"`, 78 000 ₽, шаги `reserve[ok] → authorize[failed] → release[ok] → result[rejected]`, остаток `laptop` не изменился;
- сценарий 3: `CANCELLED`, `reason == "unsupported_destination"`, шаги `reserve[ok] → authorize[ok] → create[failed] → payment.refund[ok] → inventory.release[ok] → result[cancelled]`, остаток `monitor` не изменился;
- сценарий 4: `REJECTED`, `reason == "insufficient_stock"`, шаги `reserve[failed] → result[rejected]`, ни одной компенсации, остатки не изменились;
- `POST /api/orders` с пустым списком `items` → `422`; `GET /api/orders/ord_does_not_exist` → `404`; заказ с неизвестным товаром `teapot` → `REJECTED`, `product_not_found`.

Сводка по сценариям:

| Сценарий | Заказ | Итог | Причина | Журнал шагов | Побочные эффекты |
|---|---|---|---|---|---|
| 1. Успех | `keyboard` ×1 + `mouse` ×2, Москва | `COMPLETED` | — | `reserve[ok] → authorize[ok] → create[ok] → result[completed]` | остатки списаны на 1 и 2 |
| 2. Отказ банка | `laptop` ×1, 78 000 ₽ | `REJECTED` | `payment_declined` | `reserve[ok] → authorize[failed] → release[ok] → result[rejected]` | резерв снят; платёж `DECLINED`; остаток ноутбуков 3 → 3 |
| 3. Отказ доставки | `monitor` ×1, Магадан | `CANCELLED` | `unsupported_destination` | `reserve[ok] → authorize[ok] → create[failed] → refund[ok] → release[ok] → result[cancelled]` | платёж `REFUNDED`, резерв `RELEASED`; остаток мониторов 5 → 5 |
| 4. Нет на складе | `mouse` ×100 | `REJECTED` | `insufficient_stock` | `reserve[failed] → result[rejected]` | нет, компенсаций нет |
| 5. Валидация и ошибки | пустой `items` / неизвестный заказ / `teapot` | `422` / `404` / `REJECTED` | — / — / `product_not_found` | `reserve[failed] → result[rejected]` для `teapot` | нет |

Дополнительно проверено локально:

- `uv lock --check` — код возврата `0`;
- `docker-compose.exe -f compose.yaml config --quiet` (Docker Compose v5.8.1, без Docker Engine) — код возврата `0`;
- `actionlint .github/workflows/ci.yml` — код возврата `0`;
- сборка презентации `python presentation/build_slides.py` — 13 слайдов, экспорт в PDF и PNG через PowerPoint, все слайды визуально проверены.

## Тесты pytest

25 тестов в [`tests/`](tests): 19 модульных (каждый сервис отдельно, через `TestClient` и временную SQLite-базу) и 6 сквозных e2e. E2e-фикстура `live_services` из `tests/conftest.py` поднимает **четыре настоящих процесса `uvicorn`** на свободных портах с отдельными временными базами и общается с ними по HTTP через `httpx`.

```bash
uv sync --locked
uv run --locked pytest -q
```

Результат локального прогона ([`docs/logs/pytest.log`](docs/logs/pytest.log)):

```text
.........................                                                [100%]
25 passed in 3.10s
```

Соответствие тестов сценариям и требованиям паттерна:

| Файл | Тестов | Что проверяет |
|---|---:|---|
| `tests/test_inventory.py` | 7 | каталог из 5 товаров; `reserve` уменьшает остаток и идемпотентен по `order_id`; одинаковые позиции в заказе агрегируются, сумма считается верно; при нехватке хотя бы одного товара откатываются все позиции (`insufficient_stock`); `release` возвращает остаток ровно один раз (повтор идемпотентен); неизвестный товар → `404`; валидация `422` |
| `tests/test_payments.py` | 6 | `authorize` → `AUTHORIZED` и идемпотентный повтор; граница лимита (`amount == limit` проходит, `limit + 1` → `DECLINED`, `limit_exceeded`); `refund` переводит `AUTHORIZED` → `REFUNDED` и идемпотентен; неизвестный платёж → `404`; валидация `422`; настраиваемый лимит |
| `tests/test_shipping.py` | 6 | `create` → `CREATED` и идемпотентный повтор; недоступный город → `REJECTED`, `unsupported_destination`; `cancel` → `CANCELLED` и идемпотентен; неизвестное отправление → `404`; валидация `422`; свой список недоступных городов |
| `tests/test_saga_flow.py` | 6 | e2e на 4 живых сервисах: успешная сага (`COMPLETED`, остатки списаны, 4 шага); отказ платежа (резерв снят, остаток восстановлен, `payment_declined`); отказ доставки (возврат платежа и резерва, `CANCELLED`, `unsupported_destination`); нехватка товара (`REJECTED` на шаге 1, ни одной компенсации, остатки не изменились); неизвестный товар + `422` + `404`; доступность веб-панели, `/docs` и `/health` |

Модульные тесты склада, платежей и доставки отдельно проверяют, что повторные вызовы (`reserve`, `release`, `authorize`, `refund`, `create`, `cancel`) не выполняют операцию дважды, а «запрещённые» компенсации (`refund` для `DECLINED`, `cancel` для `REJECTED`) возвращают `409`. В CI те же тесты запускаются в job `tests` на Ubuntu с Python 3.11.

## Docker Compose и Dockerfile

### `Dockerfile`

```dockerfile
FROM python:3.11-slim-bookworm

COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev

COPY saga_shop ./saga_shop
RUN mkdir -p /data

EXPOSE 8001 8002 8003 8004

CMD ["/app/.venv/bin/uvicorn", "saga_shop.orders.app:app", "--host", "0.0.0.0", "--port", "8001"]
```

- Один образ для всех четырёх сервисов: базовый `python:3.11-slim-bookworm`, `uv` копируется из официального образа `ghcr.io/astral-sh/uv:0.14.0` (тот же тег, что закреплён в CI и проверен в предыдущей работе).
- Сначала копируются только `pyproject.toml` и `uv.lock`, затем `uv sync --locked --no-dev` — слой зависимостей кэшируется. Затем копируется пакет `saga_shop` и создаётся `/data` для SQLite-файлов.
- Команда по умолчанию запускает `orders`, а в `compose.yaml` для каждого сервиса переопределена своя команда `uvicorn` с нужным модулем и портом.
- `.dockerignore` исключает `.git/`, `.github/`, `.venv/`, `.pytest_cache/`, `.data/`, `__pycache__/`, `*.db*`, `docs/`, `presentation/`, `tests/`, `scripts/` и `README.md` — в образ попадают только пакет `saga_shop` и зависимости.

### `compose.yaml`

- Четыре сервиса: `inventory`, `payments`, `shipping`, `orders`; общий якорь `x-app` задаёт сборку из `Dockerfile` и `restart: unless-stopped`.
- У каждого сервиса свой named volume (`inventory-data`, `payments-data`, `shipping-data`, `orders-data`), смонтированный в `/data`; базы переживают перезапуск и пересоздание контейнеров (но не `docker compose down -v`).
- У всех сервисов `healthcheck` (HTTP-запрос к `/health` встроенным Python, `interval: 3s`, `timeout: 3s`, `retries: 10`).
- Наружу опубликован только `orders`: `8080:8001`. Остальные сервисы доступны только по внутренней сети Compose.
- `orders` зависит от трёх участников с `condition: service_healthy` — оркестратор стартует, только когда склад, платежи и доставка готовы принимать запросы.

Локально проверена синтаксическая корректность: `docker compose config --quiet` завершился с кодом `0`. Полный запуск контейнеров (`docker compose up --build -d --wait`), smoke-тест сценариев и проверка перезапуска оркестратора выполняются в GitHub Actions (см. ниже): Docker Engine в локальной среде отсутствует, а живая демонстрация саги выполнена локальным запуском четырёх `uvicorn`-процессов.

## CI: GitHub Actions

Workflow [`.github/workflows/ci.yml`](.github/workflows/ci.yml) запускается на `push` в `main`, на `pull_request` и вручную (`workflow_dispatch`) и содержит два job:

1. **`pytest: Python 3.11 + saga e2e`** — `actions/checkout`, `astral-sh/setup-uv` (версия `0.14.0`, кэш), `uv python install 3.11`, `uv sync --locked`, проверка версии Python, `uv run --locked pytest -q` (25 тестов, включая e2e на четырёх живых `uvicorn`-процессах).
2. **`Docker Compose smoke test (Saga scenarios)`** — `docker compose up --build -d --wait`, затем проверки по HTTP на `http://127.0.0.1:8080`:
   - доступность `/health`, `/api/products` (товар `keyboard`), веб-панели (`SagaShop`) и `/docs` (`Swagger UI`);
   - сценарий 1: `COMPLETED`, 12 900 ₽, 4 шага, остатки уменьшились;
   - сценарий 2: `REJECTED`, `payment_declined`, `inventory.release` в журнале, остаток ноутбуков не изменился;
   - сценарий 3: `CANCELLED`, `unsupported_destination`, `payment.refund` и `inventory.release`, остаток мониторов не изменился;
   - сценарий 4: `REJECTED`, `insufficient_stock` на шаге 1, компенсаций нет;
   - `422` на невалидный заказ, `404` на неизвестный заказ, `REJECTED`/`product_not_found` на неизвестный товар;
   - `docker compose restart orders` — после перезапуска только оркестратора успешный заказ по-прежнему читается из `orders-data` (`COMPLETED`, 12 900 ₽);
   - при ошибке выводятся `docker compose logs`, в конце всегда выполняется `docker compose down -v`.

### Результаты запуска CI

Первый запуск после публикации — [`50534318062`](https://github.com/sacha45454-png/saga-shop/actions/runs/50534318062) от коммита `b16fcbb` (`main`): `status: completed`, `conclusion: success`, оба job зелёные. Полные логи job сохранены в [`docs/logs/pytest-ci.log`](docs/logs/pytest-ci.log) и [`docs/logs/compose-ci.log`](docs/logs/compose-ci.log).

| Job | Результат | Runner | Время (UTC) | Ключевые строки лога |
|---|---|---|---|---|
| `pytest: Python 3.11 + saga e2e` | success | `ubuntu-26.04` | 20:12:40 → 20:12:55 | `Installed Python 3.11.18 in 440ms`, `Installed 22 packages in 6ms`, `25 passed in 1.77s` |
| `Docker Compose smoke test (Saga scenarios)` | success | `ubuntu-26.04`, Docker 29.4.2, Compose v5.1.3 | 20:12:27 → 20:13:03 | образ `prog5-saga:local` собран, 4 контейнера `Healthy`, все проверки и `restart orders` пройдены |

Фрагмент лога job `pytest` ([`docs/logs/pytest-ci.log`](docs/logs/pytest-ci.log)):

```text
Using CPython 3.11.18
Installed 22 packages in 6ms
Python 3.11.18
.........................                                                [100%]
25 passed in 1.77s
```

Фрагмент лога job `compose` ([`docs/logs/compose-ci.log`](docs/logs/compose-ci.log)):

```text
Docker version 29.4.2, build 055a478
Docker Compose version v5.1.3
 Image prog5-saga:local Built
 Container prog5-saga-orchestration-inventory-1 Healthy
 Container prog5-saga-orchestration-payments-1 Healthy
 Container prog5-saga-orchestration-shipping-1 Healthy
 Container prog5-saga-orchestration-orders-1 Healthy

{"status":"ok","service":"orders"}
UI, Swagger and products proxy are available
1. success saga -> COMPLETED, total 12900, stock decremented
2. payment declined -> REJECTED, inventory released, stock restored
3. shipping rejected -> CANCELLED, payment refunded, inventory released
4. insufficient stock -> REJECTED at step 1, no side effects
5. validation 422, unknown order 404, unknown product rejected
Restarting only the orders service...
 Container prog5-saga-orchestration-orders-1 Restarting
 Container prog5-saga-orchestration-orders-1 Started
curl: (56) Recv failure: Connection reset by peer
Order ord_6a4c3592a37e survived docker compose restart orders
```

Строка `curl: (56) Recv failure: Connection reset by peer` в логе ожидаема: цикл ожидания `/health` после `docker compose restart orders` делает первый запрос в момент, когда контейнер ещё закрывает старое соединение; следующая итерация получает `200 OK`, и заказ `ord_6a4c3592a37e` читается из сохранившегося тома `orders-data` (`COMPLETED`, 12 900 ₽). После проверки стенд останавливается командой `docker compose down -v` (все четыре тома и сеть удаляются — в логе видно `Removed`).

## Ограничения прототипа и направления развития

Проект — учебный прототип, и его границы честно обозначены на слайде 12 и в тексте выступления:

- **Нет автоматического восстановления саг.** Если процесс оркестратора упадёт между шагами (или после шага вперёд, но до записи компенсации), заказ останется в статусе `PENDING`. Для продакшена нужен воркер восстановления: он читает `PENDING`-заказы и журнал `saga_steps`, определяет, на каком шаге остановилась сага, и доводит её (с учётом идемпотентности шагов) либо запускает компенсации.
- **Нет retry с backoff и outbox.** Сетевой сбой или таймаут участника сразу считается отказом шага: оркестратор пишет `failed` и запускает компенсации. Для реальной сети нужны повторные попытки с экспоненциальной задержкой и исходящий outbox (transactional outbox) для надёжной доставки команд.
- **Сбой компенсации только фиксируется.** Если `inventory.release` или `payment.refund` сам вернул ошибку, в журнале появляется `compensation / failed`, но фоновых повторов, алертов и ручного разбора нет. В продакшене сбой компенсации — критическое событие, требующее повторов и участия оператора.
- **«Самая слабая» согласованность, а не ACID.** Промежуточные состояния (`PENDING`, зарезервированный товар до оплаты, списанные деньги до доставки) видны другим читателям. Это свойство самой Saga, а не дефект реализации; для бизнеса важно уметь объяснить клиенту, что деньги могут быть возвращены отдельной операцией.
- **SQLite вместо промышленной СУБД.** `BEGIN IMMEDIATE` и WAL достаточны для одного узла и учебной нагрузки; для нескольких экземпляров сервиса нужны PostgreSQL (или другая клиент-серверная СУБД) и миграции.
- **Нет наблюдаемости и безопасности.** Нет correlation ID и сквозной трассировки (OpenTelemetry), метрик, структурированных логов, аутентификации и авторизации, ограничения частоты запросов; журнал шагов хранится только в `orders.db`.
- **Компенсация доставки не задействована в оркестраторе.** Эндпоинт `POST /shipments/{order_id}/cancel` и идемпотентная отмена реализованы и покрыты тестами, но в текущем сценарии при отказе доставки отправление не создаётся, поэтому отменять нечего. Если в сагу добавить шаги после доставки (например, уведомление или сборку заказа), `shipping.cancel` станет полноценной компенсацией C₃.

Направления развития: воркер восстановления саг и outbox, повторы с backoff и dead-letter для компенсаций, PostgreSQL, correlation ID + OpenTelemetry, аутентификация, расширение саги шагами после доставки и подключение второго варианта координации (хореографии на событиях) для сравнения.

## Источники

- Конспект лекции курса по паттернам микросервисной архитектуры (Saga, оркестрация и хореография, компенсирующие транзакции, 2PC, идемпотентность).
- Chris Richardson. *Microservices Patterns* (Manning, 2018) — глава 4 «Managing transactions with sagas».
- Hector Garcia-Molina, Kenneth Salem. *Sagas* (ACM SIGMOD Record, 1987) — исходная статья о сагах.
- Документация FastAPI, Pydantic, httpx, uvicorn, SQLite, Docker Compose, GitHub Actions.
- Предыдущие работы курса: [`redis-url-shortener`](https://github.com/sacha45454-png/redis-url-shortener) (образец структуры README и CI) и др.
