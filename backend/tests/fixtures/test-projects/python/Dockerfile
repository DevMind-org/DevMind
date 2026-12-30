FROM python:3.12.8-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && groupadd --system app \
    && useradd --system --gid app app
COPY --chown=app:app . .
RUN chown app:app /app
USER app
CMD ["python", "-m", "pytest", "-q"]
