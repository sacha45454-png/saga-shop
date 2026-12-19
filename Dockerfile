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
