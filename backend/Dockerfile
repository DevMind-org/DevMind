FROM python:3.11.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --uid 10001 --create-home --shell /usr/sbin/nologin appuser

COPY examples ./examples
COPY backend ./backend
COPY models ./models
COPY handoff ./handoff
COPY slm_server ./slm_server
COPY orchestrator ./orchestrator
RUN install -d -o 10001 -g 10001 logs .devmind \
    && chown 10001:10001 backend/security/audit

USER 10001:10001

EXPOSE 8000

CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
