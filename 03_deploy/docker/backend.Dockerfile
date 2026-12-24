FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

COPY 01_source/backend/requirements.txt /app/01_source/backend/requirements.txt
RUN pip install --upgrade pip && pip install -r /app/01_source/backend/requirements.txt

COPY 01_source/backend /app/01_source/backend
COPY 01_source/migrations /app/01_source/migrations
COPY _reference/sample_data /app/_reference/sample_data
COPY 02_tests/evaluation /app/02_tests/evaluation

WORKDIR /app/01_source/backend
EXPOSE 8000

CMD ["sh", "-c", "alembic -c ../migrations/alembic.ini upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
