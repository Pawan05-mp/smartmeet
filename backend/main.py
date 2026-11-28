"""SMARTMEET FastAPI backend entrypoint.

Run locally:
    uvicorn main:app --reload --port 8000

Endpoints are mounted under /api/* and root /* for seamless reverse proxying.
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import db
from api import auth_router, dashboard_router, integrations_router, meetings_router, settings_router, tasks_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialise the SQLite database on startup and ensure demo data exists."""
    import logging
    import traceback
    _log = logging.getLogger("uvicorn")
    db.init_db()
    try:
        from scripts.seed_demo import ensure_demo_user
        user = ensure_demo_user()
        if user:
            _log.info(f"Demo workspace ready (user id={user.id})")
        else:
            _log.warning("ensure_demo_user returned None — demo account may be missing")
    except Exception as exc:
        _log.warning(
            f"Could not auto-seed demo user: {exc}\n"
            + traceback.format_exc()
        )
    yield


app = FastAPI(
    title="SMARTMEET API",
    description="Autonomous Meeting-to-Action-Items Agent — REST backend.",
    version="2.0.0",
    lifespan=lifespan,
)

# ---------------------------------------------------------------------------
# CORS — allow the Netlify frontend (and local dev) to call this API.
# ---------------------------------------------------------------------------
_raw_origins = os.getenv("ALLOWED_ORIGINS", "*")
allowed_origins = [o.strip() for o in _raw_origins.replace(",", " ").split() if o.strip()]
if not allowed_origins or "*" in allowed_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=r"^https?://.*",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
else:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

# ---------------------------------------------------------------------------
# Routers — mounted with /api prefix AND without /api prefix for complete resilience
# ---------------------------------------------------------------------------
for prefix in ("/api", ""):
    app.include_router(auth_router.router, prefix=f"{prefix}/auth", tags=["auth"])
    app.include_router(dashboard_router.router, prefix=f"{prefix}/dashboard", tags=["dashboard"])
    app.include_router(meetings_router.router, prefix=f"{prefix}/meetings", tags=["meetings"])
    app.include_router(tasks_router.router, prefix=f"{prefix}/tasks", tags=["tasks"])
    app.include_router(settings_router.router, prefix=f"{prefix}/settings", tags=["settings"])
    app.include_router(integrations_router.router, prefix=f"{prefix}/integrations", tags=["integrations"])


@app.get("/health", tags=["health"])
@app.get("/api/health", tags=["health"])
def health():
    return {"status": "ok"}
