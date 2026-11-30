# PayKavach — single-container build.
# One URL serves:  /  3D landing · /main/ the application (GPay app + SOC)
#                  /universe/ 3D universe · /about/ overview · /api/ecosystem/* engine API · /docs

# ── 1. Build the React apps ─────────────────────────────────────────────────
FROM node:22-alpine AS web
WORKDIR /src

COPY apps/landing-3d/package*.json apps/landing-3d/
COPY services/engine/frontend/landing/package*.json services/engine/frontend/landing/
COPY services/engine/frontend/gpay-app/package*.json services/engine/frontend/gpay-app/
RUN npm ci --prefix apps/landing-3d \
 && npm ci --prefix services/engine/frontend/landing \
 && npm ci --prefix services/engine/frontend/gpay-app

COPY apps/landing-3d apps/landing-3d
COPY services/engine/frontend services/engine/frontend
RUN npm run build --prefix apps/landing-3d \
 && npm run build --prefix services/engine/frontend/landing \
 && npm run build --prefix services/engine/frontend/gpay-app

# ── 2. Python runtime ───────────────────────────────────────────────────────
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PAYKAVACH_UNIFIED=1 \
    PAYKAVACH_STATIC_DIR=/app/static \
    DATABASE_URL=sqlite:////tmp/paykavach.db \
    PORT=8000
WORKDIR /app

COPY services/guardian/requirements.txt services/guardian/requirements.txt
COPY services/engine/backend/pyproject.toml services/engine/backend/pyproject.toml
RUN pip install --no-cache-dir -r services/guardian/requirements.txt \
 && pip install --no-cache-dir "fastapi>=0.115.0" "uvicorn[standard]>=0.32.0" "sqlalchemy>=2.0.35" "pydantic>=2.9.2" "fastmcp>=1.0" python-dotenv

COPY services/engine/backend/src services/engine/backend/src
COPY services/guardian services/guardian
COPY --from=web /src/services/engine/frontend/dist services/engine/frontend/dist
COPY --from=web /src/apps/landing-3d/dist static/universe
COPY apps/landing/static static/landing

ENV PYTHONPATH=/app/services/engine/backend/src:/app/services
RUN useradd --create-home --uid 10001 paykavach && chown -R paykavach /app
USER paykavach

EXPOSE 8000
# Hosts like Railway inject their own PORT at runtime. The guardian calls the engine
# over loopback, so its URL must follow that port rather than a hardcoded 8000.
# --proxy-headers keeps redirects on https behind the platform's proxy.
CMD ["sh", "-c", "export ECOSYSTEM_API_URL=${ECOSYSTEM_API_URL:-http://127.0.0.1:${PORT}}; exec uvicorn main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*' --app-dir services/engine/backend/src"]
