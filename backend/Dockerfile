# IWAMIS-AI backend — FastAPI (Python 3.12). No torch / embeddings needed in Phase 1.
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1
# hadolint ignore=DL3008
RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt
COPY . .
# Non-root (VAPT-aligned). Domain pack is bind-mounted read-only at /domains/wamis.
# UID 1002 = host user hwtuser2 (same as SAHAYAK) so the bind-mounted ./data is writable.
RUN useradd -m -u 1002 -o appuser && mkdir -p /app/data && chown -R appuser:appuser /app
USER appuser
ENV DOMAIN_DIR=/domains/wamis
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 CMD curl -fsS http://localhost:8000/api/health || exit 1
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
