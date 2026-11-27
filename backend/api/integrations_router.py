"""Integrations router — seed demo data endpoint."""
from __future__ import annotations

from fastapi import APIRouter, Depends

import db
from api.deps import get_current_user

router = APIRouter()


@router.post("/seed-demo")
def seed_demo(current_user: dict = Depends(get_current_user)):
    """Seed demo meetings and tasks for the current user (runs mock_analyze on sample transcripts)."""
    from scripts.seed_demo import seed_for_user
    n = seed_for_user(current_user["id"])
    return {"meetings_created": n}
