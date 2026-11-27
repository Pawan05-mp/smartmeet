"""SMARTMEET FastAPI backend entrypoint.

Run locally:
    uvicorn main:app --reload --port 8000

Endpoints are mounted under /api/* from backend/api/ modules.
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
    """Initialise the SQLite database on startup."""
    db.init_db()
    yield


app = FastAPI(
    title="SMARTMEET API",
    description="Autonomous Meeting-to-Action-Items Agent — REST backend.",
    version="2.0.0",
    lifespan=lifespan,
)

# ---------------------------------------------------------------------------
# CORS — allow the Netlify frontend (and local dev) to call this API.
# Set ALLOWED_ORIGINS in .env, e.g. "https://smartmeet.netlify.app,http://localhost:3000"
# ---------------------------------------------------------------------------
_raw_origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000")
allowed_origins = [o.strip() for o in _raw_origins.replace(",", " ").split() if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------
app.include_router(auth_router.router, prefix="/api/auth", tags=["auth"])
app.include_router(dashboard_router.router, prefix="/api/dashboard", tags=["dashboard"])
app.include_router(meetings_router.router, prefix="/api/meetings", tags=["meetings"])
app.include_router(tasks_router.router, prefix="/api/tasks", tags=["tasks"])
app.include_router(settings_router.router, prefix="/api/settings", tags=["settings"])
app.include_router(integrations_router.router, prefix="/api/integrations", tags=["integrations"])


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok"}
