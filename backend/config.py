"""SMARTMEET configuration — env vars, paths, constants."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env", override=True)

# Data directory: use DATABASE_URL env var as a directory override so a
# Render persistent disk (e.g. mounted at /var/data) can be used instead of
# the ephemeral container filesystem.
_data_env = os.getenv("DATA_DIR", "").strip()
DATA_DIR = Path(_data_env) if _data_env else BASE_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
CACHE_DIR = DATA_DIR / "cache"
for _d in (DATA_DIR, UPLOAD_DIR, CACHE_DIR):
    _d.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "smartmeet.db"

# Uploads
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "200"))
AUDIO_EXTS = {".wav", ".mp3", ".m4a"}
VIDEO_EXTS = {".mp4", ".mov", ".mkv"}
TEXT_EXTS = {".txt", ".md"}
ALLOWED_EXTS = AUDIO_EXTS | VIDEO_EXTS | TEXT_EXTS

# GroqCloud LLM
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
GROQ_BASE_URL = "https://api.groq.com/openai/v1"

# Local Whisper
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "base")  # tiny | base | small | medium | large-v3

LANGUAGES = {
    "auto": "Auto-detect",
    "en": "English",
    "hi": "Hindi",
    "es": "Spanish",
    "fr": "French",
    "de": "German",
    "pt": "Portuguese",
    "ru": "Russian",
    "zh": "Chinese",
    "ja": "Japanese",
    "ar": "Arabic",
}

TASK_STATUSES = ["Pending", "In Progress", "Completed"]
DISPLAY_STATUSES = TASK_STATUSES + ["Overdue"]
PRIORITIES = ["high", "medium", "low"]

# Integration defaults (can be overridden per-user in Settings page)
TRELLO_KEY = os.getenv("TRELLO_KEY", "").strip()
TRELLO_TOKEN = os.getenv("TRELLO_TOKEN", "").strip()
TRELLO_LIST_ID = os.getenv("TRELLO_LIST_ID", "").strip()
SLACK_WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL", "").strip()
SMTP_HOST = os.getenv("SMTP_HOST", "").strip()
SMTP_PORT = int(os.getenv("SMTP_PORT", "587") or 587)
SMTP_USER = os.getenv("SMTP_USER", "").strip()
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", "").strip()


def mock_mode_default() -> bool:
    """Demo/heuristic mode is the default when no Groq key is configured."""
    return os.getenv("MOCK_MODE", "0") == "1" or not GROQ_API_KEY