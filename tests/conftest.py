"""Общие фикстуры pytest: живой e2e-стенд из четырёх сервисов."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Iterator

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_until_healthy(base_url: str, process: subprocess.Popen, log_path: Path, timeout: float = 25.0) -> None:
    deadline = time.monotonic() + timeout
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        if process.poll() is not None:
            logs = log_path.read_text(encoding="utf-8", errors="replace")
            raise RuntimeError(
                f"Сервис {base_url} завершился с кодом {process.returncode}:\n{logs}"
            )
        try:
            response = httpx.get(f"{base_url}/health", timeout=1.0)
            if response.status_code == 200:
                return
        except httpx.HTTPError as exc:
            last_error = exc
        time.sleep(0.15)
    logs = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
    raise RuntimeError(f"Сервис {base_url} не поднялся за {timeout}с ({last_error}):\n{logs}")


@pytest.fixture(scope="module")
def live_services(tmp_path_factory: pytest.TempPathFactory) -> Iterator[dict[str, str]]:
    """Поднять 4 настоящих uvicorn-процесса на свободных портах и отдельных БД."""
    data_dir = tmp_path_factory.mktemp("saga-data")
    logs_dir = tmp_path_factory.mktemp("saga-logs")
    ports = {
        name: _free_port()
        for name in ("inventory", "payments", "shipping", "orders")
    }

    env = os.environ.copy()
    env.update(
        {
            "ORDERS_DB_PATH": str(data_dir / "orders.db"),
            "INVENTORY_DB_PATH": str(data_dir / "inventory.db"),
            "PAYMENTS_DB_PATH": str(data_dir / "payments.db"),
            "SHIPPING_DB_PATH": str(data_dir / "shipping.db"),
            "INVENTORY_URL": f"http://127.0.0.1:{ports['inventory']}",
            "PAYMENTS_URL": f"http://127.0.0.1:{ports['payments']}",
            "SHIPPING_URL": f"http://127.0.0.1:{ports['shipping']}",
            "PAYMENT_LIMIT_RUB": "50000",
            "SHIPPING_UNSUPPORTED_CITIES": "Магадан,Норильск,Якутск",
        }
    )
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")

    modules = {
        "inventory": "saga_shop.inventory.app:app",
        "payments": "saga_shop.payments.app:app",
        "shipping": "saga_shop.shipping.app:app",
        "orders": "saga_shop.orders.app:app",
    }

    processes: dict[str, tuple[subprocess.Popen, Path]] = {}
    log_files = []
    try:
        for name in ("inventory", "payments", "shipping", "orders"):
            log_path = logs_dir / f"{name}.log"
            log_file = log_path.open("w", encoding="utf-8")
            log_files.append(log_file)
            process = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    modules[name],
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(ports[name]),
                    "--log-level",
                    "warning",
                ],
                cwd=ROOT,
                env=env,
                stdout=log_file,
                stderr=subprocess.STDOUT,
            )
            processes[name] = (process, log_path)

        for name in ("inventory", "payments", "shipping", "orders"):
            process, log_path = processes[name]
            _wait_until_healthy(f"http://127.0.0.1:{ports[name]}", process, log_path)

        yield {name: f"http://127.0.0.1:{port}" for name, port in ports.items()}
    finally:
        for process, _ in processes.values():
            if process.poll() is None:
                process.terminate()
        for process, _ in processes.values():
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
        for log_file in log_files:
            log_file.close()
