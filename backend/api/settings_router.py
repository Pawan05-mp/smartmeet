"""Settings endpoints — read & save Trello/SMTP/Slack/AI config per user."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel

import analyze
import config
import db
import integrations
import transcribe
from api.deps import get_current_user

router = APIRouter()


# ------------------------------------------------------------------ GET /
@router.get("")
@router.get("/")
def get_settings(current_user: dict = Depends(get_current_user)):
    try:
        uid = current_user["id"]
        cfg = db.get_integration_config(uid)
        ai = analyze.analysis_status()
        eng = transcribe.engine_status()
        # Never return raw passwords/tokens in GET — mask them
        return {
            "ai": {
                "groq_key_configured": ai["groq_key"],
                "model": ai["model"],
                "mock_mode_default": ai["mock_default"],
            },
            "transcription": {
                "engine": eng["engine"],
                "model": eng["model"],
                "ffmpeg": eng["ffmpeg"],
                "whisper_model": config.WHISPER_MODEL,
            },
            "trello": {
                "key": cfg["trello_key"] or "",
                "token": "***" if cfg["trello_token"] else "",
                "list_id": cfg["trello_list_id"] or "",
                "configured": integrations.trello_configured(cfg),
            },
            "smtp": {
                "host": cfg["smtp_host"] or "",
                "port": cfg["smtp_port"],
                "user": cfg["smtp_user"] or "",
                "from_addr": cfg["smtp_from"] or "",
                "configured": integrations.smtp_configured(cfg),
            },
            "slack": {
                "webhook_configured": bool(cfg["slack_webhook"]),
                "configured": integrations.slack_configured(cfg),
            },
        }
    except Exception as exc:
        import traceback
        traceback.print_exc()
        return {
            "ai": {"groq_key_configured": False, "model": config.GROQ_MODEL, "mock_mode_default": True},
            "transcription": {"engine": "auto", "model": config.WHISPER_MODEL, "ffmpeg": True, "whisper_model": config.WHISPER_MODEL},
            "trello": {"key": "", "token": "", "list_id": "", "configured": False},
            "smtp": {"host": "", "port": 587, "user": "", "from_addr": "", "configured": False},
            "slack": {"webhook_configured": False, "configured": False},
        }


# ------------------------------------------------------------------ POST /trello
class TrelloSettings(BaseModel):
    key: str
    token: str
    list_id: str


@router.post("/trello")
def save_trello(body: TrelloSettings, current_user: dict = Depends(get_current_user)):
    db.save_integration_config(current_user["id"], trello_key=body.key,
                               trello_token=body.token, trello_list_id=body.list_id)
    return {"ok": True}


# ------------------------------------------------------------------ POST /trello/test
@router.post("/trello/test")
def test_trello(current_user: dict = Depends(get_current_user)):
    cfg = db.get_integration_config(current_user["id"])
    ok, msg = integrations.trello_test(cfg)
    return {"ok": ok, "message": msg}


# ------------------------------------------------------------------ GET /trello/lists
@router.get("/trello/lists")
def fetch_trello_lists(current_user: dict = Depends(get_current_user)):
    cfg = db.get_integration_config(current_user["id"])
    lists, err = integrations.trello_fetch_lists(cfg)
    if err:
        return {"lists": [], "error": err}
    return {"lists": lists}


# ------------------------------------------------------------------ POST /smtp
class SmtpSettings(BaseModel):
    host: str
    port: int = 587
    user: str = ""
    password: str = ""
    from_addr: str = ""


@router.post("/smtp")
def save_smtp(body: SmtpSettings, current_user: dict = Depends(get_current_user)):
    db.save_integration_config(current_user["id"], smtp_host=body.host, smtp_port=body.port,
                               smtp_user=body.user, smtp_password=body.password, smtp_from=body.from_addr)
    return {"ok": True}


# ------------------------------------------------------------------ POST /smtp/test
class SmtpTestRequest(BaseModel):
    to: str


@router.post("/smtp/test")
def test_smtp(body: SmtpTestRequest, current_user: dict = Depends(get_current_user)):
    cfg = db.get_integration_config(current_user["id"])
    ok, err = integrations.send_email(cfg, body.to, "[SMARTMEET] Test notification",
                                      "SMTP integration works!\n— SMARTMEET")
    return {"ok": ok, "error": err if not ok else ""}


# ------------------------------------------------------------------ POST /slack
class SlackSettings(BaseModel):
    webhook_url: str


@router.post("/slack")
def save_slack(body: SlackSettings, current_user: dict = Depends(get_current_user)):
    db.save_integration_config(current_user["id"], slack_webhook=body.webhook_url)
    return {"ok": True}


# ------------------------------------------------------------------ POST /slack/test
@router.post("/slack/test")
def test_slack(current_user: dict = Depends(get_current_user)):
    cfg = db.get_integration_config(current_user["id"])
    ok, err = integrations.send_slack(cfg, "SMARTMEET test message — Slack integration works!")
    return {"ok": ok, "error": err if not ok else ""}
