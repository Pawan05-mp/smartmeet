"""SMARTMEET database layer — SQLAlchemy + SQLite (users, meetings, tasks, integration config)."""
from __future__ import annotations

import json
from contextlib import contextmanager
from datetime import date, datetime
from typing import Optional

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

import config


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(200), default="")
    password_hash: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Meeting(Base):
    __tablename__ = "meetings"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(300))
    source_filename: Mapped[str] = mapped_column(String(300), default="")
    source_type: Mapped[str] = mapped_column(String(20), default="audio")  # audio|video|transcript|manual
    language: Mapped[str] = mapped_column(String(20), default="auto")
    engine: Mapped[str] = mapped_column(String(60), default="")
    transcript: Mapped[str] = mapped_column(Text, default="")
    analysis_json: Mapped[str] = mapped_column(Text, default="{}")
    follow_up_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    tasks: Mapped[list["Task"]] = relationship(back_populates="meeting", cascade="all, delete-orphan")

    @property
    def analysis(self) -> dict:
        try:
            return json.loads(self.analysis_json or "{}")
        except json.JSONDecodeError:
            return {}


class Task(Base):
    __tablename__ = "tasks"
    id: Mapped[int] = mapped_column(primary_key=True)
    meeting_id: Mapped[int] = mapped_column(ForeignKey("meetings.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    description: Mapped[str] = mapped_column(Text)
    owner: Mapped[str] = mapped_column(String(120), default="")
    owner_confidence: Mapped[str] = mapped_column(String(10), default="low")  # high|low
    due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    priority: Mapped[str] = mapped_column(String(10), default="")  # high|medium|low|""
    status: Mapped[str] = mapped_column(String(20), default="Pending")
    evidence: Mapped[str] = mapped_column(Text, default="")
    trello_card_id: Mapped[str] = mapped_column(String(50), default="")
    trello_url: Mapped[str] = mapped_column(String(300), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    meeting: Mapped[Meeting] = relationship(back_populates="tasks")

    @property
    def is_overdue(self) -> bool:
        return bool(self.due_date and self.status != "Completed" and self.due_date < date.today())

    @property
    def effective_status(self) -> str:
        return "Overdue" if self.is_overdue else self.status


class IntegrationConfig(Base):
    __tablename__ = "integration_configs"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    trello_key: Mapped[str] = mapped_column(String(200), default="")
    trello_token: Mapped[str] = mapped_column(String(300), default="")
    trello_list_id: Mapped[str] = mapped_column(String(100), default="")
    smtp_host: Mapped[str] = mapped_column(String(200), default="")
    smtp_port: Mapped[int] = mapped_column(Integer, default=587)
    smtp_user: Mapped[str] = mapped_column(String(200), default="")
    smtp_password: Mapped[str] = mapped_column(String(200), default="")
    smtp_from: Mapped[str] = mapped_column(String(200), default="")
    slack_webhook: Mapped[str] = mapped_column(String(300), default="")


engine = create_engine(f"sqlite:///{config.DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def init_db() -> None:
    Base.metadata.create_all(engine)


@contextmanager
def session_scope():
    s = SessionLocal()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


# ---------------------------------------------------------------- users
def create_user(username: str, password_hash: str, email: str = "") -> tuple[Optional[int], str]:
    with session_scope() as s:
        if s.scalar(select(User).where(User.username == username)):
            return None, "Username already taken."
        u = User(username=username, password_hash=password_hash, email=email)
        s.add(u)
        s.flush()
        return u.id, ""


def get_user_by_username(username: str) -> Optional[User]:
    with session_scope() as s:
        return s.scalar(select(User).where(User.username == username))


def get_user(user_id: int) -> Optional[User]:
    with session_scope() as s:
        return s.get(User, user_id)


# ---------------------------------------------------------------- meetings
def create_meeting(user_id: int, title: str, source_filename: str, source_type: str,
                   language: str, engine_name: str, transcript: str, analysis: dict,
                   follow_up_date: Optional[date]) -> int:
    with session_scope() as s:
        m = Meeting(user_id=user_id, title=title, source_filename=source_filename,
                    source_type=source_type, language=language, engine=engine_name,
                    transcript=transcript, analysis_json=json.dumps(analysis, ensure_ascii=False),
                    follow_up_date=follow_up_date)
        s.add(m)
        s.flush()
        return m.id


def list_meetings(user_id: int) -> list[Meeting]:
    with session_scope() as s:
        return list(s.scalars(select(Meeting).where(Meeting.user_id == user_id)
                              .order_by(Meeting.created_at.desc())))


def get_meeting(meeting_id: int, user_id: int) -> Optional[Meeting]:
    with session_scope() as s:
        return s.scalar(select(Meeting).where(Meeting.id == meeting_id, Meeting.user_id == user_id))


def delete_meeting(meeting_id: int, user_id: int) -> bool:
    with session_scope() as s:
        m = s.scalar(select(Meeting).where(Meeting.id == meeting_id, Meeting.user_id == user_id))
        if not m:
            return False
        s.delete(m)
        return True


# ---------------------------------------------------------------- tasks
def add_tasks(meeting_id: int, user_id: int, items: list[dict]) -> int:
    with session_scope() as s:
        for it in items:
            s.add(Task(
                meeting_id=meeting_id, user_id=user_id,
                description=it.get("task", "").strip(),
                owner=(it.get("owner") or "").strip(),
                owner_confidence=it.get("owner_confidence") or "low",
                due_date=it.get("due_date"),
                priority=it.get("priority") or "",
                status=it.get("status") or "Pending",
                evidence=it.get("evidence") or "",
            ))
        return len(items)


def list_tasks(user_id: int, meeting_id: Optional[int] = None) -> list[Task]:
    with session_scope() as s:
        q = select(Task).where(Task.user_id == user_id).order_by(Task.created_at.desc())
        if meeting_id is not None:
            q = q.where(Task.meeting_id == meeting_id)
        return list(s.scalars(q))


def update_task(task_id: int, user_id: int, **fields) -> bool:
    allowed = {"description", "owner", "owner_confidence", "due_date", "priority",
               "status", "trello_card_id", "trello_url"}
    with session_scope() as s:
        t = s.scalar(select(Task).where(Task.id == task_id, Task.user_id == user_id))
        if not t:
            return False
        for k, v in fields.items():
            if k in allowed:
                setattr(t, k, v)
        t.updated_at = datetime.utcnow()
        return True


def task_counts(user_id: int) -> dict:
    counts = {k: 0 for k in config.DISPLAY_STATUSES}
    tasks = list_tasks(user_id)
    for t in tasks:
        counts[t.effective_status] += 1
    counts["Total"] = len(tasks)
    return counts


# ---------------------------------------------------------------- integrations
INTEGRATION_FIELDS = ["trello_key", "trello_token", "trello_list_id", "smtp_host",
                      "smtp_port", "smtp_user", "smtp_password", "smtp_from", "slack_webhook"]


def get_integration_config(user_id: int) -> dict:
    """Per-user config, falling back to .env defaults."""
    defaults = {
        "trello_key": config.TRELLO_KEY, "trello_token": config.TRELLO_TOKEN,
        "trello_list_id": config.TRELLO_LIST_ID, "smtp_host": config.SMTP_HOST,
        "smtp_port": config.SMTP_PORT, "smtp_user": config.SMTP_USER,
        "smtp_password": config.SMTP_PASSWORD, "smtp_from": config.SMTP_FROM,
        "slack_webhook": config.SLACK_WEBHOOK_URL,
    }
    with session_scope() as s:
        row = s.scalar(select(IntegrationConfig).where(IntegrationConfig.user_id == user_id))
        if row:
            for f in INTEGRATION_FIELDS:
                val = getattr(row, f)
                if val not in (None, ""):
                    defaults[f] = val
    return defaults


def save_integration_config(user_id: int, **fields) -> None:
    with session_scope() as s:
        row = s.scalar(select(IntegrationConfig).where(IntegrationConfig.user_id == user_id))
        if not row:
            row = IntegrationConfig(user_id=user_id)
            s.add(row)
        for k, v in fields.items():
            if k in INTEGRATION_FIELDS:
                setattr(row, k, v)
