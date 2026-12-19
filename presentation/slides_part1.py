"""Слайды 1–7 презентации «Паттерн Saga»: титул, теория, архитектура, API."""

from __future__ import annotations

from pathlib import Path

from pptx.enum.shapes import MSO_SHAPE

import deck_lib as L
from deck_lib import R

text, box, card, oval, line, bullets, chip = L.text, L.box, L.card, L.oval, L.line, L.bullets, L.chip
badge, header, footer, code_block = L.badge, L.header, L.footer, L.code_block

NAVY, NAVY_DARK, NAVY_LIGHT, NAVY_SOFT, NAVY_LINE = L.NAVY, L.NAVY_DARK, L.NAVY_LIGHT, L.NAVY_SOFT, L.NAVY_LINE
CREAM, CARD, WHITE, INK, MUTED, MUTED_LIGHT, LINE = L.CREAM, L.CARD, L.WHITE, L.INK, L.MUTED, L.MUTED_LIGHT, L.LINE
ORANGE, ORANGE_DARK, ORANGE_LIGHT, ORANGE_PALE = L.ORANGE, L.ORANGE_DARK, L.ORANGE_LIGHT, L.ORANGE_PALE
GREEN, GREEN_LIGHT, GREEN_LINE = L.GREEN, L.GREEN_LIGHT, L.GREEN_LINE
AMBER, AMBER_LIGHT, AMBER_LINE = L.AMBER, L.AMBER_LIGHT, L.AMBER_LINE
RED, RED_LIGHT, RED_LINE = L.RED, L.RED_LIGHT, L.RED_LINE
BLUE, BLUE_LIGHT, BLUE_LINE = L.BLUE, L.BLUE_LIGHT, L.BLUE_LINE
CODE_BG, CODE_BG_2, CODE_TEXT, CODE_MUTED = L.CODE_BG, L.CODE_BG_2, L.CODE_TEXT, L.CODE_MUTED
CODE_COMMENT, CODE_KEYWORD, CODE_STRING, CODE_FUNC = L.CODE_COMMENT, L.CODE_KEYWORD, L.CODE_STRING, L.CODE_FUNC
FONT, MONO = L.FONT, L.MONO


# ===========================================================================
# 1. Титульный слайд
# ===========================================================================
def slide_title(prs) -> None:
    s = L.add_slide(prs, bg=NAVY_DARK)

    # Декор: тонкая линия сверху и концентрические окружности в правом верхнем углу
    box(s, 0, 0, L.SLIDE_W, 0.07, fill=ORANGE, radius=0)
    for x, y, d in ((10.2, -1.9, 5.2), (11.2, -0.9, 3.2)):
        box(s, x, y, d, d, fill=None, line=NAVY_LINE, line_w=1.0, shape_type=MSO_SHAPE.OVAL)

    # Левая колонка
    chip(s, 0.75, 0.9, "PROG-5 · ПАТТЕРНЫ МИКРОСЕРВИСНОЙ АРХИТЕКТУРЫ", fill=ORANGE, color=NAVY_DARK, size=10, h=0.34, pad=0.16)

    text(s, 0.68, 1.36, 7.0, 1.2, "Saga", size=78, color=WHITE, bold=True, spacing=0.9)
    text(s, 0.75, 2.62, 7.0, 0.52, "Распределённые транзакции без 2PC", size=24.5, color=CODE_COMMENT, bold=True, spacing=1.0)
    text(
        s,
        0.75,
        3.32,
        6.75,
        1.0,
        "Оркестрация, компенсации и идемпотентность на примере интернет-магазина SagaShop: склад → платежи → доставка.",
        size=15.5,
        color=L.RGBColor.from_string("C9D6E3"),
        spacing=1.28,
    )

    # Технологические плашки
    cx = 0.75
    for label in ("FastAPI", "SQLite", "Docker Compose", "pytest + GitHub Actions"):
        w = chip(s, cx, 4.52, label, fill=NAVY_SOFT, color=CODE_TEXT, line_color=NAVY_LINE, size=10.2, h=0.33, pad=0.15)
        cx += w + 0.12

    line(s, 0.75, 5.24, 7.35, 5.24, color=NAVY_LINE, width=1.0)

    text(s, 0.75, 5.42, 6.8, 0.34, "Кожевников Александр Николаевич", size=17, color=WHITE, bold=True, spacing=None)
    text(s, 0.75, 5.8, 6.8, 0.26, "Программирование · 5 семестр · 2026", size=11.5, color=MUTED_LIGHT, spacing=None)
    text(
        s,
        0.75,
        6.28,
        6.9,
        0.3,
        [{"runs": [R("Репозиторий:  ", color=MUTED_LIGHT, bold=False), R("github.com/sacha45454-png/prog5-saga-orchestration", color=CODE_COMMENT, bold=True, font=MONO, size=10.5)]}],
        size=11,
        color=CODE_COMMENT,
        spacing=None,
    )

    # Правая панель: схема саги заказа
    px, py, pw, ph = 8.05, 1.0, 4.68, 5.72
    box(s, px, py, pw, ph, fill=NAVY_SOFT, line=NAVY_LINE, line_w=1.0, radius=0.22, shadow=True)
    text(s, px + 0.26, py + 0.22, pw - 0.5, 0.25, "САГА ЗАКАЗА · ORCHESTRATION", size=9.3, color=CODE_MUTED, font=MONO, bold=True, tracking=90, spacing=None)

    steps = [
        ("1", "inventory.reserve", "склад · резерв товара", "T₁"),
        ("2", "payment.authorize", "платежи · сумма резерва", "T₂"),
        ("3", "shipping.create", "доставка · адрес клиента", "T₃"),
    ]
    cy = py + 0.66
    for i, (num, cmd, sub, tag) in enumerate(steps):
        box(s, px + 0.25, cy, pw - 0.5, 0.9, fill=NAVY, line=NAVY_LINE, line_w=0.9, radius=0.12)
        badge(s, px + 0.4, cy + 0.235, 0.43, num, fill=ORANGE, color=NAVY_DARK, size=13)
        text(s, px + 0.97, cy + 0.13, 2.9, 0.28, cmd, size=12.8, color=WHITE, font=MONO, bold=True, spacing=None)
        text(s, px + 0.97, cy + 0.47, 2.9, 0.24, sub, size=10.5, color=MUTED_LIGHT, spacing=None)
        text(s, px + pw - 0.75, cy + 0.14, 0.42, 0.24, tag, size=10, color=CODE_COMMENT, font=MONO, bold=True, align="right", spacing=None)
        if i < len(steps) - 1:
            line(s, px + pw / 2, cy + 0.9, px + pw / 2, cy + 1.18, color=CODE_COMMENT, width=1.6, arrow=True)
        cy += 1.2

    # Итог и компенсации
    chip(s, px + 0.25, cy + 0.04, "✓  Все шаги → COMPLETED", fill=L.RGBColor.from_string("1B4D3E"), color=L.RGBColor.from_string("BFE8D5"), line_color=GREEN, size=10.2, h=0.33, pad=0.15)
    text(
        s,
        px + 0.25,
        cy + 0.5,
        pw - 0.5,
        0.6,
        [{"runs": [R("↶  ", color=CODE_COMMENT, bold=True, size=12), R("Отказ на шаге → компенсации для уже выполненных шагов в обратном порядке", color=L.RGBColor.from_string("C9D6E3"))]}],
        size=10.4,
        spacing=1.18,
    )


# ===========================================================================
# 2. Проблема
# ===========================================================================
def slide_problem(prs) -> None:
    s = L.add_slide(prs)
    header(s, 2, "01 · ПРОБЛЕМА", "Одна транзакция не охватывает микросервисы", "В монолите согласованность обеспечивает БД, в микросервисах у каждого участника — своя база")

    # Монолит
    card(s, 0.62, 1.82, 4.3, 2.42, line=GREEN_LINE)
    chip(s, 0.86, 1.99, "МОНОЛИТ", fill=GREEN_LIGHT, color=GREEN, size=9.3, h=0.27, pad=0.12)
    text(s, 2.28, 2.0, 2.4, 0.24, "одна база данных", size=10.5, color=MUTED, spacing=None)
    text(s, 0.86, 2.36, 3.85, 0.32, "Одна ACID-транзакция", size=16.5, color=NAVY, bold=True, spacing=None)
    bullets(
        s, 0.86, 2.78, 3.88, 1.3,
        [
            "BEGIN → резерв → списание → доставка → COMMIT",
            "Rollback возвращает БД к состоянию до начала",
            "Либо всё, либо ничего — согласованность даёт СУБД",
        ],
        size=11.4, marker_color=GREEN, after=4, spacing=1.1,
    )

    # Микросервисы
    card(s, 5.18, 1.82, 7.53, 2.42, line=RED_LINE)
    chip(s, 5.42, 1.99, "МИКРОСЕРВИСЫ", fill=RED_LIGHT, color=RED, size=9.3, h=0.27, pad=0.12)
    text(s, 7.12, 2.0, 3.6, 0.24, "у каждого сервиса своя БД", size=10.5, color=MUTED, spacing=None)
    dbs = [("Склад", "inventory.db · :8002"), ("Платежи", "payments.db · :8003"), ("Доставка", "shipping.db · :8004")]
    for i, (name, db) in enumerate(dbs):
        dx = 5.42 + i * 2.42
        box(s, dx, 2.38, 2.28, 0.86, fill=L.RGBColor.from_string("F8F5EF"), line=LINE, line_w=0.75, radius=0.1)
        text(s, dx + 0.18, 2.49, 1.95, 0.26, name, size=12.2, color=NAVY, bold=True, spacing=None)
        text(s, dx + 0.18, 2.79, 2.0, 0.24, db, size=9.6, color=MUTED, font=MONO, spacing=None)
    text(
        s, 5.42, 3.42, 7.08, 0.7,
        [
            {"runs": [R("Товар зарезервирован, деньги списаны — а доставка отказала. "), R("Кто вернёт деньги и резерв?", bold=True, color=RED)]},
            {"runs": [R("Единой транзакции на три базы не бывает: нужен способ согласовать локальные шаги.")], "color": MUTED},
        ],
        size=11.4, spacing=1.16,
    )

    badge(s, 4.83, 2.86, 0.46, "≠", fill=NAVY, color=WHITE, size=15)

    # Почему не 2PC
    text(s, 0.62, 4.43, 8.0, 0.3, "Почему не двухфазная фиксация (2PC)?", size=13.5, color=NAVY, bold=True, spacing=None)
    text(s, 8.7, 4.46, 4.01, 0.24, "распределённая транзакция в микросервисах", size=10.5, color=MUTED, align="right", spacing=None)

    why = [
        ("01", "Блокировки.", "Пока идёт протокол, данные заморожены у всех участников — страдает пропускная способность и доступность."),
        ("02", "Доступность.", "Все участники должны быть живы одновременно; координатор — единая точка отказа и узкое место."),
        ("03", "Связность.", "Жёсткое связывание сервисов и медленный commit — на практике в микросервисах почти не применяется."),
    ]
    for i, (num, head, body) in enumerate(why):
        wx = 0.62 + i * 4.1
        card(s, wx, 4.8, 3.89, 1.32, shadow=True)
        text(s, wx + 0.22, 4.95, 3.5, 0.28, [{"runs": [R(f"{num}  ", color=ORANGE, bold=True, font=MONO), R(head, color=NAVY, bold=True)]}], size=12.4, spacing=None)
        text(s, wx + 0.22, 5.29, 3.48, 0.72, body, size=10.8, color=INK, spacing=1.14)

    # Вывод
    box(s, 0.62, 6.3, 12.09, 0.54, fill=NAVY, radius=0.12)
    text(
        s, 0.88, 6.3, 11.6, 0.54,
        [{"runs": [R("Вывод:  ", color=CODE_COMMENT, bold=True), R("вместо одной большой транзакции — цепочка локальных транзакций и компенсаций. Это и есть "), R("Saga", color=CODE_COMMENT, bold=True), R(".")]}],
        size=12.2, color=WHITE, anchor="middle", spacing=None,
    )
    footer(s)


# ===========================================================================
# 3. Суть Saga
# ===========================================================================
def slide_essence(prs) -> None:
    s = L.add_slide(prs)
    header(s, 3, "02 · ТЕОРИЯ", "Суть Saga: локальные транзакции и компенсации")

    # Определение
    box(s, 0.62, 1.8, 12.09, 0.92, fill=CARD, line=LINE, line_w=0.9, radius=0.14, shadow=True)
    box(s, 0.62, 1.8, 0.09, 0.92, fill=ORANGE, radius=0.04)
    text(
        s, 0.93, 1.9, 11.55, 0.74,
        [
            {"runs": [R("Saga", bold=True, color=NAVY), R(" — последовательность локальных транзакций "), R("T₁ … Tₙ", bold=True, color=NAVY, font=MONO, size=12), R(" в разных сервисах. Каждый сервис фиксирует свой шаг сразу, в своей БД.")]},
            {"runs": [R("Если шаг "), R("Tₖ", bold=True, color=RED, font=MONO, size=12), R(" не удался, для уже выполненных шагов "), R("T₁ … Tₖ₋₁", bold=True, color=AMBER, font=MONO, size=12), R(" запускаются компенсирующие транзакции "), R("Cₖ₋₁ … C₁", bold=True, color=AMBER, font=MONO, size=12), R(" — в обратном порядке.")]},
        ],
        size=12.2, color=INK, spacing=1.22,
    )

    # Три шага вперёд
    cards = [
        ("1", "ШАГ 1 · СКЛАД", "inventory · :8002", "reserve(order_id, items)",
         "Проверить остатки и зарезервировать товар → reservation_id, total_rub.",
         "C₁ · release", "снять резерв"),
        ("2", "ШАГ 2 · ПЛАТЕЖИ", "payments · :8003", "authorize(order_id, total)",
         "Списать сумму резерва: ответ AUTHORIZED или DECLINED (например, лимит).",
         "C₂ · refund", "вернуть платёж"),
        ("3", "ШАГ 3 · ДОСТАВКА", "shipping · :8004", "create(order_id, address)",
         "Создать отправление на адрес: ответ CREATED или REJECTED (город).",
         "C₃ · cancel", "отменить доставку"),
    ]
    xs = [0.62, 4.89, 9.16]
    y = 2.9
    for (num, kicker, svc, cmd, desc, comp, comp_note), x in zip(cards, xs):
        card(s, x, y, 3.55, 2.25)
        badge(s, x + 0.2, y + 0.2, 0.44, num, fill=ORANGE, color=NAVY_DARK, size=14)
        text(s, x + 0.78, y + 0.18, 2.65, 0.22, kicker, size=9.2, color=ORANGE_DARK, bold=True, tracking=90, spacing=None)
        text(s, x + 0.78, y + 0.42, 2.65, 0.22, svc, size=10, color=MUTED, font=MONO, spacing=None)
        text(s, x + 0.22, y + 0.78, 3.15, 0.28, cmd, size=12.6, color=NAVY, font=MONO, bold=True, spacing=None)
        text(s, x + 0.22, y + 1.1, 3.12, 0.52, desc, size=10.5, color=MUTED, spacing=1.13)
        line(s, x + 0.22, y + 1.68, x + 3.33, y + 1.68, color=LINE, width=0.9)
        cw = chip(s, x + 0.22, y + 1.8, "↶ " + comp, fill=AMBER_LIGHT, color=AMBER, line_color=AMBER_LINE, size=9.4, h=0.29, pad=0.11, mono=True)
        text(s, x + 0.22 + cw + 0.12, y + 1.82, 3.3 - cw - 0.3, 0.24, comp_note, size=10.2, color=AMBER, spacing=None)

    # Стрелки вперёд между карточками
    for x in xs[:2]:
        line(s, x + 3.6, y + 1.12, x + 4.21, y + 1.12, color=NAVY_LIGHT, width=2.0, arrow=True)

    text(
        s, 0.62, 5.27, 12.09, 0.3,
        [{"runs": [R("↶  ", color=AMBER, bold=True, size=12.5), R("При отказе на шаге k компенсируются только уже выполненные шаги k−1 … 1 — в обратном порядке: ", color=INK), R("Cₖ₋₁ → … → C₁", color=AMBER, bold=True, font=MONO, size=11.2)]}],
        size=11.5, spacing=None,
    )

    # Итоги трёх сценариев отказа
    outcomes = [
        (GREEN_LINE, "Отказ на шаге 1 · склад", "Компенсировать нечего", "REJECTED · insufficient_stock", GREEN),
        (RED_LINE, "Отказ на шаге 2 · платежи", "C₁: inventory.release", "REJECTED · payment_declined", RED),
        (AMBER_LINE, "Отказ на шаге 3 · доставка", "C₂: payment.refund → C₁: inventory.release", "CANCELLED · unsupported_destination", AMBER),
    ]
    for i, (border, head, body, status, col) in enumerate(outcomes):
        ox = 0.62 + i * 4.1
        card(s, ox, 5.7, 3.89, 1.08, line=border, shadow=False)
        box(s, ox, 5.7, 0.07, 1.08, fill=col, radius=0.03)
        text(s, ox + 0.22, 5.82, 3.5, 0.24, head, size=11.3, color=NAVY, bold=True, spacing=None)
        text(s, ox + 0.22, 6.1, 3.5, 0.24, body, size=10.2, color=INK, font=MONO, spacing=None)
        text(s, ox + 0.22, 6.38, 3.5, 0.24, status, size=9.6, color=col, font=MONO, bold=True, spacing=None)
    footer(s)


# ===========================================================================
# 4. Компенсация — не rollback
# ===========================================================================
def slide_compensation(prs) -> None:
    s = L.add_slide(prs)
    header(
        s, 4, "03 · ТЕОРИЯ", "Компенсация — это не rollback",
        "Rollback отменяет незафиксированное. Компенсация — новое бизнес-действие после уже зафиксированного шага",
    )

    # Левая карточка: rollback
    card(s, 0.62, 1.82, 5.9, 2.95, line=BLUE_LINE)
    chip(s, 0.86, 2.0, "ROLLBACK · БД", fill=BLUE_LIGHT, color=BLUE, size=9.4, h=0.28, pad=0.13)
    text(s, 0.86, 2.4, 5.3, 0.34, "Отмена внутри транзакции", size=17, color=NAVY, bold=True, spacing=None)
    bullets(
        s, 0.86, 2.88, 5.35, 1.75,
        [
            "Отменяет ещё не зафиксированные изменения — их никто не видел.",
            "Работает только внутри одной БД и одной ACID-транзакции.",
            "Состояние возвращается к точке до BEGIN, следов операции нет.",
            "Не выходит за границы сервиса: чужие базы не откатить.",
        ],
        size=11.6, marker_color=BLUE, after=4, spacing=1.1,
    )

    # Правая карточка: компенсация
    card(s, 6.81, 1.82, 5.9, 2.95, line=ORANGE, line_w=1.5)
    chip(s, 7.05, 2.0, "КОМПЕНСАЦИЯ · SAGA", fill=ORANGE_LIGHT, color=ORANGE_DARK, size=9.4, h=0.28, pad=0.13)
    text(s, 7.05, 2.4, 5.3, 0.34, "Новое бизнес-действие", size=17, color=NAVY, bold=True, spacing=None)
    bullets(
        s, 7.05, 2.88, 5.35, 1.75,
        [
            "Выполняется после того, как шаг уже зафиксирован в БД сервиса.",
            "У каждого шага своя обратная операция: release, refund, cancel.",
            "Результат виден снаружи: возврат в выписке, снятие резерва.",
            "Не обязана быть зеркальной копией шага — важна бизнес-цель.",
        ],
        size=11.6, marker_color=ORANGE, after=4, spacing=1.1,
    )

    badge(s, 6.435, 3.02, 0.46, "≠", fill=NAVY, color=WHITE, size=15)

    # Пример: деньги
    card(s, 0.62, 4.98, 5.9, 1.84)
    text(s, 0.86, 5.12, 5.3, 0.26, "Пример: деньги клиента", size=12.4, color=NAVY, bold=True, spacing=None)
    # AUTHORIZED -> REFUNDED
    chip(s, 0.86, 5.48, "AUTHORIZED", fill=BLUE_LIGHT, color=BLUE, line_color=BLUE_LINE, size=9.4, h=0.3, pad=0.12, mono=True)
    text(s, 2.42, 5.48, 2.5, 0.3, "списано 32 000 ₽", size=10.3, color=INK, anchor="middle", spacing=None)
    line(s, 3.95, 5.63, 4.38, 5.63, color=ORANGE, width=1.8, arrow=True)
    chip(s, 4.5, 5.48, "REFUNDED", fill=AMBER_LIGHT, color=AMBER, line_color=AMBER_LINE, size=9.4, h=0.3, pad=0.12, mono=True)
    text(s, 5.63, 5.48, 0.9, 0.3, "возврат", size=10.3, color=INK, anchor="middle", spacing=None)
    text(
        s, 0.86, 5.94, 5.4, 0.76,
        "В выписке — две операции, статус платежа меняется с AUTHORIZED на REFUNDED. А письмо или уехавшего курьера «отменить» нельзя: необратимые шаги стараются ставить в конец саги.",
        size=10.6, color=MUTED, spacing=1.18,
    )

    # Идемпотентность
    card(s, 6.81, 4.98, 5.9, 1.84, fill=ORANGE_PALE, line=ORANGE_LIGHT)
    text(s, 7.05, 5.12, 5.4, 0.26, "Идемпотентность — обязательное условие", size=12.4, color=NAVY, bold=True, spacing=None)
    bullets(
        s, 7.05, 5.46, 5.42, 1.3,
        [
            "Сеть может повторить запрос: шаг и компенсация должны переживать повтор.",
            [{"runs": [R("SagaShop: "), R("order_id", font=MONO, bold=True, color=NAVY), R(" — ключ идемпотентности; повторный reserve, authorize, create, refund или release не создаёт дубль.")]}],
            [{"runs": [R("Остатки на складе меняются в транзакции "), R("BEGIN IMMEDIATE", font=MONO, bold=True, color=NAVY), R(" — гонка не уводит stock в минус.")]}],
        ],
        size=10.7, marker_color=ORANGE, after=3, spacing=1.08,
    )
    footer(s)


# ===========================================================================
# 5. Оркестрация и хореография
# ===========================================================================
def slide_orchestration(prs) -> None:
    s = L.add_slide(prs)
    header(s, 5, "04 · ТЕОРИЯ", "Два способа координировать сагу", "Кто знает сценарий и принимает решение о следующем шаге и о запуске компенсаций?")

    # ----- Хореография -----
    card(s, 0.62, 1.82, 5.9, 4.05)
    chip(s, 0.86, 2.0, "ХОРЕОГРАФИЯ", fill=BLUE_LIGHT, color=BLUE, size=9.6, h=0.29, pad=0.13)
    text(s, 2.88, 2.02, 3.4, 0.24, "события вместо команд", size=10.5, color=MUTED, spacing=None)

    services = [("inventory", 0.98), ("payments", 2.85), ("shipping", 4.72)]
    for name, bx in services:
        box(s, bx, 2.78, 1.45, 0.62, fill=BLUE_LIGHT, line=BLUE_LINE, line_w=0.9, radius=0.1)
        text(s, bx, 2.86, 1.45, 0.24, name, size=10.8, color=NAVY, bold=True, font=MONO, align="center", spacing=None)
        text(s, bx, 3.1, 1.45, 0.2, "слушает события", size=8.0, color=MUTED, align="center", spacing=None)
    for gap_cx, ev in ((2.64, "StockReserved"), (4.51, "PaymentAuthorized")):
        line(s, gap_cx - 0.19, 3.09, gap_cx + 0.19, 3.09, color=BLUE, width=1.6, arrow=True)
        text(s, gap_cx - 0.7, 2.5, 1.4, 0.22, ev, size=7.8, color=BLUE, font=MONO, align="center", spacing=None)
    bullets(
        s, 0.86, 3.68, 5.42, 2.05,
        [
            [{"runs": [R("+ ", color=GREEN, bold=True), R("Слабая связность: сервисы обмениваются событиями, центрального координатора нет.")]}],
            "− Сценарий «размазан» по системе: чтобы понять заказ, нужно собрать все подписки.",
            "− Сложнее отлаживать, тестировать и менять порядок шагов.",
            "− Риск циклов событий и неявных зависимостей между сервисами.",
        ],
        size=11.3, marker_color=BLUE, after=4, spacing=1.1,
    )

    # ----- Оркестрация -----
    card(s, 6.81, 1.82, 5.9, 4.05, line=ORANGE, line_w=1.6)
    chip(s, 7.05, 2.0, "ОРКЕСТРАЦИЯ", fill=ORANGE_LIGHT, color=ORANGE_DARK, size=9.6, h=0.29, pad=0.13)
    text(s, 8.95, 2.02, 3.5, 0.24, "команды и журнал шагов", size=10.5, color=MUTED, spacing=None)

    box(s, 8.61, 2.46, 2.3, 0.48, fill=NAVY, line=NAVY, radius=0.1)
    text(s, 8.61, 2.46, 2.3, 0.48, "Order Orchestrator", size=10.4, color=WHITE, bold=True, font=MONO, align="center", anchor="middle", spacing=None)
    part_x = [7.15, 9.01, 10.87]
    for name, bx in zip(("inventory", "payments", "shipping"), part_x):
        box(s, bx, 3.38, 1.5, 0.46, fill=ORANGE_PALE, line=ORANGE_LIGHT, line_w=0.9, radius=0.1)
        text(s, bx, 3.38, 1.5, 0.46, name, size=10.8, color=NAVY, bold=True, font=MONO, align="center", anchor="middle", spacing=None)
    line(s, 9.45, 2.94, 7.9, 3.36, color=ORANGE, width=1.7, arrow=True)
    line(s, 9.76, 2.94, 9.76, 3.36, color=ORANGE, width=1.7, arrow=True)
    line(s, 10.07, 2.94, 11.62, 3.36, color=ORANGE, width=1.7, arrow=True)
    bullets(
        s, 7.05, 3.98, 5.42, 1.8,
        [
            [{"runs": [R("+ ", color=GREEN, bold=True), R("Весь сценарий в одном месте: шаги, условия и компенсации описаны явно.")]}],
            [{"runs": [R("+ ", color=GREEN, bold=True), R("Проще тестировать и наблюдать: оркестратор ведёт журнал шагов.")]}],
            [{"runs": [R("+ ", color=GREEN, bold=True), R("Новый шаг или компенсацию добавляем в оркестраторе, не меняя участников.")]}],
            "− Дополнительная связность и риск «божественного сервиса»; оркестратор — точка отказа.",
        ],
        size=11.0, marker_color=ORANGE, after=3, spacing=1.08,
    )

    # Вывод
    box(s, 0.62, 6.05, 12.09, 0.62, fill=NAVY, radius=0.12)
    text(
        s, 0.88, 6.05, 11.6, 0.62,
        [{"runs": [R("В SagaShop выбрана оркестрация:  ", color=CODE_COMMENT, bold=True), R("участников трое, а главная ценность учебного проекта — наглядный сценарий, журнал шагов и управляемые компенсации.")]}],
        size=11.8, color=WHITE, anchor="middle", spacing=None,
    )
    footer(s)


# ===========================================================================
# 6. Архитектура
# ===========================================================================
def slide_architecture(prs) -> None:
    s = L.add_slide(prs)
    header(s, 6, "05 · РЕАЛИЗАЦИЯ", "Архитектура SagaShop: 4 сервиса, 4 базы данных", "Один Docker-образ и один оркестратор; у каждого сервиса собственный SQLite-файл и свой HTTP API")

    # Оркестратор
    card(s, 0.62, 1.82, 4.05, 3.6, line=ORANGE, line_w=1.6)
    chip(s, 0.86, 2.0, "ОРКЕСТРАТОР", fill=ORANGE, color=NAVY_DARK, size=9.3, h=0.28, pad=0.12)
    text(s, 2.36, 2.02, 2.2, 0.24, "orders :8001", size=10.8, color=NAVY, bold=True, font=MONO, spacing=None)
    text(s, 0.86, 2.42, 3.6, 0.34, "Сервис заказов", size=18, color=NAVY, bold=True, spacing=None)
    bullets(
        s, 0.86, 2.88, 3.62, 1.95,
        [
            [{"runs": [R("REST API: "), R("POST /api/orders", font=MONO, bold=True, color=NAVY, size=10.5), R(", "), R("GET /api/orders/{id}", font=MONO, bold=True, color=NAVY, size=10.5)]}],
            [{"runs": [R("Веб-панель наблюдения, Swagger UI ("), R("/docs", font=MONO, color=NAVY, bold=True), R("), healthcheck")]}],
            [{"runs": [R("OrderOrchestrator: шаги вперёд и компенсации")]}],
            [{"runs": [R("БД "), R("orders.db", font=MONO, bold=True, color=NAVY, size=10.8), R(": таблицы orders и saga_steps")]}],
        ],
        size=11.1, marker_color=ORANGE, after=4, spacing=1.09,
    )
    line(s, 0.86, 5.0, 4.43, 5.0, color=LINE, width=0.9)
    text(s, 0.86, 5.1, 3.62, 0.24, "httpx.AsyncClient → три участника", size=9.4, color=MUTED, font=MONO, spacing=None)

    # Участники
    participants = [
        (1.82, BLUE, "inventory", ":8002", "inventory.db", "Склад · остатки и резервы",
         "POST /inventory/reservations · …/{order_id}/release"),
        (3.07, ORANGE, "payments", ":8003", "payments.db", "Платежи · авторизация и возврат",
         "POST /payments · POST /payments/{order_id}/refund"),
        (4.32, GREEN, "shipping", ":8004", "shipping.db", "Доставка · отправления и отмена",
         "POST /shipments · POST /shipments/{order_id}/cancel"),
    ]
    for top, col, name, port, db, title, endpoints in participants:
        card(s, 8.35, top, 4.36, 1.1, shadow=True)
        box(s, 8.35, top + 0.16, 0.07, 0.78, fill=col, radius=0.03)
        text(s, 8.56, top + 0.09, 2.5, 0.28, [{"runs": [R(name, color=NAVY, bold=True, font=MONO, size=12.6), R(f"  {port}", color=MUTED, bold=False, font=MONO, size=10.4)]}], spacing=None)
        text(s, 8.56, top + 0.37, 3.6, 0.24, title, size=10.8, color=INK, bold=True, spacing=None)
        text(s, 8.56, top + 0.66, 3.98, 0.38, endpoints, size=8.4, color=MUTED, font=MONO, spacing=1.16)
        text(s, 11.25, top + 0.12, 1.35, 0.22, db, size=9.2, color=MUTED, font=MONO, align="right", spacing=None)

    # Стрелки оркестратор → участники
    arrow_data = [
        (2.37, "1 · reserve / release"),
        (3.62, "2 · authorize / refund"),
        (4.87, "3 · create / cancel"),
    ]
    for ay, label in arrow_data:
        line(s, 4.72, ay, 8.3, ay, color=NAVY_LIGHT, width=1.7, arrow=True)
        text(s, 4.82, ay - 0.32, 3.4, 0.24, label, size=9.4, color=NAVY, bold=True, font=MONO, align="center", spacing=None)
    text(s, 4.72, 5.09, 3.55, 0.24, "HTTP · JSON · таймаут 5 с", size=9.0, color=MUTED, font=MONO, align="center", spacing=None)

    # Нижняя полоса фактов
    facts = [
        ("ЗАПУСК", ["docker compose up", "--build -d --wait"]),
        ("ПОРТЫ", ["внутри 8001–8004", "наружу 8080 → UI и /docs"]),
        ("НАДЁЖНОСТЬ", ["healthcheck у каждого", "orders ждёт healthy участников"]),
        ("ДАННЫЕ", ["4 тома: orders.db, inventory.db,", "payments.db, shipping.db"]),
    ]
    for i, (label, lines) in enumerate(facts):
        fx = 0.62 + i * 3.07
        card(s, fx, 5.62, 2.88, 1.0, shadow=False)
        box(s, fx, 5.62, 2.88, 0.05, fill=ORANGE if i == 0 else NAVY_LIGHT, radius=0.02)
        text(s, fx + 0.18, 5.75, 2.55, 0.2, label, size=8.5, color=ORANGE_DARK if i == 0 else MUTED, bold=True, tracking=110, spacing=None)
        paras = [{"text": ln, "font": MONO if i == 0 else FONT, "size": 9.8 if i == 0 else 10.0, "color": NAVY if i != 3 else INK, "spacing": 1.08, "after": 0} for ln in lines]
        text(s, fx + 0.18, 5.99, 2.58, 0.56, paras, size=10.0, color=NAVY, spacing=1.08)
    footer(s)


# ===========================================================================
# 7. Маршрут саги и API
# ===========================================================================
def slide_flow_api(prs) -> None:
    s = L.add_slide(prs)
    header(s, 7, "06 · РЕАЛИЗАЦИЯ", "Маршрут саги и REST API оркестратора", "Один POST создаёт заказ и проводит его по шагам; итог и журнал шагов возвращаются в ответе")

    # Статусы
    box(s, 0.62, 1.82, 2.15, 1.44, fill=NAVY, radius=0.14, shadow=True)
    text(s, 0.84, 1.97, 1.8, 0.26, "PENDING", size=11.5, color=CODE_COMMENT, font=MONO, bold=True, spacing=None)
    text(s, 0.84, 2.28, 1.78, 0.72, "Заказ создан, оркестратор выполняет шаги саги.", size=10.2, color=L.RGBColor.from_string("D7E2EC"), spacing=1.15)
    line(s, 2.87, 2.54, 3.1, 2.54, color=NAVY_LIGHT, width=1.8, arrow=True)

    statuses = [
        (3.16, GREEN_LIGHT, GREEN_LINE, GREEN, "COMPLETED", "Все три шага выполнены: резерв, платёж, доставка созданы.", "reserve → authorize → create"),
        (6.39, RED_LIGHT, RED_LINE, RED, "REJECTED", "Отказ склада или платежа. Если отклонён платёж — резерв снят.", "release (C₁) · иначе компенсаций нет"),
        (9.62, AMBER_LIGHT, AMBER_LINE, AMBER, "CANCELLED", "Доставка отклонила заказ: платёж возвращён, резерв снят.", "refund (C₂) → release (C₁)"),
    ]
    for sx, fill, border, col, title, desc, trace in statuses:
        card(s, sx, 1.82, 3.09, 1.44, fill=fill, line=border, shadow=True)
        text(s, sx + 0.2, 1.95, 2.7, 0.26, title, size=11.8, color=col, font=MONO, bold=True, spacing=None)
        text(s, sx + 0.2, 2.25, 2.72, 0.56, desc, size=10.1, color=INK, spacing=1.13)
        text(s, sx + 0.2, 2.9, 2.72, 0.22, trace, size=8.8, color=col, font=MONO, bold=True, spacing=None)

    # Эндпоинты
    card(s, 0.62, 3.45, 6.0, 3.35)
    text(s, 0.86, 3.6, 5.0, 0.26, "Эндпоинты оркестратора", size=12.4, color=NAVY, bold=True, spacing=None)
    endpoints = [
        ("POST", ORANGE_DARK, ORANGE_LIGHT, "/api/orders", "оформить заказ → 201: статус, total_rub, steps[]"),
        ("GET", BLUE, BLUE_LIGHT, "/api/orders/{order_id}", "маршрут саги и журнал шагов заказа"),
        ("GET", BLUE, BLUE_LIGHT, "/api/orders?limit=20", "история заказов (краткие сводки)"),
        ("GET", BLUE, BLUE_LIGHT, "/api/products", "каталог и остатки — прокси к inventory"),
        ("GET", BLUE, BLUE_LIGHT, "/docs", "Swagger UI со схемами запросов и ответов"),
    ]
    ry = 3.98
    for method, mcol, mfill, path, desc in endpoints:
        mw = 0.5 if method == "GET" else 0.6
        chip(s, 0.86, ry, method, fill=mfill, color=mcol, size=8.6, h=0.25, pad=0.08, width=mw)
        text(s, 0.86 + mw + 0.12, ry - 0.015, 3.2, 0.25, path, size=10.6, color=NAVY, font=MONO, bold=True, spacing=None)
        text(s, 0.86 + mw + 0.12, ry + 0.23, 4.9, 0.22, desc, size=9.6, color=MUTED, spacing=None)
        ry += 0.535

    # Пример запроса
    code = [
        [("POST", CODE_FUNC, True), (" http://localhost:8080/api/orders", CODE_TEXT)],
        [("{", CODE_MUTED)],
        [('  "customer_name": ', CODE_TEXT), ('"Александр Кожевников"', CODE_STRING), (",", CODE_TEXT)],
        [('  "items": ', CODE_TEXT), ('[{"product_id": "keyboard", "quantity": 1},', CODE_STRING)],
        [('            {"product_id": "mouse", "quantity": 2}]', CODE_STRING), (",", CODE_TEXT)],
        [('  "address": ', CODE_TEXT), ('{"city": "Москва", "street": "Невский, 28"}', CODE_STRING)],
        [("}", CODE_MUTED)],
        [("", CODE_TEXT)],
        [("201 Created", CODE_STRING, True), ("  ·  ", CODE_MUTED), ('"status": "COMPLETED"', CODE_STRING, True)],
        [("              ", CODE_TEXT), ('"total_rub": 12900', CODE_STRING), (",  ", CODE_MUTED), ('"reason": null', CODE_STRING)],
        [('"steps": ', CODE_TEXT), ('inventory.reserve → payment.authorize', CODE_FUNC)],
        [("          ", CODE_TEXT), ('→ shipping.create → saga.result(completed)', CODE_FUNC)],
    ]
    code_block(s, 6.81, 3.45, 5.9, 3.35, code, title="POST /API/ORDERS · ЗАПРОС И ОТВЕТ (СОКРАЩЁННО)", size=9.5)
    footer(s)


def build_part1(prs, root: Path) -> None:
    slide_title(prs)
    slide_problem(prs)
    slide_essence(prs)
    slide_compensation(prs)
    slide_orchestration(prs)
    slide_architecture(prs)
    slide_flow_api(prs)
