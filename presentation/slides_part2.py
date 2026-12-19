"""Слайды 8–11: код оркестратора и три демо-сценария с живыми скриншотами."""

from __future__ import annotations

from pathlib import Path

import deck_lib as L
from deck_lib import R

text, box, card, oval, line, bullets, chip = L.text, L.box, L.card, L.oval, L.line, L.bullets, L.chip
badge, header, footer, code_block, picture_fit = L.badge, L.header, L.footer, L.code_block, L.picture_fit

NAVY, NAVY_DARK, NAVY_LIGHT, NAVY_SOFT, NAVY_LINE = L.NAVY, L.NAVY_DARK, L.NAVY_LIGHT, L.NAVY_SOFT, L.NAVY_LINE
CREAM, CARD, WHITE, INK, MUTED, MUTED_LIGHT, LINE = L.CREAM, L.CARD, L.WHITE, L.INK, L.MUTED, L.MUTED_LIGHT, L.LINE
ORANGE, ORANGE_DARK, ORANGE_LIGHT, ORANGE_PALE = L.ORANGE, L.ORANGE_DARK, L.ORANGE_LIGHT, L.ORANGE_PALE
GREEN, GREEN_LIGHT, GREEN_LINE = L.GREEN, L.GREEN_LIGHT, L.GREEN_LINE
AMBER, AMBER_LIGHT, AMBER_LINE = L.AMBER, L.AMBER_LIGHT, L.AMBER_LINE
RED, RED_LIGHT, RED_LINE = L.RED, L.RED_LIGHT, L.RED_LINE
BLUE, BLUE_LIGHT, BLUE_LINE = L.BLUE, L.BLUE_LIGHT, L.BLUE_LINE
CODE_TEXT, CODE_MUTED, CODE_COMMENT, CODE_KEYWORD, CODE_STRING, CODE_FUNC = (
    L.CODE_TEXT, L.CODE_MUTED, L.CODE_COMMENT, L.CODE_KEYWORD, L.CODE_STRING, L.CODE_FUNC
)
FONT, MONO = L.FONT, L.MONO

NEUTRAL_TAG_BG = L.RGBColor.from_string("E8EEF4")


# ===========================================================================
# 8. Код оркестратора
# ===========================================================================
def slide_code(prs) -> None:
    s = L.add_slide(prs)
    header(
        s, 8, "07 · РЕАЛИЗАЦИЯ", "Оркестратор: сценарий и компенсации в одном месте",
        "Фрагмент метода place_order из saga_shop/orders/orchestrator.py — имена шагов и логика реальные, вызовы упрощены для слайда",
    )

    M = CODE_MUTED
    T = CODE_TEXT
    K = CODE_KEYWORD
    S = CODE_STRING
    F = CODE_FUNC
    C = CODE_COMMENT
    code = [
        [("async def ", K), ("place_order", F), ("(self, payload):", T)],
        [("    order_id = new_id(", T), ('"ord"', S), (")", T)],
        [("    self.store.create_order(order_id, ...)      ", T), ("# PENDING", C)],
        [("", T)],
        [("    # Шаг 1. Склад: резерв товара", C)],
        [("    res = ", T), ("await ", K), ("self._reserve_inventory(order_id, items)", F)],
        [("    if ", K), ('res.status != "RESERVED":', T)],
        [("        return ", K), ("self._finish(order_id, ", F), ('"REJECTED", res.reason)', S)],
        [("", T)],
        [("    # Шаг 2. Платежи: авторизация на сумму резерва", C)],
        [("    pay = ", T), ("await ", K), ("self._authorize_payment(order_id, res.total_rub)", F)],
        [("    if ", K), ('pay.status != "AUTHORIZED":', T)],
        [("        ", T), ("await ", K), ("self._release_inventory(order_id, res.id)   ", F), ("# C₁", C)],
        [("        return ", K), ("self._finish(order_id, ", F), ('"REJECTED", "payment_declined")', S)],
        [("", T)],
        [("    # Шаг 3. Доставка: создание отправления", C)],
        [("    ship = ", T), ("await ", K), ("self._create_shipment(order_id, address)", F)],
        [("    if ", K), ('ship.status != "CREATED":', T)],
        [("        ", T), ("await ", K), ("self._refund_payment(order_id, pay.id)      ", F), ("# C₂", C)],
        [("        ", T), ("await ", K), ("self._release_inventory(order_id, res.id)   ", F), ("# C₁", C)],
        [("        return ", K), ("self._finish(order_id, ", F), ('"CANCELLED", ship.reason)', S)],
        [("", T)],
        [("    return ", K), ("self._finish(order_id, ", F), ('"COMPLETED", None)', S)],
    ]
    code_block(s, 0.62, 1.82, 7.55, 5.08, code, title="SAGA_SHOP/ORDERS/ORCHESTRATOR.PY · PLACE_ORDER", size=10.1)

    notes = [
        (ORANGE, "Явный сценарий", "Шаги вперёд и компенсации читаются сверху вниз в одном методе — не нужно собирать логику из подписок на события."),
        (NAVY_LIGHT, "Журнал шагов", [R("Каждый шаг пишется в "), R("saga_steps", font=MONO, bold=True, color=NAVY), R(": step, kind ("), R("forward", font=MONO, color=NAVY), R(" / "), R("compensation", font=MONO, color=NAVY), R(" / "), R("result", font=MONO, color=NAVY), R("), status, detail, created_at.")]),
        (GREEN, "Идемпотентность", "order_id — ключ для склада, платежей и доставки. SQLite BEGIN IMMEDIATE защищает остатки от гонок; повторный вызов безопасен."),
        (RED, "Отказ — не исключение", "HTTP-ошибка или таймаут участника превращаются в reason и запускают компенсации; факт сбоя остаётся в журнале."),
    ]
    nx, nw = 8.42, 4.29
    ny, nh, gap = 1.82, 1.165, 0.14
    for i, (col, head, body) in enumerate(notes):
        card(s, nx, ny, nw, nh, shadow=True)
        box(s, nx, ny + 0.14, 0.07, nh - 0.28, fill=col, radius=0.03)
        text(s, nx + 0.24, ny + 0.12, nw - 0.4, 0.28, head, size=12.2, color=NAVY, bold=True, spacing=None)
        if isinstance(body, list):
            text(s, nx + 0.24, ny + 0.43, nw - 0.42, nh - 0.5, [{"runs": body}], size=10.2, color=INK, spacing=1.12)
        else:
            text(s, nx + 0.24, ny + 0.43, nw - 0.42, nh - 0.5, body, size=10.2, color=INK, spacing=1.12)
        ny += nh + gap
    footer(s)


# ===========================================================================
# Общее «табло» для демо-слайдов 9–11: журнал шагов, метрики, вывод
# ===========================================================================
_STATE_VALUES = {"COMPLETED", "REJECTED", "CANCELLED", "AUTHORIZED", "DECLINED", "REFUNDED", "CREATED"}
_KIND_STYLE = {
    "ok": (GREEN, GREEN_LIGHT, GREEN),
    "failed": (RED, RED_LIGHT, RED),
    "comp": (AMBER, AMBER_LIGHT, AMBER),
    "result": (NAVY_LIGHT, NAVY, L.CODE_COMMENT),
}


def trace_board(
    s,
    rows: list[tuple[str, str, str, str, str, object, object]],
    metrics: list[tuple[str, str, object]],
    note_runs: list[tuple[str, dict]],
    *,
    dense: bool = False,
    note_fill=GREEN_LIGHT,
    note_line=GREEN_LINE,
) -> None:
    """Правая колонка демо-слайда: журнал шагов, 4 метрики и итоговая плашка."""
    x, w, top = 6.1, 6.61, 1.82
    text(s, x, top, w, 0.22, "ЖУРНАЛ ШАГОВ · GET /API/ORDERS/{ORDER_ID}", size=8.7, color=MUTED, bold=True, tracking=90, font=MONO, spacing=None)

    if dense:
        y, row_h, gap = top + 0.24, 0.55, 0.055
        cmd_size, det_size, line1_dy, det_dy = 10.3, 9.5, 0.055, 0.28
        badge_d, badge_dy, text_dx, strip_w = 0.3, 0.125, 0.56, 0.06
        tag_y_dy, tag_h, tag_size = 0.06, 0.22, 8.0
        metrics_h, metric_dy, note_y, note_h = 0.64, 0.03, 6.44, 0.48
    else:
        y, row_h, gap = top + 0.28, 0.68, 0.1
        cmd_size, det_size, line1_dy, det_dy = 10.8, 10.0, 0.085, 0.33
        badge_d, badge_dy, text_dx, strip_w = 0.34, 0.17, 0.58, 0.065
        tag_y_dy, tag_h, tag_size = 0.12, 0.24, 8.3
        metrics_h, metric_dy, note_y, note_h = 0.84, 0.14, 6.22, 0.62

    for num, cmd, detail, kind, tag_text, tag_fg, tag_bg in rows:
        strip, b_fill, b_fg = _KIND_STYLE[kind]
        card(s, x, y, w, row_h, shadow=False, line=LINE)
        box(s, x, y, strip_w, row_h, fill=strip, radius=0.03)
        badge(s, x + 0.15, y + badge_dy, badge_d, num, fill=b_fill, color=b_fg, size=10.4 if dense else 11)
        text(s, x + text_dx, y + line1_dy, 4.0, 0.23, cmd, size=cmd_size, color=NAVY, bold=True, font=MONO, spacing=None)
        tw = L.chip_width(tag_text, size=tag_size, pad=0.1, mono=True)
        chip(s, x + w - 0.14 - tw, y + tag_y_dy, tag_text, fill=tag_bg, color=tag_fg, size=tag_size, h=tag_h, pad=0.1, mono=True, width=tw)
        text(s, x + text_dx, y + det_dy, w - text_dx - 0.18, row_h - det_dy, detail, size=det_size, color=INK, spacing=1.02)
        y += row_h + gap

    # Метрики
    my = y + metric_dy
    n = len(metrics)
    mg = 0.11
    mw = (w - mg * (n - 1)) / n
    for i, (label, value, col) in enumerate(metrics):
        mx = x + i * (mw + mg)
        card(s, mx, my, mw, metrics_h, shadow=False)
        text(s, mx + 0.13, my + (0.07 if dense else 0.11), mw - 0.18, 0.2, label, size=7.3 if dense else 7.8, color=MUTED, bold=True, tracking=70, spacing=None)
        is_state = value in _STATE_VALUES
        vsize = 10.8 if len(value) > 9 else (12.2 if dense else 13.2)
        text(s, mx + 0.13, my + (0.23 if dense else 0.32), mw - 0.16, 0.3, value, size=vsize, color=col, bold=True, font=MONO if is_state else FONT, spacing=None)

    # Итоговая плашка
    box(s, x, note_y, w, note_h, fill=note_fill, line=note_line, line_w=0.9, radius=0.1)
    text(s, x + 0.18, note_y, w - 0.34, note_h, [{"runs": note_runs}], size=9.7 if dense else 10.2, color=INK, anchor="middle", spacing=1.12)


def _demo_header(s, number: int, kicker: str, title: str, subtitle: str) -> None:
    header(s, number, kicker, title, subtitle)


# ===========================================================================
# 9. Демо 1 — успешный заказ
# ===========================================================================
def slide_demo_success(prs, root: Path) -> None:
    s = L.add_slide(prs)
    _demo_header(
        s, 9, "08 · ДЕМО · СЦЕНАРИЙ 01", "Успешный заказ: все шаги вперёд",
        "Клавиатура + 2 мыши → Москва · 12 900 ₽ · один POST /api/orders запускает сагу",
    )
    picture_fit(s, root / "docs" / "screenshots" / "dashboard-success.png", 0.62, 1.8, 5.24, 5.1)

    rows = [
        ("1", "inventory.reserve", "Резерв res_… на 12 900 ₽ · позиций: 2", "ok", "forward · ok", GREEN, GREEN_LIGHT),
        ("2", "payment.authorize", "Платёж pay_… авторизован на 12 900 ₽", "ok", "forward · ok", GREEN, GREEN_LIGHT),
        ("3", "shipping.create", "Доставка shp_… создана · Москва, Невский проспект, 28", "ok", "forward · ok", GREEN, GREEN_LIGHT),
        ("4", "saga.result", "Все шаги выполнены: резерв, платёж, доставка", "result", "result · completed", NAVY, NEUTRAL_TAG_BG),
    ]
    metrics = [
        ("СТАТУС", "COMPLETED", GREEN),
        ("СУММА", "12 900 ₽", NAVY),
        ("ПЛАТЁЖ", "AUTHORIZED", GREEN),
        ("ДОСТАВКА", "CREATED", GREEN),
    ]
    note = [
        R("Компенсации не понадобились. ", bold=True, color=GREEN),
        R("Остатки: клавиатура 12 → 11, мышь 20 → 18. В журнале — четыре записи: три шага вперёд и итог."),
    ]
    trace_board(s, rows, metrics, note, note_fill=GREEN_LIGHT, note_line=GREEN_LINE)
    footer(s)


# ===========================================================================
# 10. Демо 2 — банк отклонил платёж
# ===========================================================================
def slide_demo_payment(prs, root: Path) -> None:
    s = L.add_slide(prs)
    _demo_header(
        s, 10, "09 · ДЕМО · СЦЕНАРИЙ 02", "Банк отклонил платёж — склад компенсирован",
        "Ноутбук за 78 000 ₽ превышает учебный лимит 50 000 ₽ → DECLINED · limit_exceeded",
    )
    picture_fit(s, root / "docs" / "screenshots" / "dashboard-payment-declined.png", 0.62, 1.8, 5.24, 5.1)

    rows = [
        ("1", "inventory.reserve", "Резерв res_… на 78 000 ₽ · позиций: 1", "ok", "forward · ok", GREEN, GREEN_LIGHT),
        ("2", "payment.authorize", "payment_declined · Банк отклонил платёж на 78 000 ₽: превышен лимит", "failed", "forward · failed", RED, RED_LIGHT),
        ("3", "inventory.release", "Резерв res_… снят, товар возвращён на склад", "comp", "compensation · ok", AMBER, AMBER_LIGHT),
        ("4", "saga.result", "Заказ отклонён: банк отклонил платёж (payment_declined)", "result", "result · rejected", RED, RED_LIGHT),
    ]
    metrics = [
        ("СТАТУС", "REJECTED", RED),
        ("СУММА ЗАКАЗА", "78 000 ₽", NAVY),
        ("ПЛАТЁЖ", "DECLINED", RED),
        ("ОСТАТОК", "3 → 3", GREEN),
    ]
    note = [
        R("Компенсация — не откат: ", bold=True, color=RED),
        R("платёж остался в истории как DECLINED, доставка не создавалась, резерв снят (RELEASED)."),
    ]
    trace_board(s, rows, metrics, note, note_fill=RED_LIGHT, note_line=RED_LINE)
    footer(s)


# ===========================================================================
# 11. Демо 3 — доставка не приняла город
# ===========================================================================
def slide_demo_shipping(prs, root: Path) -> None:
    s = L.add_slide(prs)
    _demo_header(
        s, 11, "10 · ДЕМО · СЦЕНАРИЙ 03", "Доставка не приняла город — две компенсации",
        "Монитор → Магадан (недоступный город) · 32 000 ₽ · компенсации в строго обратном порядке",
    )
    picture_fit(s, root / "docs" / "screenshots" / "dashboard-shipping-failure.png", 0.62, 1.8, 5.24, 5.1)

    rows = [
        ("1", "inventory.reserve", "Резерв res_… на 32 000 ₽ · позиций: 1", "ok", "forward · ok", GREEN, GREEN_LIGHT),
        ("2", "payment.authorize", "Платёж pay_… авторизован на 32 000 ₽", "ok", "forward · ok", GREEN, GREEN_LIGHT),
        ("3", "shipping.create", "unsupported_destination · Доставка в город «Магадан» не выполняется", "failed", "forward · failed", RED, RED_LIGHT),
        ("4", "payment.refund", "Платёж pay_… возвращён клиенту (REFUNDED)", "comp", "compensation · ok", AMBER, AMBER_LIGHT),
        ("5", "inventory.release", "Резерв res_… снят, товар возвращён на склад", "comp", "compensation · ok", AMBER, AMBER_LIGHT),
        ("6", "saga.result", "Заказ отменён: доставка в этот город не выполняется; запущены компенсации", "result", "result · cancelled", AMBER, AMBER_LIGHT),
    ]
    metrics = [
        ("СТАТУС", "CANCELLED", AMBER),
        ("ПЛАТЁЖ", "REFUNDED", GREEN),
        ("ОСТАТОК", "5 → 5", GREEN),
        ("КОМПЕНСАЦИИ", "2", AMBER),
    ]
    note = [
        R("Сценарий 04: ", bold=True, color=AMBER, ),
        R("100 мышей при остатке 20 → отказ на шаге 1 (insufficient_stock), компенсаций нет."),
    ]
    trace_board(s, rows, metrics, note, dense=True, note_fill=AMBER_LIGHT, note_line=AMBER_LINE)
    footer(s)


def build_part2(prs, root: Path) -> None:
    slide_code(prs)
    slide_demo_success(prs, root)
    slide_demo_payment(prs, root)
    slide_demo_shipping(prs, root)
