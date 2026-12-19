#!/usr/bin/env python3
"""Локальный запуск всех четырёх сервисов SagaShop без Docker.

Использование:
    uv run --locked python -X utf8 scripts/run_local.py

Остановка: Ctrl+C. Данные SQLite складываются в каталог .data/.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / ".data"

SERVICES = [
    ("inventory", "saga_shop.inventory.app:app", "INVENTORY_PORT", 8002),
    ("payments", "saga_shop.payments.app:app", "PAYMENTS_PORT", 8003),
    ("shipping", "saga_shop.shipping.app:app", "SHIPPING_PORT", 8004),
    ("orders", "saga_shop.orders.app:app", "ORDERS_PORT", 8001),
]


def port_for(env_name: str, default: int) -> int:
    raw = os.getenv(env_name)
    if raw and raw.strip().isdigit():
        return int(raw.strip())
    return default


def wait_health(url: str, proc: subprocess.Popen, timeout: float = 20.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(url, timeout=1.0) as response:
                if response.status == 200:
                    return True
        except (urllib.error.URLError, OSError, ValueError):
            pass
        time.sleep(0.2)
    return False


def stop_all(processes: list[subprocess.Popen]) -> None:
    for proc in processes:
        if proc.poll() is None:
            proc.terminate()
    for proc in processes:
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)


def main() -> int:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    ports = {name: port_for(env_name, default) for name, _, env_name, default in SERVICES}
    env = os.environ.copy()
    env.update(
        {
            "PYTHONPATH": str(ROOT) + os.pathsep + env.get("PYTHONPATH", ""),
            "ORDERS_DB_PATH": str(DATA_DIR / "orders.db"),
            "INVENTORY_DB_PATH": str(DATA_DIR / "inventory.db"),
            "PAYMENTS_DB_PATH": str(DATA_DIR / "payments.db"),
            "SHIPPING_DB_PATH": str(DATA_DIR / "shipping.db"),
            "INVENTORY_URL": f"http://127.0.0.1:{ports['inventory']}",
            "PAYMENTS_URL": f"http://127.0.0.1:{ports['payments']}",
            "SHIPPING_URL": f"http://127.0.0.1:{ports['shipping']}",
            "PAYMENT_LIMIT_RUB": env.get("PAYMENT_LIMIT_RUB", "50000"),
            "SHIPPING_UNSUPPORTED_CITIES": env.get(
                "SHIPPING_UNSUPPORTED_CITIES", "Магадан,Норильск,Якутск"
            ),
        }
    )

    processes: list[subprocess.Popen] = []
    try:
        for name, module, _, _ in SERVICES:
            port = ports[name]
            print(f"[start] {name:<9} http://127.0.0.1:{port}  ({module})", flush=True)
            proc = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    module,
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(port),
                ],
                cwd=ROOT,
                env=env,
            )
            processes.append(proc)

        for (name, _, _, _), proc in zip(SERVICES, processes):
            health_url = f"http://127.0.0.1:{ports[name]}/health"
            if not wait_health(health_url, proc):
                print(f"[error] Сервис {name} не поднялся. Смотрите лог выше.", file=sys.stderr)
                return 1

        print(flush=True)
        print("SagaShop готов:", flush=True)
        print(f"  Веб-панель : http://127.0.0.1:{ports['orders']}/", flush=True)
        print(f"  Swagger UI : http://127.0.0.1:{ports['orders']}/docs", flush=True)
        print(f"  Каталог    : http://127.0.0.1:{ports['orders']}/api/products", flush=True)
        print("Остановка: Ctrl+C", flush=True)

        while True:
            for (name, _, _, _), proc in zip(SERVICES, processes):
                code = proc.poll()
                if code is not None:
                    print(f"[error] Сервис {name} завершился с кодом {code}", file=sys.stderr)
                    return 1
            time.sleep(0.4)
    except KeyboardInterrupt:
        print("\n[stop] Останавливаем сервисы…", flush=True)
        return 0
    finally:
        stop_all(processes)


if __name__ == "__main__":
    raise SystemExit(main())
