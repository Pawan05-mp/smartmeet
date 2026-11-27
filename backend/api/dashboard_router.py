"""Dashboard metrics endpoint."""
from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends
from pydantic import BaseModel

import db
from api.deps import get_current_user

router = APIRouter()


class DashboardResponse(BaseModel):
    meetings_count: int
    task_counts: dict
    upcoming_deadlines: list
    overdue_tasks: list
    recent_meetings: list


@router.get("", response_model=DashboardResponse)
@router.get("/", response_model=DashboardResponse)
def dashboard(current_user: dict = Depends(get_current_user)):
    try:
        uid = current_user["id"]
        meeting_list = db.list_meetings(uid)
        task_list = db.list_tasks(uid)
        counts = db.task_counts(uid)

        today = date.today()
        meeting_map = {m.id: m.title for m in meeting_list}

        upcoming = sorted(
            [t for t in task_list
             if t.due_date and t.status != "Completed" and today <= t.due_date <= today + timedelta(days=7)],
            key=lambda t: t.due_date,
        )
        overdue = [t for t in task_list if t.is_overdue]

        def _task_dict(t):
            return {
                "id": t.id,
                "description": t.description,
                "owner": t.owner or "",
                "due_date": t.due_date.isoformat() if t.due_date else None,
                "priority": t.priority or "",
                "status": t.status,
                "effective_status": t.effective_status,
                "meeting_title": meeting_map.get(t.meeting_id, ""),
                "meeting_id": t.meeting_id,
            }

        def _meeting_dict(m):
            a = m.analysis
            return {
                "id": m.id,
                "title": m.title,
                "created_at": m.created_at.isoformat(),
                "source_type": m.source_type,
                "task_count": sum(1 for t in task_list if t.meeting_id == m.id),
                "summary_excerpt": (a.get("summary") or "")[:160],
            }

        return DashboardResponse(
            meetings_count=len(meeting_list),
            task_counts=counts,
            upcoming_deadlines=[_task_dict(t) for t in upcoming],
            overdue_tasks=[_task_dict(t) for t in overdue],
            recent_meetings=[_meeting_dict(m) for m in meeting_list[:5]],
        )
    except Exception as exc:
        import traceback
        traceback.print_exc()
        return DashboardResponse(
            meetings_count=0,
            task_counts={"Pending": 0, "In Progress": 0, "Completed": 0, "Overdue": 0, "Total": 0},
            upcoming_deadlines=[],
            overdue_tasks=[],
            recent_meetings=[],
        )
