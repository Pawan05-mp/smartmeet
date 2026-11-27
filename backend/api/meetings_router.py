"""Meeting endpoints — upload, transcribe, analyse, list, detail, delete, exports."""
from __future__ import annotations

import io
from datetime import date
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel

import analyze
import config
import db
import integrations
import transcribe
from api.deps import get_current_user

router = APIRouter()


# ------------------------------------------------------------------ helpers
def _task_dict(t) -> dict:
    return {
        "id": t.id,
        "description": t.description,
        "owner": t.owner,
        "owner_confidence": t.owner_confidence,
        "due_date": t.due_date.isoformat() if t.due_date else None,
        "priority": t.priority,
        "status": t.status,
        "effective_status": t.effective_status,
        "evidence": t.evidence,
        "trello_card_id": t.trello_card_id,
        "trello_url": t.trello_url,
        "created_at": t.created_at.isoformat(),
    }


def _meeting_dict(m, tasks=None) -> dict:
    a = m.analysis
    out = {
        "id": m.id,
        "title": m.title,
        "source_filename": m.source_filename,
        "source_type": m.source_type,
        "language": m.language,
        "engine": m.engine,
        "transcript": m.transcript,
        "follow_up_date": m.follow_up_date.isoformat() if m.follow_up_date else None,
        "created_at": m.created_at.isoformat(),
        "analysis": {
            "summary": a.get("summary", ""),
            "topics": a.get("topics", []),
            "key_discussions": a.get("key_discussions", []),
            "decisions": a.get("decisions", []),
            "follow_up_date": a.get("follow_up_date"),
            "mode": a.get("mode", ""),
            "action_items": a.get("action_items", []),
        },
    }
    if tasks is not None:
        out["tasks"] = [_task_dict(t) for t in tasks]
    return out


# ------------------------------------------------------------------ POST /upload
class UploadResponse(BaseModel):
    transcript: str
    language: str
    engine: str
    model: str
    cached: bool
    source_type: str


@router.post("/upload", response_model=UploadResponse)
async def upload_meeting(
    file: UploadFile = File(...),
    language: str = Form("auto"),
    current_user: dict = Depends(get_current_user),
):
    """Accept an audio/video/text file, run transcription, return the transcript."""
    data = await file.read()
    try:
        transcribe.validate_upload(file.filename, len(data))
    except transcribe.TranscriptionError as e:
        raise HTTPException(status_code=422, detail=str(e))

    ext = Path(file.filename).suffix.lower()
    # Persist the upload temporarily so transcribe.py can process it
    dest_dir = config.UPLOAD_DIR / str(current_user["id"])
    dest_dir.mkdir(parents=True, exist_ok=True)
    import uuid, re
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", file.filename)[-80:]
    dest = dest_dir / f"{uuid.uuid4().hex[:8]}_{safe_name}"
    dest.write_bytes(data)

    if ext in config.TEXT_EXTS:
        try:
            text = transcribe.read_text_transcript(dest)
        except transcribe.TranscriptionError as e:
            raise HTTPException(status_code=422, detail=str(e))
        return UploadResponse(transcript=text, language=language, engine="uploaded transcript",
                              model="n/a", cached=False, source_type="transcript")

    try:
        result = transcribe.transcribe(dest, language if language != "auto" else None)
    except transcribe.EngineUnavailable as e:
        raise HTTPException(status_code=503, detail=str(e))
    except transcribe.TranscriptionError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Transcription failed: {e}")

    source_type = "video" if ext in config.VIDEO_EXTS else "audio"
    transcript_text = result.get("transcript") or result.get("text") or ""
    return UploadResponse(
        transcript=transcript_text,
        language=result.get("language", language),
        engine=result.get("engine", "whisper"),
        model=result.get("model", ""),
        cached=result.get("cached", False),
        source_type=source_type,
    )


# ------------------------------------------------------------------ POST /analyze
class AnalyzeRequest(BaseModel):
    transcript: str
    meeting_date: Optional[str] = None  # YYYY-MM-DD
    force_mock: bool = False


@router.post("/analyze")
def analyze_transcript(body: AnalyzeRequest, current_user: dict = Depends(get_current_user)):
    """Run AI analysis on a transcript text. Returns analysis JSON."""
    ref = None
    if body.meeting_date:
        try:
            ref = date.fromisoformat(body.meeting_date)
        except ValueError:
            raise HTTPException(status_code=422, detail="Invalid meeting_date format, expected YYYY-MM-DD.")
    try:
        result = analyze.analyze_transcript(body.transcript, ref, force_mock=body.force_mock)
    except analyze.AnalysisError as e:
        raise HTTPException(status_code=422, detail=str(e))
    # Serialize dates
    if result.get("follow_up_date"):
        result["follow_up_date"] = result["follow_up_date"].isoformat()
    for item in result.get("action_items", []):
        if item.get("due_date"):
            item["due_date"] = item["due_date"].isoformat()
    return result


# ------------------------------------------------------------------ POST /save
class ActionItemIn(BaseModel):
    task: str
    owner: str = ""
    owner_confidence: str = "low"
    due_date: Optional[str] = None
    priority: Optional[str] = None
    evidence: str = ""


class SaveMeetingRequest(BaseModel):
    title: str
    source_filename: str = ""
    source_type: str = "manual"
    language: str = "auto"
    engine: str = ""
    transcript: str
    analysis: dict
    follow_up_date: Optional[str] = None
    action_items: list[ActionItemIn]


@router.post("/save", status_code=201)
def save_meeting(body: SaveMeetingRequest, current_user: dict = Depends(get_current_user)):
    """Persist a meeting + confirmed action items to the database."""
    uid = current_user["id"]
    fu = date.fromisoformat(body.follow_up_date) if body.follow_up_date else None
    meeting_id = db.create_meeting(
        uid, body.title, body.source_filename, body.source_type,
        body.language, body.engine, body.transcript, body.analysis, fu,
    )
    items = []
    for it in body.action_items:
        due = date.fromisoformat(it.due_date) if it.due_date else None
        items.append({
            "task": it.task,
            "owner": it.owner,
            "owner_confidence": it.owner_confidence,
            "due_date": due,
            "priority": it.priority,
            "evidence": it.evidence,
        })
    db.add_tasks(meeting_id, uid, items)
    return {"meeting_id": meeting_id}


# ------------------------------------------------------------------ GET /
@router.get("")
@router.get("/")
def list_meetings(current_user: dict = Depends(get_current_user)):
    uid = current_user["id"]
    meetings = db.list_meetings(uid)
    task_list = db.list_tasks(uid)
    task_counts = {}
    for t in task_list:
        task_counts.setdefault(t.meeting_id, 0)
        task_counts[t.meeting_id] += 1
    return [
        {
            "id": m.id,
            "title": m.title,
            "source_filename": m.source_filename,
            "source_type": m.source_type,
            "language": m.language,
            "engine": m.engine,
            "follow_up_date": m.follow_up_date.isoformat() if m.follow_up_date else None,
            "created_at": m.created_at.isoformat(),
            "task_count": task_counts.get(m.id, 0),
            "summary": (m.analysis.get("summary") or "")[:200],
            "mode": m.analysis.get("mode", ""),
        }
        for m in meetings
    ]


# ------------------------------------------------------------------ GET /{id}
@router.get("/{meeting_id}")
def get_meeting(meeting_id: int, current_user: dict = Depends(get_current_user)):
    uid = current_user["id"]
    m = db.get_meeting(meeting_id, uid)
    if not m:
        raise HTTPException(status_code=404, detail="Meeting not found.")
    tasks = db.list_tasks(uid, meeting_id=meeting_id)
    return _meeting_dict(m, tasks)


# ------------------------------------------------------------------ DELETE /{id}
@router.delete("/{meeting_id}", status_code=204)
def delete_meeting(meeting_id: int, current_user: dict = Depends(get_current_user)):
    uid = current_user["id"]
    ok = db.delete_meeting(meeting_id, uid)
    if not ok:
        raise HTTPException(status_code=404, detail="Meeting not found.")


# ------------------------------------------------------------------ GET /{id}/minutes
@router.get("/{meeting_id}/minutes")
def download_minutes(meeting_id: int, current_user: dict = Depends(get_current_user)):
    uid = current_user["id"]
    m = db.get_meeting(meeting_id, uid)
    if not m:
        raise HTTPException(status_code=404, detail="Meeting not found.")
    tasks = db.list_tasks(uid, meeting_id=meeting_id)
    md = integrations.minutes_markdown(m, tasks)
    return Response(content=md, media_type="text/markdown",
                    headers={"Content-Disposition": f'attachment; filename="meeting_{meeting_id}_minutes.md"'})


# ------------------------------------------------------------------ GET /{id}/ics
@router.get("/{meeting_id}/ics")
def download_ics(meeting_id: int, current_user: dict = Depends(get_current_user)):
    uid = current_user["id"]
    m = db.get_meeting(meeting_id, uid)
    if not m:
        raise HTTPException(status_code=404, detail="Meeting not found.")
    tasks = db.list_tasks(uid, meeting_id=meeting_id)
    ics_bytes = integrations.build_ics(m.title, tasks, m.follow_up_date)
    return Response(content=ics_bytes, media_type="text/calendar",
                    headers={"Content-Disposition": f'attachment; filename="meeting_{meeting_id}_reminders.ics"'})


# ------------------------------------------------------------------ GET /engine-status
@router.get("/engine/status")
def engine_status(current_user: dict = Depends(get_current_user)):
    return {
        "transcription": transcribe.engine_status(),
        "analysis": analyze.analysis_status(),
    }


# ------------------------------------------------------------------ GET /sample
@router.get("/sample/{name}")
def get_sample(name: str, current_user: dict = Depends(get_current_user)):
    allowed = {"team_standup", "sprint_retro"}
    if name not in allowed:
        raise HTTPException(status_code=404, detail="Sample not found.")
    path = config.BASE_DIR / "samples" / f"{name}.txt"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Sample file not found on server.")
    return {"name": name, "transcript": path.read_text(encoding="utf-8")}
