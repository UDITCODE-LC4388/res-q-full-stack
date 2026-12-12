FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    RESQ_PRODUCTION=true

RUN groupadd --system resq && useradd --system --gid resq --create-home resq

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY app ./app
COPY configs ./configs
COPY artifacts ./artifacts
COPY reports ./reports
COPY artifacts ./artifacts
COPY reports ./reports

RUN pip install --no-cache-dir --upgrade pip && pip install --no-cache-dir -e ".[train]" && chown -R resq:resq /app

USER resq

EXPOSE 8000 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/v1/health', timeout=3)" || exit 1

CMD ["sh", "-c", "uvicorn resqfraud.serve.api:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --no-server-header"]
