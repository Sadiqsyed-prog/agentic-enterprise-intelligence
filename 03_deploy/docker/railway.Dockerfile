FROM node:22-alpine AS frontend-build
WORKDIR /app/01_source/frontend

COPY 01_source/frontend/package*.json ./
RUN npm ci

COPY 01_source/frontend ./
RUN npm run build

FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    SERVE_FRONTEND_DIR=/app/01_source/frontend/dist

COPY 01_source/backend/requirements.txt /app/01_source/backend/requirements.txt
RUN pip install --upgrade pip && pip install -r /app/01_source/backend/requirements.txt

COPY 01_source/backend /app/01_source/backend
COPY 01_source/migrations /app/01_source/migrations
COPY _reference/sample_data /app/_reference/sample_data
COPY 02_tests/evaluation /app/02_tests/evaluation
COPY --from=frontend-build /app/01_source/frontend/dist /app/01_source/frontend/dist

RUN mkdir -p /data/uploads

WORKDIR /app/01_source/backend
EXPOSE 8000

CMD ["sh", "-c", "alembic -c ../migrations/alembic.ini upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
