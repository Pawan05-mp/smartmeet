"""SMARTMEET external integration layer — Trello, calendar (.ics), SMTP email, Slack.

Google Calendar: prototype uses .ics export (imports into Google Calendar in 2 clicks)
instead of full OAuth, which is deferred to v2.
"""
from __future__ import annotations

import smtplib
from datetime import date, timedelta
from email.message import EmailMessage
from typing import Optional

import requests

import config

TRELLO_API = "https://api.trello.com/1"


# ---------------------------------------------------------------- Trello
def trello_configured(cfg: dict) -> bool:
    return bool(cfg.get("trello_key") and cfg.get("trello_token") and cfg.get("trello_list_id"))


def trello_test(cfg: dict) -> tuple[bool, str]:
    if not (cfg.get("trello_key") and cfg.get("trello_token")):
        return False, "Trello key/token not configured."
    try:
        r = requests.get(f"{TRELLO_API}/members/me",
                         params={"key": cfg["trello_key"], "token": cfg["trello_token"]}, timeout=15)
        if r.status_code == 200:
            return True, f"Connected as @{r.json().get('username', '?')}"
        return False, f"Trello auth failed ({r.status_code}): {r.text[:150]}"
    except requests.RequestException as e:
        return False, f"Network error: {e}"


def trello_fetch_lists(cfg: dict) -> tuple[list[dict], str]:
    """Return [{board, list, id}] across the user's open boards."""
    try:
        r = requests.get(f"{TRELLO_API}/members/me/boards",
                         params={"key": cfg["trello_key"], "token": cfg["trello_token"],
                                 "filter": "open", "fields": "name",
                                 "lists": "open", "list_fields": "name"}, timeout=20)
        if r.status_code != 200:
            return [], f"Trello API error ({r.status_code}): {r.text[:150]}"
        out = []
        for board in r.json():
            for lst in board.get("lists", []):
                out.append({"board": board["name"], "list": lst["name"], "id": lst["id"]})
        return out, ""
    except requests.RequestException as e:
        return [], f"Network error: {e}"


def trello_create_card(cfg: dict, name: str, desc: str, due: Optional[date]) -> tuple[bool, str, str, str]:
    """Returns (ok, card_id, card_url, error)."""
    if not trello_configured(cfg):
        return False, "", "", "Trello is not configured (Settings → Trello)."
    params = {"key": cfg["trello_key"], "token": cfg["trello_token"],
              "idList": cfg["trello_list_id"], "name": name[:250], "desc": desc[:8000]}
    if due:
        params["due"] = f"{due.isoformat()}T17:00:00.000Z"
    try:
        r = requests.post(f"{TRELLO_API}/cards", params=params, timeout=20)
        if r.status_code == 200:
            card = r.json()
            return True, card.get("id", ""), card.get("shortUrl", ""), ""
        return False, "", "", f"Trello API error ({r.status_code}): {r.text[:200]}"
    except requests.RequestException as e:
        return False, "", "", f"Network error: {e}"


# ---------------------------------------------------------------- Calendar (.ics)
def build_ics(meeting_title: str, tasks: list, follow_up_date: Optional[date]) -> bytes:
    """All-day VEVENTs for task deadlines + follow-up, each with a 1-day reminder alarm."""
    from icalendar import Alarm, Calendar, Event

    cal = Calendar()
    cal.add("prodid", "-//SMARTMEET//Meeting Actions//EN")
    cal.add("version", "2.0")
    cal.add("x-wr-calname", f"SMARTMEET: {meeting_title[:60]}")

    def add_event(summary: str, day: date, uid: str, description: str):
        ev = Event()
        ev.add("summary", summary[:200])
        ev.add("dtstart", day)
        ev.add("dtend", day + timedelta(days=1))
        ev.add("uid", uid)
        ev.add("description", description)
        alarm = Alarm()
        alarm.add("action", "DISPLAY")
        alarm.add("trigger", timedelta(days=-1))
        alarm.add("description", f"Reminder: {summary[:150]}")
        ev.add_component(alarm)
        cal.add_component(ev)

    for t in tasks:
        if t.due_date:
            add_event(f"[Due] {t.description[:120]} — {t.owner or 'Unassigned'}",
                      t.due_date, f"smartmeet-task-{t.id}@smartmeet",
                      f"Owner: {t.owner or 'Unassigned'}\nPriority: {t.priority or '—'}\n"
                      f"Status: {t.effective_status}\nFrom meeting: {meeting_title}")
    if follow_up_date:
        add_event(f"[Follow-up] {meeting_title}", follow_up_date,
                  f"smartmeet-followup-{meeting_title[:30]}-{follow_up_date}@smartmeet",
                  f"Meeting follow-up scheduled during: {meeting_title}")
    return cal.to_ical()


# ---------------------------------------------------------------- Email (SMTP)
def smtp_configured(cfg: dict) -> bool:
    return bool(cfg.get("smtp_host") and cfg.get("smtp_from"))


def send_email(cfg: dict, to: str, subject: str, body: str) -> tuple[bool, str]:
    if not smtp_configured(cfg):
        return False, "SMTP is not configured (Settings → Email)."
    msg = EmailMessage()
    msg["From"] = cfg["smtp_from"]
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    try:
        port = int(cfg.get("smtp_port") or 587)
        if port == 465:
            server = smtplib.SMTP_SSL(cfg["smtp_host"], port, timeout=20)
        else:
            server = smtplib.SMTP(cfg["smtp_host"], port, timeout=20)
            server.starttls()
        with server:
            if cfg.get("smtp_user"):
                server.login(cfg["smtp_user"], cfg.get("smtp_password", ""))
            server.send_message(msg)
        return True, ""
    except Exception as e:
        return False, f"Email failed: {e}"


# ---------------------------------------------------------------- Slack
def slack_configured(cfg: dict) -> bool:
    return bool(cfg.get("slack_webhook"))


def send_slack(cfg: dict, text: str) -> tuple[bool, str]:
    if not slack_configured(cfg):
        return False, "Slack webhook is not configured (Settings → Slack)."
    try:
        r = requests.post(cfg["slack_webhook"], json={"text": text}, timeout=15)
        if r.status_code == 200:
            return True, ""
        return False, f"Slack error ({r.status_code}): {r.text[:150]}"
    except requests.RequestException as e:
        return False, f"Network error: {e}"


# ---------------------------------------------------------------- exports / notification text
def task_notification_text(task, meeting_title: str) -> str:
    due = task.due_date.isoformat() if task.due_date else "no deadline set"
    return (f"📋 *SMARTMEET task assignment*\n"
            f"• Task: {task.description}\n"
            f"• Owner: {task.owner or 'Unassigned'}\n"
            f"• Due: {due}\n"
            f"• Priority: {task.priority or '—'}\n"
            f"• From meeting: {meeting_title}")


def overdue_reminder_text(tasks: list) -> str:
    lines = ["⏰ *SMARTMEET follow-up reminder* — the following tasks are overdue:"]
    for t in tasks:
        lines.append(f"• {t.description} — owner: {t.owner or 'Unassigned'}, "
                     f"was due {t.due_date.isoformat()}")
    lines.append("Please update status or complete these tasks.")
    return "\n".join(lines)


def minutes_markdown(meeting, tasks: list) -> str:
    a = meeting.analysis
    lines = [f"# 📝 Meeting Minutes — {meeting.title}",
             f"*Generated by SMARTMEET on {date.today().isoformat()}*",
             f"- **Recorded:** {meeting.created_at:%Y-%m-%d %H:%M}",
             f"- **Source:** {meeting.source_filename or 'manual transcript'} ({meeting.source_type})",
             ""]
    if a.get("summary"):
        lines += ["## Summary", a["summary"], ""]
    if a.get("topics"):
        lines += ["## Topics", ", ".join(a["topics"]), ""]
    if a.get("key_discussions"):
        lines += ["## Key Discussions"] + [f"- {d}" for d in a["key_discussions"]] + [""]
    if a.get("decisions"):
        lines += ["## Decisions"] + [f"- ✅ {d}" for d in a["decisions"]] + [""]
    if tasks:
        lines += ["## Action Items",
                  "| # | Task | Owner | Due | Priority | Status |",
                  "|---|------|-------|-----|----------|--------|"]
        for i, t in enumerate(tasks, 1):
            lines.append(f"| {i} | {t.description} | {t.owner or '⚠ Unassigned'} | "
                         f"{t.due_date.isoformat() if t.due_date else '—'} | "
                         f"{t.priority or '—'} | {t.effective_status} |")
        lines.append("")
    if meeting.follow_up_date:
        lines += ["## Follow-up", f"📅 Next follow-up: **{meeting.follow_up_date.isoformat()}**", ""]
    return "\n".join(lines)
