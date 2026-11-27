"""Core unit tests (no network, no Streamlit runtime). Run: python -m pytest tests/ -q"""
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config

# Isolate tests from the real database BEFORE importing db.
_TMP = tempfile.mkdtemp(prefix="smartmeet_test_")
config.DB_PATH = Path(_TMP) / "test.db"

import analyze  # noqa: E402
import auth  # noqa: E402
import db  # noqa: E402
import integrations  # noqa: E402

REF = date(2026, 11, 18)
SAMPLE = (config.BASE_DIR / "samples" / "team_standup.txt").read_text(encoding="utf-8")


class TestAuth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()

    def test_register_login(self):
        ok, err = auth.register("alice", "secret123", "a@x.com")
        self.assertTrue(ok, err)
        user = auth.authenticate("alice", "secret123")
        self.assertIsNotNone(user)
        self.assertEqual(user["username"], "alice")

    def test_wrong_password(self):
        auth.register("bob", "secret123")
        self.assertIsNone(auth.authenticate("bob", "wrong"))

    def test_duplicate_and_validation(self):
        auth.register("carol", "secret123")
        ok, _ = auth.register("carol", "other123")
        self.assertFalse(ok)
        ok, _ = auth.register("x", "secret123")
        self.assertFalse(ok)
        ok, _ = auth.register("dave", "123")
        self.assertFalse(ok)

    def test_password_is_hashed(self):
        auth.register("erin", "secret123")
        u = db.get_user_by_username("erin")
        self.assertNotIn("secret123", u.password_hash)
        self.assertTrue(u.password_hash.startswith("$2"))


class TestDB(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()
        cls.uid, _ = db.create_user("dbuser", auth.hash_password("secret123"))

    def test_meeting_tasks_crud_and_overdue(self):
        mid = db.create_meeting(self.uid, "Test meeting", "t.txt", "transcript", "en",
                                "test", "hello world", {"summary": "s"}, None)
        db.add_tasks(mid, self.uid, [
            {"task": "Overdue thing", "owner": "A", "due_date": date.today() - timedelta(days=3)},
            {"task": "Done thing", "owner": "B", "due_date": date.today() - timedelta(days=3),
             "status": "Completed"},
            {"task": "Future thing", "owner": "C", "due_date": date.today() + timedelta(days=2)},
            {"task": "No deadline", "owner": ""},
        ])
        tasks = db.list_tasks(self.uid, meeting_id=mid)
        self.assertEqual(len(tasks), 4)
        by_desc = {t.description: t for t in tasks}
        self.assertEqual(by_desc["Overdue thing"].effective_status, "Overdue")
        self.assertEqual(by_desc["Done thing"].effective_status, "Completed")
        self.assertEqual(by_desc["Future thing"].effective_status, "Pending")
        self.assertEqual(by_desc["No deadline"].effective_status, "Pending")

        db.update_task(by_desc["Overdue thing"].id, self.uid, status="Completed")
        refreshed = db.list_tasks(self.uid, meeting_id=mid)
        self.assertFalse(any(t.is_overdue for t in refreshed))

        counts = db.task_counts(self.uid)
        self.assertEqual(counts["Overdue"], 0)
        self.assertGreaterEqual(counts["Completed"], 2)

        self.assertTrue(db.delete_meeting(mid, self.uid))
        self.assertEqual(db.list_tasks(self.uid, meeting_id=mid), [])  # cascade

    def test_user_isolation(self):
        other, _ = db.create_user("other", auth.hash_password("secret123"))
        mid = db.create_meeting(self.uid, "Private", "", "manual", "en", "", "text", {}, None)
        self.assertIsNone(db.get_meeting(mid, other))
        self.assertEqual(db.list_meetings(other), [])
        db.delete_meeting(mid, self.uid)


class TestMockAnalysis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = analyze.mock_analyze(SAMPLE, REF)

    def test_action_items_extracted(self):
        self.assertGreaterEqual(len(self.result["action_items"]), 7)

    def test_decisions_extracted(self):
        self.assertGreaterEqual(len(self.result["decisions"]), 3)
        self.assertTrue(any("phased rollout" in d.lower() for d in self.result["decisions"]))

    def test_owners(self):
        owners = {it["owner"] for it in self.result["action_items"] if it["owner"]}
        self.assertTrue({"Arjun", "Sarah", "Mike"}.issubset(owners))

    def test_ambiguous_owner_left_null(self):
        self.assertTrue(any(it["owner"] is None for it in self.result["action_items"]))

    def test_deadlines(self):
        dues = {it["due_date"] for it in self.result["action_items"] if it["due_date"]}
        self.assertIn(REF + timedelta(days=1), dues)          # "by tomorrow"
        self.assertIn(date(2026, 11, 24), dues)               # "by November 24"
        self.assertIn(date(2026, 11, 30), dues)               # "end of the month"

    def test_follow_up_date(self):
        self.assertEqual(self.result["follow_up_date"], date(2026, 11, 25))

    def test_summary_and_topics(self):
        self.assertTrue(self.result["summary"])
        self.assertTrue(self.result["topics"])


class TestDateParsing(unittest.TestCase):
    def test_iso(self):
        self.assertEqual(analyze._parse_date("2026-11-25", REF), date(2026, 11, 25))

    def test_nulls(self):
        for v in (None, "", "null", "TBD", "unknown"):
            self.assertIsNone(analyze._parse_date(v, REF))

    def test_garbage(self):
        self.assertIsNone(analyze._parse_date("the launch", REF))

    def test_natural_language(self):
        self.assertEqual(analyze._parse_date("November 24", REF), date(2026, 11, 24))


class TestIntegrations(unittest.TestCase):
    def _task(self, **kw):
        base = dict(id=1, description="Send the report", owner="Priya",
                    due_date=date(2026, 11, 20), priority="high", status="Pending")
        base.update(kw)
        t = SimpleNamespace(**base)
        t.effective_status = "Pending"
        return t

    def test_ics_build(self):
        tasks = [self._task(), self._task(id=2, due_date=None)]
        data = integrations.build_ics("Weekly sync", tasks, date(2026, 11, 25))
        self.assertIn(b"BEGIN:VCALENDAR", data)
        self.assertEqual(data.count(b"BEGIN:VEVENT"), 2)  # 1 dated task + follow-up
        self.assertEqual(data.count(b"BEGIN:VALARM"), 2)

    def test_minutes_markdown(self):
        db.init_db()
        uid, _ = db.create_user("minutesuser", auth.hash_password("secret123"))
        mid = db.create_meeting(uid, "Minutes meeting", "m.txt", "transcript", "en", "test",
                                "transcript", {"summary": "A summary.", "decisions": ["Go with X"],
                                                "topics": ["Launch"]}, date(2026, 11, 25))
        db.add_tasks(mid, uid, [{"task": "Do the thing", "owner": "Priya",
                                 "due_date": date(2026, 11, 20)}])
        m = db.get_meeting(mid, uid)
        md = integrations.minutes_markdown(m, db.list_tasks(uid, meeting_id=mid))
        self.assertIn("# 📝 Meeting Minutes — Minutes meeting", md)
        self.assertIn("| 1 | Do the thing | Priya | 2026-11-20 |", md)
        self.assertIn("Go with X", md)

    def test_notification_text(self):
        text = integrations.task_notification_text(self._task(), "Weekly sync")
        self.assertIn("Send the report", text)
        self.assertIn("Priya", text)
        self.assertIn("2026-11-20", text)

    def test_trello_not_configured(self):
        ok, _, _, err = integrations.trello_create_card({}, "name", "desc", None)
        self.assertFalse(ok)
        self.assertIn("not configured", err)


if __name__ == "__main__":
    unittest.main(verbosity=2)
