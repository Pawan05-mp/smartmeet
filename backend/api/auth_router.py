"""Authentication endpoints — register, login (JWT), me."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr, Field

import auth as auth_core
from api.deps import ACCESS_TOKEN_EXPIRE_MINUTES, create_access_token, get_current_user
from datetime import timedelta

router = APIRouter()


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=30)
    password: str = Field(..., min_length=6)
    email: str = ""


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: Optional[UserResponse] = None


class LoginJsonRequest(BaseModel):
    username: str
    password: str


class UserResponse(BaseModel):
    id: int
    username: str
    email: Optional[str] = ""


@router.post("/register", response_model=UserResponse, status_code=201)
def register(body: RegisterRequest):
    try:
        ok, err = auth_core.register(body.username, body.password, body.email)
        if not ok:
            raise HTTPException(status_code=400, detail=err)
        user = auth_core.authenticate(body.username, body.password)
        if not user:
            db_user = db.get_user_by_username(body.username.strip().lower())
            if db_user:
                user = {"id": db_user.id, "username": db_user.username, "email": db_user.email or ""}
            else:
                raise HTTPException(status_code=500, detail="User registered but could not authenticate.")
        return {
            "id": user["id"],
            "username": user["username"],
            "email": user.get("email") or "",
        }
    except HTTPException:
        raise
    except Exception as exc:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Registration error: {exc}")


@router.post("/token", response_model=TokenResponse)
def login(form_data: OAuth2PasswordRequestForm = Depends()):
    """OAuth2 password flow — returns a JWT bearer token."""
    try:
        user = auth_core.authenticate(form_data.username, form_data.password)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect username or password",
                headers={"WWW-Authenticate": "Bearer"},
            )
        token = create_access_token(
            {"sub": str(user["id"])},
            expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
        )
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": {
                "id": user["id"],
                "username": user["username"],
                "email": user.get("email") or "",
            },
        }
    except HTTPException:
        raise
    except Exception as exc:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Login error: {exc}")


@router.post("/login", response_model=TokenResponse)
def login_json(body: LoginJsonRequest):
    """JSON login endpoint for web clients."""
    try:
        user = auth_core.authenticate(body.username, body.password)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect username or password",
                headers={"WWW-Authenticate": "Bearer"},
            )
        token = create_access_token(
            {"sub": str(user["id"])},
            expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
        )
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": {
                "id": user["id"],
                "username": user["username"],
                "email": user.get("email") or "",
            },
        }
    except HTTPException:
        raise
    except Exception as exc:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Login error: {exc}")


@router.get("/me", response_model=UserResponse)
def me(current_user: dict = Depends(get_current_user)):
    return current_user
