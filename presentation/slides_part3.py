"""Слайды 12–13: тесты, CI, границы прототипа и выводы."""

from __future__ import annotations

from pathlib import Path

from pptx.enum.shapes import MSO_SHAPE

import deck_lib as L
from deck_lib import R

text, box, card, oval, line, bullets, chip = L.text, L.box, L.card, L.oval, L.line, L.bullets, L.chip
badge, header, footer = L.badge, L.header, L.footer

NAVY, NAVY_DARK, NAVY_LIGHT, NAVY_SOFT, NAVY_LINE = L.NAVY, L.NAVY_DARK, L.NAVY_LIGHT, L.NAVY_SOFT, L.NAVY_LINE
CREAM, CARD, WHITE, INK, MUTED, MUTED_LIGHT, LINE = L.CREAM, L.CARD, L.WHITE, L.INK, L.MUTED, L.MUTED_LIGHT, L.LINE
ORANGE, ORANGE_DARK, ORANGE_LIGHT, ORANGE_PALE = L.ORANGE, L.ORANGE_DARK, L.ORANGE_LIGHT, L.ORANGE_PALE
GREEN, GREEN_LIGHT, GREEN_LINE = L.GREEN, L.GREEN_LIGHT, L.GREEN_LINE
AMBER, AMBER_LIGHT, AMBER_LINE = L.AMBER, L.AMBER_LIGHT, L.AMBER_LINE
RED, RED_LIGHT, RED_LINE = L.RED, L.RED_LIGHT, L.RED_LINE
BLUE, BLUE_LIGHT, BLUE_LINE = L.BLUE, L.BLUE_LIGHT, L.BLUE_LINE
CODE_MUTED, CODE_TEXT, CODE_COMMENT = L.CODE_MUTED, L.CODE_TEXT, L.CODE_COMMENT
FONT, MONO = L.FONT, L.MONO

PALE = L.RGBColor.from_string("F8F5EF")
BODY_LIGHT = L.RGBColor.from_string("C9D6E3")
TINT = L.RGBColor.from_string("E8EEF4")


# ===========================================================================
# 12. Тесты, CI и границы прототипа
# ===========================================================================
def slide_quality(prs) -> None:
    s = L.add_slide(prs)
    header(
        s, 12, "11 · КАЧЕСТВО И ГРАНИЦЫ", "Что проверено и где границы прототипа",
        "25 автотестов, два задания CI и честный список того, что понадобится для продакшена",
    )

    cols = [(0.62, ORANGE, "АВТОТЕСТЫ"), (4.72, BLUE, "CI · GITHUB ACTIONS"), (8.82, AMBER, "ГРАНИЦЫ ПРОТОТИПА")]
    for cx, _, _ in cols:
        card(s, cx, 1.82, 3.89, 5.08)
    for cx, col, label in cols:
        text(s, cx + 0.24, 2.0, 3.3, 0.24, label, size=9.2, color=col, bold=True, tracking=110, spacing=None)

    # ---------------- Колонка 1: тесты ----------------
    x = 0.62
    text(s, x + 0.2, 2.26, 1.25, 0.8, "25", size=48, color=NAVY, bold=True, spacing=0.9)
    text(s, x + 1.28, 2.5, 2.2, 0.36, "passed", size=17, color=GREEN, bold=True, spacing=None)
    text(s, x + 1.3, 2.86, 2.35, 0.24, "pytest -q · около 4 секунд", size=9.8, color=MUTED, spacing=None)
    line(s, x + 0.24, 3.2, x + 3.65, 3.2, color=LINE, width=0.9)

    chip(s, x + 0.24, 3.32, "19 модульных", fill=GREEN_LIGHT, color=GREEN, size=9.2, h=0.27, pad=0.12)
    text(
        s, x + 0.24, 3.66, 3.42, 0.82,
        "Каждый сервис отдельно: идемпотентность reserve / authorize / create, возврат остатков при нехватке, лимит платежа, города, валидация.",
        size=10.2, color=INK, spacing=1.14,
    )
    chip(s, x + 0.24, 4.56, "6 e2e", fill=ORANGE_LIGHT, color=ORANGE_DARK, size=9.2, h=0.27, pad=0.12)
    text(
        s, x + 0.24, 4.9, 3.42, 0.66,
        "Четыре живых uvicorn-сервиса, четыре временные БД, запросы по HTTP: все сценарии саги, 422/404, UI и Swagger.",
        size=10.2, color=INK, spacing=1.14,
    )

    box(s, x + 0.24, 5.68, 3.41, 1.04, fill=PALE, line=LINE, line_w=0.8, radius=0.1)
    text(s, x + 0.4, 5.77, 3.1, 0.22, "Что именно ловят тесты", size=9.3, color=NAVY, bold=True, spacing=None)
    text(
        s, x + 0.4, 6.02, 3.12, 0.64,
        "Повторный reserve не списывает остаток дважды · release возвращает товар один раз · DECLINED нельзя вернуть · повторный refund идемпотентен.",
        size=9.2, color=MUTED, spacing=1.13,
    )

    # ---------------- Колонка 2: CI ----------------
    x = 4.72
    text(s, x + 0.24, 2.27, 3.42, 0.3, "Два задания на каждый push", size=15.5, color=NAVY, bold=True, spacing=None)
    text(
        s, x + 0.24, 2.64, 3.42, 0.24,
        [{"runs": [R(".github/workflows/ci.yml", font=MONO, bold=True, color=NAVY, size=9.2), R(" · Python 3.11 · uv", size=9.4, color=MUTED)]}],
        size=9.4, spacing=None,
    )

    # job tests
    box(s, x + 0.24, 3.0, 3.41, 1.1, fill=GREEN_LIGHT, line=GREEN_LINE, line_w=0.8, radius=0.12)
    badge(s, x + 0.38, 3.14, 0.4, "1", fill=GREEN, color=WHITE, size=11.5)
    text(s, x + 0.9, 3.11, 2.6, 0.26, "tests · pytest", size=12.2, color=NAVY, bold=True, font=MONO, spacing=None)
    text(s, x + 0.9, 3.4, 2.68, 0.64, "uv sync --locked\nuv run --locked pytest -q → 25 passed", size=9.4, color=INK, font=MONO, spacing=1.2)

    # job compose
    box(s, x + 0.24, 4.22, 3.41, 1.46, fill=BLUE_LIGHT, line=BLUE_LINE, line_w=0.8, radius=0.12)
    badge(s, x + 0.38, 4.36, 0.4, "2", fill=BLUE, color=WHITE, size=11.5)
    text(s, x + 0.9, 4.33, 2.6, 0.26, "compose · smoke", size=12.2, color=NAVY, bold=True, font=MONO, spacing=None)
    text(
        s, x + 0.36, 4.72, 3.2, 0.92,
        "docker compose up --build -d --wait\nsmoke: 4 сценария, UI, Swagger\nrestart orders → заказ сохранился\ndocker compose down -v",
        size=8.6, color=INK, font=MONO, spacing=1.18,
    )

    box(s, x + 0.24, 5.8, 3.41, 0.92, fill=PALE, line=LINE, line_w=0.8, radius=0.1)
    text(
        s, x + 0.4, 5.9, 3.12, 0.74,
        "Локально проверены docker compose config и actionlint. Полный прогон контейнеров и smoke-сценариев выполняется в GitHub Actions на каждый push.",
        size=9.3, color=INK, spacing=1.14,
    )

    # ---------------- Колонка 3: границы ----------------
    x = 8.82
    text(s, x + 0.24, 2.27, 3.42, 0.3, "Что дальше для продакшена", size=15.5, color=NAVY, bold=True, spacing=None)
    limits = [
        [R("Восстановление саг. ", bold=True, color=NAVY), R("Упал оркестратор — заказ остался в PENDING; нужен воркер по журналу saga_steps.")],
        [R("Outbox и повторы. ", bold=True, color=NAVY), R("Нет retry с backoff и исходящего outbox для надёжной доставки команд.")],
        [R("Сбой компенсации. ", bold=True, color=NAVY), R("Сейчас только фиксируется в журнале — нужны фоновые повторы и алерты.")],
        [R("Прод-инфраструктура. ", bold=True, color=NAVY), R("SQLite → PostgreSQL, correlation ID и OpenTelemetry, аутентификация.")],
    ]
    bullets(s, x + 0.24, 2.72, 3.43, 2.5, limits, size=9.9, marker_color=AMBER, marker="→", after=5, spacing=1.1)

    box(s, x + 0.24, 5.32, 3.41, 1.34, fill=AMBER_LIGHT, line=AMBER_LINE, line_w=0.8, radius=0.1)
    text(s, x + 0.4, 5.44, 3.1, 0.22, "Что уже есть в прототипе", size=9.6, color=AMBER, bold=True, spacing=None)
    text(
        s, x + 0.4, 5.7, 3.12, 0.9,
        "Явный оркестратор, идемпотентные шаги и компенсации, журнал saga_steps, 4 сценария в веб-панели, 25 тестов, Docker Compose с healthcheck и два задания CI.",
        size=9.6, color=INK, spacing=1.14,
    )
    footer(s)


# ===========================================================================
# 13. Выводы
# ===========================================================================
def slide_conclusions(prs) -> None:
    s = L.add_slide(prs, bg=NAVY_DARK)
    box(s, 0, 0, L.SLIDE_W, 0.07, fill=ORANGE, radius=0)
    box(s, 10.9, -2.0, 4.6, 4.6, fill=None, line=NAVY_LINE, line_w=1.0, shape_type=MSO_SHAPE.OVAL)
    box(s, -3.0, 5.8, 4.4, 4.4, fill=None, line=NAVY_LINE, line_w=1.0, shape_type=MSO_SHAPE.OVAL)

    chip(s, 0.75, 0.62, "ВЫВОДЫ", fill=ORANGE, color=NAVY_DARK, size=9.8, h=0.32, pad=0.15)
    text(s, 0.72, 1.04, 10.5, 0.62, "Что важно запомнить", size=31, color=WHITE, bold=True, spacing=0.98)

    items = [
        ("Saga: локальные транзакции + компенсации",
         "Каждый сервис фиксирует шаг сразу, в своей БД. При сбое уже выполненные шаги компенсируются в обратном порядке."),
        ("Компенсация — не rollback",
         "Это новое бизнес-действие: деньги реально возвращаются, резерв реально снимается. Шаги и компенсации идемпотентны."),
        ("Оркестрация: контроль в одном месте",
         "Сценарий у оркестратора: проще читать, тестировать и наблюдать. Плата — связность и точка отказа; хореография — свобода, но логика размазана."),
        ("Прототип работает — продакшен сложнее",
         "Для надёжности нужны восстановление PENDING-саг, outbox и retry, контроль сбоев компенсаций, PostgreSQL и трассировка."),
    ]
    positions = [(0.75, 2.0), (6.9, 2.0), (0.75, 3.62), (6.9, 3.62)]
    for i, ((hx, hy), (head, body)) in enumerate(zip(positions, items)):
        cw, ch = 5.68, 1.48
        box(s, hx, hy, cw, ch, fill=NAVY_SOFT, line=NAVY_LINE, line_w=1.0, radius=0.16, shadow=True)
        badge(s, hx + 0.24, hy + 0.22, 0.44, str(i + 1), fill=ORANGE, color=NAVY_DARK, size=14)
        text(s, hx + 0.84, hy + 0.2, cw - 1.02, 0.32, head, size=13.8, color=WHITE, bold=True, spacing=None)
        text(s, hx + 0.84, hy + 0.57, cw - 1.06, 0.84, body, size=10.8, color=BODY_LIGHT, spacing=1.18)

    line(s, 0.75, 5.3, 12.58, 5.3, color=NAVY_LINE, width=1.0)

    text(s, 0.75, 5.44, 6.4, 0.5, "Спасибо за внимание!", size=27, color=WHITE, bold=True, spacing=None)
    text(s, 0.75, 6.02, 6.4, 0.28, "Готов ответить на вопросы", size=12.5, color=MUTED_LIGHT, spacing=None)

    text(s, 5.2, 5.5, 7.38, 0.24, "Код, презентация и текст речи:", size=10.2, color=MUTED_LIGHT, align="right", spacing=None)
    text(s, 5.2, 5.77, 7.38, 0.3, "github.com/sacha45454-png/prog5-saga-orchestration", size=12.5, color=CODE_COMMENT, bold=True, font=MONO, align="right", spacing=None)
    text(s, 5.2, 6.15, 7.38, 0.24, "Кожевников Александр Николаевич · PROG-5 · 2026", size=10.2, color=MUTED_LIGHT, align="right", spacing=None)


def build_part3(prs, root: Path) -> None:
    slide_quality(prs)
    slide_conclusions(prs)
