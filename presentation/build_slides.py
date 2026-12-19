#!/usr/bin/env python3
"""Генератор презентации «Паттерн Saga: распределённые транзакции без 2PC».

Требуется пакет python-pptx (Pillow ставится вместе с ним). Пример запуска:
    uv run --no-project --with python-pptx python presentation/build_slides.py

Результат: presentation/slides.pptx (13 слайдов). PDF-версия сохраняется из
PowerPoint: Файл → Экспорт → PDF, либо скриптом PowerPoint COM (см. README).
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import deck_lib as L  # noqa: E402
from slides_part1 import build_part1  # noqa: E402
from slides_part2 import build_part2  # noqa: E402
from slides_part3 import build_part3  # noqa: E402


def main() -> int:
    prs = L.new_presentation()
    build_part1(prs, ROOT)
    build_part2(prs, ROOT)
    build_part3(prs, ROOT)

    core = prs.core_properties
    core.title = "Паттерн Saga: распределённые транзакции без 2PC"
    core.author = "Кожевников Александр Николаевич"
    core.subject = "PROG-5 · исследование паттернов микросервисной архитектуры"
    core.keywords = "Saga, микросервисы, оркестрация, компенсации, FastAPI, SagaShop"
    core.comments = "Проект: https://github.com/sacha45454-png/prog5-saga-orchestration"

    out = HERE / "slides.pptx"
    prs.save(out)
    print(f"Saved {out} ({len(prs.slides)} slides)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
