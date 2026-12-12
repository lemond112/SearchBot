FROM python:3.12-slim AS base

FROM base AS dependencies
WORKDIR /app
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /usr/local/bin/uv
COPY .python-version pyproject.toml uv.lock ./
RUN uv sync --locked --no-default-groups --no-cache --no-python-downloads

FROM base
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

RUN groupadd --system searchbot \
    && useradd --system --gid searchbot --no-create-home searchbot \
    && install -d -o searchbot -g searchbot /app/data /app/logs

COPY --from=dependencies /app/.venv .venv
COPY config.py exceptions.py main.py ./
COPY bot/ bot/
COPY search/ search/
COPY user_settings/ user_settings/

USER searchbot
CMD ["/app/.venv/bin/python", "main.py"]
