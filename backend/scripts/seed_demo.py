"""Seed demo data — demo user + two analyzed sample meetings with varied task states.

Run:  python scripts/seed_demo.py   (creates user demo / demo1234)
"""
from __future__ import annotations

import logging
import sys
import traceback
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import analyze  # noqa: E402
import auth  # noqa: E402
import config  # noqa: E402
import db  # noqa: E402

_log = logging.getLogger("uvicorn")


def _serialize(analysis: dict) -> dict:
    return {
        **{k: analysis.get(k) for k in ("summary", "topics", "key_discussions", "decisions")},
        "mode": "mock",
        "follow_up_date": analysis["follow_up_date"].isoformat() if analysis.get("follow_up_date") else None,
        "action_items": [{**it, "due_date": it["due_date"].isoformat() if it.get("due_date") else None}
                         for it in analysis["action_items"]],
    }


def seed_for_user(user_id: int) -> int:
    """Create two sample meetings for *user_id*. Returns the number actually inserted."""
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
            _log.warning(f"[seed] Sample file not found: {path} — skipping {fname}")
            continue
        try:
            transcript = path.read_text(encoding="utf-8")
            analysis = analyze.mock_analyze(transcript, today - age)
            items = analysis["action_items"]
            for i, it in enumerate(items):
                if i == 0:
                    it["status"] = "Completed"
                elif i == 1:
                    it["status"] = "In Progress"
                    it["due_date"] = today - timedelta(days=2)   # overdue for the demo
                elif i == 2:
                    it["due_date"] = today + timedelta(days=1)   # due tomorrow
                if i == 0:
                    it["priority"] = it.get("priority") or "high"
            mid = db.create_meeting(
                user_id, title, fname, "transcript", "en", "demo seed",
                transcript, _serialize(analysis), analysis.get("follow_up_date"),
            )
            db.add_tasks(mid, user_id, items)
            with db.session_scope() as s:
                m = s.get(db.Meeting, mid)
                if m:
                    m.created_at = datetime.utcnow() - age
            created += 1
            _log.info(f"[seed] Created sample meeting '{title}' (id={mid})")
        except Exception:
            _log.warning(f"[seed] Failed to seed '{fname}':\n" + traceback.format_exc())
    return created


def ensure_demo_user():
    """Idempotent: create/find the demo user and seed sample meetings if none exist."""
    db.init_db()

    # --- find or register the workspace/demo user ---
    user = db.get_user_by_username("demo")
    if not user:
        ok, err = auth.register("demo", "demo1234", "demo@smartmeet.local")
        if not ok:
            _log.warning(f"[seed] Could not register demo user: {err}")
        else:
            _log.info("[seed] Registered demo user (username=demo)")
        user = db.get_user_by_username("demo")

    if not user:
        _log.warning("[seed] Demo user still not found after registration attempt — giving up")
        return None

    # --- seed sample meetings only when the DB is empty ---
    try:
        existing = db.list_meetings(user.id)
        if existing:
            _log.info(f"[seed] Demo user already has {len(existing)} meeting(s) — skipping seed")
        else:
            n = seed_for_user(user.id)
            _log.info(f"[seed] Seeded {n} demo meeting(s) for user '{user.username}' (id={user.id})")
    except Exception:
        _log.warning("[seed] Error while seeding demo meetings:\n" + traceback.format_exc())

    return user


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    u = ensure_demo_user()
    if u:
        print(f"Demo account ready → username: demo · password: demo1234 (user id {u.id})")
    else:
        print("ERROR: could not create/find demo user — check logs above")
