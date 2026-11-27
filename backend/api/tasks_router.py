"""Task CRUD endpoints — list, update, bulk Trello push, .ics, notifications."""
from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

import db
import integrations
from api.deps import get_current_user

router = APIRouter()


def _task_dict(t) -> dict:
    return {
        "id": t.id,
        "meeting_id": t.meeting_id,
        "description": t.description,
        "owner": t.owner,
        "owner_confidence": t.owner_confidence,
        "due_date": t.due_date.isoformat() if t.due_date else None,
        "priority": t.priority,
        "status": t.status,
        "effective_status": t.effective_status,
        "is_overdue": t.is_overdue,
        "evidence": t.evidence,
        "trello_card_id": t.trello_card_id,
        "trello_url": t.trello_url,
        "created_at": t.created_at.isoformat(),
        "updated_at": t.updated_at.isoformat(),
    }


# ------------------------------------------------------------------ GET /
@router.get("")
@router.get("/")
def list_tasks(
    meeting_id: Optional[int] = None,
    status: Optional[str] = None,
    owner: Optional[str] = None,
    current_user: dict = Depends(get_current_user),
):
    uid = current_user["id"]
    tasks = db.list_tasks(uid, meeting_id=meeting_id)
    if status:
        tasks = [t for t in tasks if t.effective_status == status]
    if owner:
        tasks = [t for t in tasks if owner.lower() in (t.owner or "").lower()]
    meeting_map = {m.id: m.title for m in db.list_meetings(uid)}
    return [{"meeting_title": meeting_map.get(t.meeting_id, ""), **_task_dict(t)} for t in tasks]


# ------------------------------------------------------------------ PATCH /{id}
class TaskUpdateRequest(BaseModel):
    description: Optional[str] = None
    owner: Optional[str] = None
    owner_confidence: Optional[str] = None
    due_date: Optional[str] = None   # YYYY-MM-DD or empty string to clear
    priority: Optional[str] = None
    status: Optional[str] = None


@router.patch("/{task_id}")
def update_task(task_id: int, body: TaskUpdateRequest, current_user: dict = Depends(get_current_user)):
    uid = current_user["id"]
    updates: dict = {}
    for field in ("description", "owner", "owner_confidence", "priority", "status"):
        v = getattr(body, field)
        if v is not None:
            updates[field] = v
    if body.due_date is not None:
        if body.due_date == "":
            updates["due_date"] = None
        else:
            try:
                updates["due_date"] = date.fromisoformat(body.due_date)
            except ValueError:
                raise HTTPException(status_code=422, detail=f"Invalid due_date: {body.due_date!r}")
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update.")
    ok = db.update_task(task_id, uid, **updates)
    if not ok:
        raise HTTPException(status_code=404, detail="Task not found.")
    tasks = db.list_tasks(uid)
    t = next((t for t in tasks if t.id == task_id), None)
    return _task_dict(t) if t else {"ok": True}


# ------------------------------------------------------------------ POST /trello-push
class TrelloPushRequest(BaseModel):
    task_ids: list[int]


@router.post("/trello-push")
def push_to_trello(body: TrelloPushRequest, current_user: dict = Depends(get_current_user)):
    uid = current_user["id"]
    cfg = db.get_integration_config(uid)
    if not integrations.trello_configured(cfg):
        raise HTTPException(status_code=400, detail="Trello is not configured. Add key/token/list ID in settings.")
    tasks = db.list_tasks(uid)
    meeting_map = {m.id: m.title for m in db.list_meetings(uid)}
    to_push = [t for t in tasks if t.id in body.task_ids and not t.trello_card_id]
    results = []
    for t in to_push:
        desc = (
            f"{t.description}\n\nOwner: {t.owner or 'Unassigned'}\n"
            f"Priority: {t.priority or '—'}\nFrom meeting: {meeting_map.get(t.meeting_id, '?')}\n"
            f"Evidence: {t.evidence or '—'}\n\nCreated by SMARTMEET"
        )
        ok, card_id, url, err = integrations.trello_create_card(cfg, t.description, desc, t.due_date)
        if ok:
            db.update_task(t.id, uid, trello_card_id=card_id, trello_url=url)
            results.append({"task_id": t.id, "ok": True, "url": url})
        else:
            results.append({"task_id": t.id, "ok": False, "error": err})
    return {"results": results}


# ------------------------------------------------------------------ POST /ics
@router.post("/ics")
def tasks_ics(body: TrelloPushRequest, current_user: dict = Depends(get_current_user)):
    uid = current_user["id"]
    all_tasks = db.list_tasks(uid)
    sel = [t for t in all_tasks if t.id in body.task_ids]
    ics_bytes = integrations.build_ics("Selected Tasks", sel, None)
    return Response(content=ics_bytes, media_type="text/calendar",
                    headers={"Content-Disposition": 'attachment; filename="selected_tasks.ics"'})


# ------------------------------------------------------------------ POST /notify
class NotifyRequest(BaseModel):
    task_ids: list[int]
    channel: str          # "slack" | "email"
    recipient: str = ""   # required for email


@router.post("/notify")
def notify_tasks(body: NotifyRequest, current_user: dict = Depends(get_current_user)):
    uid = current_user["id"]
    cfg = db.get_integration_config(uid)
    all_tasks = db.list_tasks(uid)
    sel = [t for t in all_tasks if t.id in body.task_ids]
    meeting_map = {m.id: m.title for m in db.list_meetings(uid)}
    results = []
    for t in sel:
        text = integrations.task_notification_text(t, meeting_map.get(t.meeting_id, "?"))
        if body.channel == "slack":
            ok, err = integrations.send_slack(cfg, text)
        elif body.channel == "email":
            if "@" not in body.recipient:
                raise HTTPException(status_code=422, detail="Valid recipient email required.")
            ok, err = integrations.send_email(cfg, body.recipient,
                                               f"[SMARTMEET] Task assigned: {t.description[:60]}", text)
        else:
            raise HTTPException(status_code=422, detail="channel must be 'slack' or 'email'")
        results.append({"task_id": t.id, "ok": ok, "error": err if not ok else ""})
    return {"results": results}


# ------------------------------------------------------------------ POST /overdue-reminders
@router.post("/overdue-reminders")
def send_overdue_reminders(
    channel: str,
    recipient: str = "",
    current_user: dict = Depends(get_current_user),
):
    uid = current_user["id"]
    cfg = db.get_integration_config(uid)
    tasks = [t for t in db.list_tasks(uid) if t.is_overdue]
    if not tasks:
        return {"sent": False, "message": "No overdue tasks."}
    text = integrations.overdue_reminder_text(tasks)
    if channel == "slack":
        ok, err = integrations.send_slack(cfg, text)
    elif channel == "email":
        if "@" not in recipient:
            raise HTTPException(status_code=422, detail="Valid recipient email required.")
        ok, err = integrations.send_email(cfg, recipient, "[SMARTMEET] Overdue task follow-up", text)
    else:
        raise HTTPException(status_code=422, detail="channel must be 'slack' or 'email'")
    if not ok:
        raise HTTPException(status_code=502, detail=err)
    return {"sent": True, "count": len(tasks)}
