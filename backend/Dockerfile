FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml requirements.txt ./
RUN pip install --only-binary :all: --no-binary http-ece --require-hashes -r requirements.txt

COPY manage.py ./
COPY config ./config
COPY apps ./apps

RUN groupadd --system nonroot \
    && useradd --system --gid nonroot --create-home nonroot \
    && chown -R nonroot:nonroot /app

USER nonroot

EXPOSE 8000
