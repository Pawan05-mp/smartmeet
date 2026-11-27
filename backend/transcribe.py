"""SMARTMEET speech-to-text — GroqCloud Whisper (default when a key is set) with local fallback.

Engine priority:
  1. Groq Whisper API (whisper-large-v3-turbo) — no model download, fast. Used when GROQ_API_KEY is set
     and TRANSCRIBE_ENGINE is not "local".
  2. faster-whisper  (local, CTranslate2 runtime of the OpenAI Whisper models)
  3. openai-whisper  (local, reference PyTorch implementation)
If Groq fails (network / rate limit) and a local engine is installed, it falls back automatically.
Video files are first converted to audio with FFmpeg.
Results are cached by file hash so re-processing the same recording is instant.

Env options:
  TRANSCRIBE_ENGINE = auto (default) | groq | local
  GROQ_WHISPER_MODEL = whisper-large-v3-turbo (default) | whisper-large-v3
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import uuid
from functools import lru_cache
from pathlib import Path
from typing import Optional

import config

GROQ_STT_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
GROQ_WHISPER_MODEL = os.getenv("GROQ_WHISPER_MODEL", "whisper-large-v3-turbo")
GROQ_MAX_BYTES = 24 * 1024 * 1024   # Groq free tier limit is 25 MB per request
GROQ_CHUNK_SECONDS = 600            # split long recordings into 10-minute pieces


class TranscriptionError(Exception):
    pass


class EngineUnavailable(TranscriptionError):
    pass


def ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None


def detect_local_engine() -> Optional[str]:
    try:
        import faster_whisper  # noqa: F401
        return "faster-whisper"
    except ImportError:
        pass
    try:
        import whisper  # noqa: F401
        return "openai-whisper"
    except ImportError:
        return None


def _preferred_mode() -> str:
    mode = os.getenv("TRANSCRIBE_ENGINE", "auto").strip().lower()
    return mode if mode in ("auto", "groq", "local") else "auto"


def groq_stt_enabled() -> bool:
    """True when transcription should go through Groq."""
    return bool(config.GROQ_API_KEY) and _preferred_mode() in ("auto", "groq")


def detect_engine() -> Optional[str]:
    """Name of the engine that will be used, or None if no engine is available."""
    if groq_stt_enabled():
        return "groq-whisper"
    if _preferred_mode() == "groq":
        return None  # forced Groq but no key
    return detect_local_engine()


def engine_status() -> dict:
    engine = detect_engine()
    return {
        "engine": engine,
        "model": GROQ_WHISPER_MODEL if engine == "groq-whisper" else config.WHISPER_MODEL,
        "ffmpeg": ffmpeg_available(),
    }


def validate_upload(filename: str, size_bytes: int) -> str:
    """Return lowercase extension if valid, else raise TranscriptionError."""
    ext = Path(filename).suffix.lower()
    if ext not in config.ALLOWED_EXTS:
        raise TranscriptionError(
            f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(config.ALLOWED_EXTS))}")
    if size_bytes > config.MAX_UPLOAD_MB * 1024 * 1024:
        raise TranscriptionError(f"File exceeds the {config.MAX_UPLOAD_MB} MB upload limit.")
    if size_bytes == 0:
        raise TranscriptionError("The uploaded file is empty.")
    return ext


def save_upload(uploaded_file, user_id: int) -> Path:
    data = uploaded_file.getvalue()
    validate_upload(uploaded_file.name, len(data))
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", uploaded_file.name)[-80:]
    dest_dir = config.UPLOAD_DIR / str(user_id)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"{uuid.uuid4().hex[:8]}_{safe_name}"
    dest.write_bytes(data)
    return dest


def read_text_transcript(path: Path) -> str:
    text = path.read_text(encoding="utf-8", errors="replace").strip()
    if not text:
        raise TranscriptionError("The transcript file is empty.")
    return text


def extract_audio(video_path: Path) -> Path:
    """Extract 16 kHz mono WAV from a video file using FFmpeg."""
    if not ffmpeg_available():
        raise TranscriptionError(
            "FFmpeg is not installed or not on PATH — it is required to extract audio from video. "
            "Install it (e.g. `conda install -c conda-forge ffmpeg` or `winget install ffmpeg`).")
    out_path = video_path.with_suffix(".extracted.wav")
    proc = subprocess.run(
        ["ffmpeg", "-y", "-i", str(video_path), "-vn", "-ac", "1", "-ar", "16000", str(out_path)],
        capture_output=True, text=True, timeout=600,
    )
    if proc.returncode != 0 or not out_path.exists():
        raise TranscriptionError(f"FFmpeg could not extract audio: {proc.stderr[-400:]}")
    return out_path


def _cache_key(path: Path, language: Optional[str], engine: str, model: str) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    h.update(f"|{engine}|{model}|{language or 'auto'}".encode())
    return h.hexdigest()[:32]


# ------------------------------------------------------------------ Groq Whisper (cloud)
def _compress_for_groq(audio_path: Path, out_dir: Path) -> list[Path]:
    """Convert to small mono MP3 pieces (<= GROQ_MAX_BYTES each) suitable for the Groq API."""
    if not ffmpeg_available():
        raise TranscriptionError(
            "FFmpeg is not installed or not on PATH — it is required to prepare audio. "
            "Install it (e.g. `conda install -c conda-forge ffmpeg` or `winget install ffmpeg`).")
    single = out_dir / "audio.mp3"
    proc = subprocess.run(
        ["ffmpeg", "-nostdin", "-y", "-v", "error", "-i", str(audio_path),
         "-vn", "-ac", "1", "-ar", "16000", "-b:a", "48k", str(single)],
        capture_output=True, text=True, timeout=900)
    if proc.returncode != 0 or not single.exists() or single.stat().st_size == 0:
        raise TranscriptionError(
            f"FFmpeg could not decode audio (file may have no audio track): {proc.stderr[-300:]}")
    if single.stat().st_size <= GROQ_MAX_BYTES:
        return [single]

    pattern = str(out_dir / "chunk_%03d.mp3")
    proc = subprocess.run(
        ["ffmpeg", "-nostdin", "-y", "-v", "error", "-i", str(single), "-f", "segment",
         "-segment_time", str(GROQ_CHUNK_SECONDS), "-c", "copy", pattern],
        capture_output=True, text=True, timeout=900)
    chunks = sorted(out_dir.glob("chunk_*.mp3"))
    if proc.returncode != 0 or not chunks:
        raise TranscriptionError(f"FFmpeg could not split long audio: {proc.stderr[-300:]}")
    return chunks


def _groq_request(piece: Path, lang: Optional[str]) -> dict:
    import requests
    data = {"model": GROQ_WHISPER_MODEL, "response_format": "verbose_json", "temperature": "0"}
    if lang:
        data["language"] = lang
    last_err = ""
    for attempt in range(3):
        try:
            with open(piece, "rb") as f:
                r = requests.post(GROQ_STT_URL,
                                  headers={"Authorization": f"Bearer {config.GROQ_API_KEY}"},
                                  files={"file": (piece.name, f, "audio/mpeg")},
                                  data=data, timeout=300)
        except requests.RequestException as e:
            last_err = f"Network error: {e}"
            time.sleep(2 * (attempt + 1))
            continue
        if r.status_code == 200:
            return r.json()
        if r.status_code in (429, 500, 502, 503):
            last_err = f"Groq busy/rate-limited ({r.status_code}): {r.text[:150]}"
            time.sleep(3 * (attempt + 1))
            continue
        if r.status_code in (401, 403):
            raise TranscriptionError("Groq rejected the API key (401/403). Check GROQ_API_KEY in .env.")
        raise TranscriptionError(f"Groq transcription failed ({r.status_code}): {r.text[:200]}")
    raise TranscriptionError(f"Groq transcription failed after retries. {last_err}")


def _transcribe_groq(audio_path: Path, lang: Optional[str]) -> tuple[str, str]:
    with tempfile.TemporaryDirectory(prefix="smartmeet_stt_") as tmp:
        pieces = _compress_for_groq(audio_path, Path(tmp))
        texts, detected = [], lang or "unknown"
        for i, piece in enumerate(pieces):
            j = _groq_request(piece, lang)
            t = (j.get("text") or "").strip()
            if t:
                texts.append(t)
            if i == 0 and j.get("language"):
                detected = j["language"]
        return " ".join(texts).strip(), detected


# ------------------------------------------------------------------ Local Whisper (offline)
def _decode_pcm(audio_path: Path):
    """Decode any audio file to 16 kHz mono float32 via the FFmpeg CLI (avoids PyAV version issues)."""
    import numpy as np
    proc = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-i", str(audio_path),
         "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
        capture_output=True)
    if proc.returncode != 0 or not proc.stdout:
        raise TranscriptionError(
            f"FFmpeg could not decode audio (file may have no audio track): "
            f"{proc.stderr.decode(errors='ignore')[-300:]}")
    return np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0


@lru_cache(maxsize=1)
def _load_faster(model_name: str):
    from faster_whisper import WhisperModel
    return WhisperModel(model_name, device="cpu", compute_type="int8", cpu_threads=2)


@lru_cache(maxsize=1)
def _load_openai(model_name: str):
    import whisper
    return whisper.load_model(model_name)


def _transcribe_local(audio_path: Path, lang: Optional[str], engine: str) -> tuple[str, str]:
    if engine == "faster-whisper":
        model = _load_faster(config.WHISPER_MODEL)
        segments, info = model.transcribe(_decode_pcm(audio_path), language=lang,
                                          beam_size=1, vad_filter=True)
        return " ".join(seg.text.strip() for seg in segments).strip(), info.language
    model = _load_openai(config.WHISPER_MODEL)
    res = model.transcribe(str(audio_path), language=lang, fp16=False)
    return res.get("text", "").strip(), res.get("language", lang or "unknown")


# ------------------------------------------------------------------ Public entry point
def transcribe(path: Path, language: Optional[str] = None) -> dict:
    """Transcribe an audio/video file. Returns {text, language, engine, model, cached}."""
    path = Path(path)
    lang = None if language in (None, "", "auto") else language

    use_groq = groq_stt_enabled()
    local_engine = None if _preferred_mode() == "groq" else detect_local_engine()
    if not use_groq and local_engine is None:
        raise EngineUnavailable(
            "No speech-to-text engine available. Either:\n"
            "• set GROQ_API_KEY in .env (cloud Whisper, no download), or\n"
            "• `pip install faster-whisper` (local, recommended), or\n"
            "• upload a .txt/.md transcript instead.")

    # Cache lookup (keyed per engine/model so switching engines doesn't return stale results)
    primary_engine = "groq-whisper" if use_groq else local_engine
    primary_model = GROQ_WHISPER_MODEL if use_groq else config.WHISPER_MODEL
    key = _cache_key(path, lang, primary_engine, primary_model)
    cache_file = config.CACHE_DIR / f"{key}.json"
    if cache_file.exists():
        result = json.loads(cache_file.read_text(encoding="utf-8"))
        result["cached"] = True
        return result

    audio_path = extract_audio(path) if path.suffix.lower() in config.VIDEO_EXTS else path

    engine, model_label = primary_engine, primary_model
    text, detected = "", lang or "unknown"
    if use_groq:
        try:
            text, detected = _transcribe_groq(audio_path, lang)
        except TranscriptionError:
            if local_engine is None:
                raise
            # Fall back to local Whisper if Groq is unreachable / rate-limited
            engine, model_label = local_engine, config.WHISPER_MODEL
            text, detected = _transcribe_local(audio_path, lang, local_engine)
    else:
        text, detected = _transcribe_local(audio_path, lang, local_engine)

    if not text:
        raise TranscriptionError(
            "Whisper produced an empty transcript — the recording may be silent or unintelligible.")

    result = {"text": text, "transcript": text, "language": detected, "engine": engine,
              "model": model_label, "cached": False}
    cache_file.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    return result