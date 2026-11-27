"""SMARTMEET authentication — bcrypt password hashing & verification."""
from __future__ import annotations

import re
from typing import Optional

import bcrypt

import db


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def register(username: str, password: str, email: str = "") -> tuple[bool, str]:
    username = username.strip().lower()
    if not re.fullmatch(r"[a-z0-9_]{3,30}", username):
        return False, "Username must be 3–30 characters (letters, numbers, underscore)."
    if len(password) < 6:
        return False, "Password must be at least 6 characters."
    user_id, err = db.create_user(username, hash_password(password), email.strip())
    if user_id is None:
        return False, err
    return True, ""


def authenticate(username: str, password: str) -> Optional[dict]:
    try:
        user = db.get_user_by_username(username.strip().lower())
        if user and verify_password(password, user.password_hash):
            return {"id": user.id, "username": user.username, "email": user.email or ""}
    except Exception as e:
        import logging
        logging.getLogger("uvicorn").error(f"Authentication exception: {e}")
    return None
