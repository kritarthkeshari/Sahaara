# One Dockerfile, three targets:
#   dev         - used by docker compose for api, worker and tests (code is mounted live)
#   production  - used by Railway: backend plus the built React dashboard
#   frontend-build - builds the React app (also used by CI)

# ---------- React dashboard build ----------
FROM node:22-slim AS frontend-build
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ---------- Python base (shared) ----------
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY backend/requirements.txt ./
RUN pip install -r requirements.txt

# ---------- Development: adds test tools, reloads on code change ----------
FROM base AS dev
# Fonts and text shaping (libraqm) for generating the synthetic prescription
# images in evals/ (Latin and Devanagari). Dev only: production doesn't need them.
RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-dejavu-core fonts-lohit-deva libraqm0 \
    && rm -rf /var/lib/apt/lists/*
COPY backend/requirements-dev.txt ./
RUN pip install -r requirements-dev.txt
COPY backend/ ./
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]

# ---------- Production: no test tools, runs as a non-root user ----------
FROM base AS production
COPY backend/ ./
COPY --from=frontend-build /frontend/dist ./app/static
RUN useradd --create-home appuser
USER appuser
# Railway sets $PORT; default to 8000 locally.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
