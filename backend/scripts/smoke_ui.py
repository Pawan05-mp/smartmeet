"""Headless UI smoke test using Streamlit's AppTest — exercises every page + the wizard."""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))

from streamlit.testing.v1 import AppTest  # noqa: E402

PAGES = [":material/dashboard: Dashboard", ":material/upload_file: New Meeting", ":material/folder_open: Meetings", ":material/check_circle: Tasks", ":material/settings: Settings"]


def check(at, label):
    if at.exception:
        for e in at.exception:
            print(f"❌ {label}: {e.value}")
            print(e.stack_trace if hasattr(e, "stack_trace") else "")
        sys.exit(1)
    print(f"✅ {label}")


def main():
    at = AppTest.from_file(str(BASE / "app.py"), default_timeout=60)
    at.run()
    check(at, "auth screen renders")

    at.session_state["user"] = {"id": 1, "username": "demo", "email": "demo@smartmeet.local"}
    at.run()
    check(at, "dashboard (seeded data)")

    for page in PAGES[1:]:
        at.session_state["nav_target"] = page
        at.run()
        check(at, f"page {page}")

    # Wizard: paste-transcript path → analyze → review/confirm screen
    at.session_state["nav_target"] = ":material/upload_file: New Meeting"
    at.run()
    sample = (BASE / "samples" / "team_standup.txt").read_text(encoding="utf-8")
    at.session_state["wiz"] = {"stage": 2, "title": "Smoke test meeting", "transcript": sample,
                               "source_type": "manual", "engine": "smoke", "language": "auto",
                               "filename": ""}
    at.run()
    check(at, "wizard stage 2 (transcript review)")

    analyze_btn = next(b for b in at.button if "Analyze with AI" in b.label)
    analyze_btn.click()
    at.run()
    check(at, "wizard stage 3 (analysis + confirmation table)")
    assert at.session_state["wiz"]["stage"] == 3, "wizard did not advance to stage 3"
    analysis = at.session_state["wiz"]["analysis"]
    print(f"   → {len(analysis['action_items'])} action items, "
          f"{len(analysis['decisions'])} decisions, follow-up {analysis['follow_up_date']}")

    # Confirmation gate: ambiguous owners must block saving (spec 3.6)
    save_btn = next(b for b in at.button if "Save meeting" in b.label)
    ambiguous = [it for it in analysis["action_items"] if not it["owner"]]
    if ambiguous:
        assert save_btn.disabled, "save must be blocked while owners are unclear"
        print(f"   → gate OK: save blocked with {len(ambiguous)} unassigned item(s)")
        # Simulate the user assigning owners in the editable table
        for it in at.session_state["wiz"]["analysis"]["action_items"]:
            if not it["owner"]:
                it["owner"] = "Priya"
                it["owner_confidence"] = "high"
        at.run()
        check(at, "owners assigned by user")

    import db
    before = len(db.list_meetings(1))
    confirm = next(c for c in at.checkbox if "I confirm" in c.label)
    confirm.check()
    at.run()
    check(at, "confirmation checkbox")
    save_btn = next(b for b in at.button if "Save meeting" in b.label)
    assert not save_btn.disabled, "save button should be enabled after confirmation"
    save_btn.click()
    at.run()
    check(at, "save meeting & tasks")
    after = len(db.list_meetings(1))
    assert after == before + 1, f"meeting not saved ({before} → {after})"
    print(f"   → meeting saved ({before} → {after} meetings)")

    # Clean up smoke-test meeting
    meetings = db.list_meetings(1)
    db.delete_meeting(meetings[0].id, 1)
    print("🎉 All UI smoke tests passed.")


if __name__ == "__main__":
    main()
