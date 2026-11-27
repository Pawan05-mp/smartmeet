"""Seed demo data — demo user + two analyzed sample meetings with varied task states.

Run:  python scripts/seed_demo.py   (creates user demo / demo1234)
"""
from __future__ import annotations

import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import analyze  # noqa: E402
import auth  # noqa: E402
import config  # noqa: E402
import db  # noqa: E402


def _serialize(analysis: dict) -> dict:
    return {
        **{k: analysis.get(k) for k in ("summary", "topics", "key_discussions", "decisions")},
        "mode": "mock",
        "follow_up_date": analysis["follow_up_date"].isoformat() if analysis.get("follow_up_date") else None,
        "action_items": [{**it, "due_date": it["due_date"].isoformat() if it.get("due_date") else None}
                         for it in analysis["action_items"]],
    }


def seed_for_user(user_id: int) -> int:
    db.init_db()
    today = date.today()
    specs = [
        ("team_standup.txt", "Weekly product sync", timedelta(days=1)),
        ("sprint_retro.txt", "Sprint retrospective", timedelta(days=4)),
    ]
    created = 0
    for fname, title, age in specs:
        path = config.BASE_DIR / "samples" / fname
        if not path.exists():
            continue
        transcript = path.read_text(encoding="utf-8")
        analysis = analyze.mock_analyze(transcript, today - age)
        items = analysis["action_items"]
        for i, it in enumerate(items):
            if i == 0:
                it["status"] = "Completed"
            elif i == 1:
                it["status"] = "In Progress"
                it["due_date"] = today - timedelta(days=2)  # overdue for the demo
            elif i == 2:
                it["due_date"] = today + timedelta(days=1)  # due tomorrow
            if i == 0:
                it["priority"] = it.get("priority") or "high"
        mid = db.create_meeting(user_id, title, fname, "transcript", "en", "demo seed",
                                transcript, _serialize(analysis), analysis.get("follow_up_date"))
        db.add_tasks(mid, user_id, items)
        with db.session_scope() as s:
            m = s.get(db.Meeting, mid)
            m.created_at = datetime.utcnow() - age
        created += 1
    return created


def ensure_demo_user():
    db.init_db()
    user = db.get_user_by_username("demo")
    if not user:
        ok, err = auth.register("demo", "demo1234", "demo@smartmeet.local")
        if not ok:
            import logging
            logging.getLogger("uvicorn").warning(f"Could not register demo user: {err}")
        user = db.get_user_by_username("demo")
    if user:
        try:
            if not db.list_meetings(user.id):
                n = seed_for_user(user.id)
                print(f"Seeded {n} demo meetings for user 'demo'.")
        except Exception as exc:
            import logging
            logging.getLogger("uvicorn").warning(f"Could not seed sample meetings: {exc}")
    return user


if __name__ == "__main__":
    u = ensure_demo_user()
    print(f"Demo account ready → username: demo · password: demo1234 (user id {u.id})")
