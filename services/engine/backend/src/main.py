"""Unified application entrypoint for the complete simulated payment ecosystem.

Runs FastAPI with:
- Simulated Core Banking APIs (SBI, HDFC, Axis, ICICI)
- Simulated NPCI UPI Switch & Central Mapper
- Simulated Multi-PSP routing (GPay, PhonePe)
- Simulated Card CNP 3DS & NetBanking portals
- PayKavach Fraud Interception Engine (Tier 0 -> Tier 1 -> Tier 2)
- FastMCP tool integrations
- Live trace stream & Observability SOC Observer
- Static frontend UI
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from ecosystem.api.server import router as ecosystem_router
from ecosystem.db import init_db
from ecosystem.scenarios.seed import init_and_seed

_ECOSYSTEM_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = _ECOSYSTEM_ROOT / "frontend" / "dist"
if not FRONTEND_DIR.exists():
    FRONTEND_DIR = _ECOSYSTEM_ROOT / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize DB and seed clean demo state on startup
    init_and_seed()
    yield


app = FastAPI(
    title="PayKavach Simulated Payment Ecosystem",
    description="End-to-End Payment Simulation with PayKavach Fraud Interception Engine",
    version="2.0.0",
    lifespan=lifespan,
)

# Browsers on the same origin (the unified deployment) and the Vite dev proxy need no CORS.
# Cross-origin callers must be listed in PAYKAVACH_CORS_ORIGINS (comma separated).
_DEFAULT_CORS_ORIGINS = "http://localhost:3000,http://localhost:5173,http://127.0.0.1:3000,http://127.0.0.1:5173"
CORS_ORIGINS = [
    o.strip() for o in os.environ.get("PAYKAVACH_CORS_ORIGINS", _DEFAULT_CORS_ORIGINS).split(",") if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ecosystem_router)


# ── Single-URL deployment (see Dockerfile) ──────────────────────────────────
# When PAYKAVACH_UNIFIED=1 the Guardian API is mounted at /guardian and the two
# React apps are served at /dashboard and /universe from this one process.
class SPAStaticFiles(StaticFiles):
    """StaticFiles that falls back to index.html so client-side routes survive a refresh."""

    async def get_response(self, path, scope):
        from starlette.exceptions import HTTPException as StarletteHTTPException

        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            if exc.status_code != 404:
                raise
            return await super().get_response("index.html", scope)


if os.environ.get("PAYKAVACH_UNIFIED") == "1":
    from guardian.main import app as guardian_app

    app.mount("/guardian", guardian_app, name="guardian")

    _STATIC_ROOT = Path(os.environ.get("PAYKAVACH_STATIC_DIR", "/app/static"))
    for _name in ("dashboard", "universe"):
        _dir = _STATIC_ROOT / _name
        if _dir.exists():
            app.add_api_route(f"/{_name}", lambda n=_name: RedirectResponse(url=f"/{n}/"), include_in_schema=False)
            app.mount(f"/{_name}", SPAStaticFiles(directory=str(_dir), html=True), name=_name)

    # Home page = the original 3D landing (apps/landing/static), served at "/".
    # The engine's product overview stays reachable at /about/.
    _LANDING_DIR = _STATIC_ROOT / "landing"
    if _LANDING_DIR.exists():
        @app.get("/about", include_in_schema=False)
        def _about() -> RedirectResponse:
            return RedirectResponse(url="/about/")

        @app.get("/about/", include_in_schema=False)
        def _about_index():
            from fastapi.responses import FileResponse

            return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/healthz", include_in_schema=False)
def healthz() -> dict:
    return {"status": "ok"}


# Mount the GPay-clone + SOC demo app at /main, and the marketing landing
# page at / -- both are plain static folders under frontend/.
APP_DIR = FRONTEND_DIR / "app"
if APP_DIR.exists():
    # StaticFiles only serves index.html for a request already ending in
    # "/" -- redirect the bare "/main" so the demo doesn't 404 there.
    @app.get("/main")
    def _redirect_to_main() -> RedirectResponse:
        return RedirectResponse(url="/main/")

    app.mount("/main", StaticFiles(directory=str(APP_DIR), html=True), name="app")

class LayeredStaticFiles(StaticFiles):
    """Serve the 3D landing first, then fall back to the engine overview's files (its /assets/*)."""

    def __init__(self, primary: Path, fallback: Path):
        super().__init__(directory=str(primary), html=True)
        self._fallback = StaticFiles(directory=str(fallback), html=False)

    async def get_response(self, path, scope):
        from starlette.exceptions import HTTPException as StarletteHTTPException

        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            if exc.status_code != 404:
                raise
            return await self._fallback.get_response(path, scope)


_LANDING = Path(os.environ.get("PAYKAVACH_STATIC_DIR", "/app/static")) / "landing"
if os.environ.get("PAYKAVACH_UNIFIED") == "1" and _LANDING.exists() and FRONTEND_DIR.exists():
    app.mount("/", LayeredStaticFiles(_LANDING, FRONTEND_DIR), name="frontend")
elif FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")

if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=True)
