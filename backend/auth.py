"""SMARTMEET authentication — bcrypt password hashing + Streamlit session management."""
from __future__ import annotations

import re
from typing import Optional

import bcrypt
import streamlit as st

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
    user = db.get_user_by_username(username.strip().lower())
    if user and verify_password(password, user.password_hash):
        return {"id": user.id, "username": user.username, "email": user.email}
    return None


def current_user() -> Optional[dict]:
    return st.session_state.get("user")


def logout() -> None:
    for key in ("user", "wiz", "nav"):
        st.session_state.pop(key, None)


def auth_screen() -> None:
    """Login / register screen. Sets st.session_state.user on success."""
    _, col, _ = st.columns([1, 1.4, 1])
    with col:
        st.markdown(
            "<h1 class='sm-brand' style='text-align:center;margin-bottom:0;font-size:2.6rem;"
            "font-weight:800;letter-spacing:-0.03em'>SMARTMEET</h1>"
            "<p style='text-align:center;color:#64748b;letter-spacing:0.02em'>"
            "Autonomous Meeting-to-Action-Items Agent</p>",
            unsafe_allow_html=True,
        )
        tab_login, tab_register = st.tabs([":material/lock: Login", ":material/edit_note: Register"])

        with tab_login:
            with st.form("login_form"):
                username = st.text_input("Username")
                password = st.text_input("Password", type="password")
                if st.form_submit_button("Login", width="stretch", type="primary"):
                    user = authenticate(username, password)
                    if user:
                        st.session_state.user = user
                        st.rerun()
                    else:
                        st.error("Invalid username or password.")
            if db.get_user_by_username("demo"):
                st.info(":material/lightbulb: Try the demo account — username: **demo** · password: **demo1234**", icon=":material/lightbulb:")

        with tab_register:
            with st.form("register_form"):
                username = st.text_input("Choose a username")
                email = st.text_input("Email (optional)")
                password = st.text_input("Password (min 6 chars)", type="password")
                password2 = st.text_input("Confirm password", type="password")
                if st.form_submit_button("Create account", width="stretch", type="primary"):
                    if password != password2:
                        st.error("Passwords do not match.")
                    else:
                        ok, err = register(username, password, email)
                        if ok:
                            st.session_state.user = authenticate(username, password)
                            st.rerun()
                        else:
                            st.error(err)
