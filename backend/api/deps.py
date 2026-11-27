"""Shared FastAPI dependencies — JWT authentication, current-user injection."""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt

import db

SECRET_KEY = os.getenv("SECRET_KEY", "CHANGE_ME_IN_PRODUCTION")
ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "10080"))  # 7 days

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token", auto_error=False)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode["exp"] = int(expire.timestamp())
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def get_or_create_default_user() -> dict:
    """Ensure a default workspace user exists and return their dict."""
    db.init_db()
    user = db.get_user(1)
    if not user:
        user = db.get_user_by_username("admin")
    if not user:
        import auth as auth_core
        auth_core.register("admin", "admin123", "admin@smartmeet.local")
        user = db.get_user_by_username("admin")
    if not user:
        # Ultimate fallback
        return {"id": 1, "username": "admin", "email": "admin@smartmeet.local"}
    return {"id": user.id, "username": user.username, "email": user.email or ""}


def get_current_user(token: Optional[str] = Depends(oauth2_scheme)) -> dict:
    """Return authenticated user or fallback to default workspace user without requiring login."""
    if token and token not in ("workspace-token", "auto", "null", "undefined"):
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
            user_id: Optional[str | int] = payload.get("sub")
            if user_id is not None:
                user = db.get_user(int(user_id))
                if user is not None:
                    return {"id": user.id, "username": user.username, "email": user.email or ""}
        except Exception:
            pass

    return get_or_create_default_user()
