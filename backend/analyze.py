"""SMARTMEET AI processing — GroqCloud LLM analysis with strict JSON output.

One LLM call produces: summary, topics, key discussions, decisions, follow-up date
and structured action items (task / owner / owner_confidence / due_date / priority / evidence).

When no GROQ_API_KEY is configured (or demo mode is forced), a transparent heuristic
extractor runs locally so the whole pipeline remains demoable offline.
"""
from __future__ import annotations

import calendar
import json
import re
from datetime import date, datetime, timedelta
from typing import Optional

from dateutil import parser as dateparser

import config

SYSTEM_PROMPT = """You are SMARTMEET, an expert meeting analyst. You convert a meeting transcript into STRICT JSON (no markdown, no commentary) with exactly this shape:

{
  "summary": "concise 3-6 sentence meeting summary",
  "topics": ["major topic 1", "major topic 2"],
  "key_discussions": ["important discussion point", "..."],
  "decisions": ["decision that was actually made or agreed", "..."],
  "follow_up_date": "YYYY-MM-DD or null",
  "action_items": [
    {
      "task": "clear, actionable description starting with a verb",
      "owner": "person responsible, or null if unclear",
      "owner_confidence": "high if explicitly stated/committed, low if inferred",
      "due_date": "YYYY-MM-DD or null if not stated",
      "priority": "high | medium | low | null (only if signaled)",
      "evidence": "short verbatim quote from the transcript supporting this item"
    }
  ]
}

Rules:
- Resolve relative dates ("by Friday", "tomorrow", "end of the month") against MEETING_DATE.
- NEVER invent owners or deadlines. If unclear or ambiguous, use null and owner_confidence "low" — the user will be asked to confirm.
- Separate DECISIONS (things agreed/decided) from ACTION ITEMS (things someone must do). Do not duplicate a decision as a task.
- Only include real commitments or requests as action items, not general discussion.
- follow_up_date only if a follow-up/next meeting date is actually mentioned.
- Output valid JSON only."""

MAX_CHARS = 24000
CHUNK_CHARS = 12000


class AnalysisError(Exception):
    pass


def analysis_status() -> dict:
    return {"groq_key": bool(config.GROQ_API_KEY), "model": config.GROQ_MODEL,
            "mock_default": config.mock_mode_default()}


# ---------------------------------------------------------------- date parsing
def _parse_date(value, ref: date) -> Optional[date]:
    if value is None:
        return None
    if isinstance(value, date):
        return value
    s = str(value).strip()
    if not s or s.lower() in {"null", "none", "unknown", "tbd", "n/a", "unclear"}:
        return None
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        pass
    if not re.search(r"\d|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|tomorrow|today|monday|tuesday|wednesday|thursday|friday|saturday|sunday", s, re.I):
        return None
    try:
        dt = dateparser.parse(s, default=datetime(ref.year, ref.month, ref.day), dayfirst=False)
        if dt and 2020 <= dt.year <= 2100:
            return dt.date()
    except (ValueError, OverflowError):
        pass
    return None


# ---------------------------------------------------------------- validation
def _coerce_analysis(raw: dict, ref: date) -> dict:
    def str_list(key):
        val = raw.get(key) or []
        if isinstance(val, str):
            val = [val]
        return [str(x).strip() for x in val if str(x).strip()]

    items = []
    for it in raw.get("action_items") or []:
        if not isinstance(it, dict):
            continue
        task = str(it.get("task") or it.get("description") or "").strip()
        if not task:
            continue
        owner = it.get("owner")
        owner = str(owner).strip() if owner and str(owner).strip().lower() not in {"null", "none", "unknown", "unassigned", "tbd"} else None
        conf = str(it.get("owner_confidence") or "low").lower()
        prio = str(it.get("priority") or "").lower()
        items.append({
            "task": task,
            "owner": owner,
            "owner_confidence": conf if conf in {"high", "low"} else "low",
            "due_date": _parse_date(it.get("due_date"), ref),
            "priority": prio if prio in config.PRIORITIES else None,
            "evidence": str(it.get("evidence") or "").strip(),
        })

    return {
        "summary": str(raw.get("summary") or "").strip(),
        "topics": str_list("topics"),
        "key_discussions": str_list("key_discussions"),
        "decisions": str_list("decisions"),
        "follow_up_date": _parse_date(raw.get("follow_up_date"), ref),
        "action_items": items,
    }


# ---------------------------------------------------------------- Groq path
def _groq_call(transcript: str, ref: date) -> dict:
    from openai import OpenAI
    client = OpenAI(api_key=config.GROQ_API_KEY, base_url=config.GROQ_BASE_URL, timeout=90.0, max_retries=1)
    user_msg = f"MEETING_DATE: {ref.isoformat()}\n\nTRANSCRIPT:\n{transcript}"
    messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user_msg}]
    last_err = None
    for attempt in range(2):
        extra = {}
        if "gpt-oss" in config.GROQ_MODEL:
            # Reasoning models spend tokens "thinking"; keep it low so the JSON isn't cut off
            extra["extra_body"] = {"reasoning_effort": "low"}
        resp = client.chat.completions.create(
            model=config.GROQ_MODEL, messages=messages, temperature=0.2,
            max_tokens=8192, response_format={"type": "json_object"}, **extra,
        )
        content = resp.choices[0].message.content or ""
        try:
            return json.loads(content)
        except json.JSONDecodeError as e:
            last_err = e
            messages.append({"role": "assistant", "content": content[:2000]})
            messages.append({"role": "user", "content": "That was not valid JSON. Return ONLY the valid JSON object, nothing else."})
    raise AnalysisError(f"Groq returned invalid JSON twice: {last_err}")


def _chunk_transcript(transcript: str) -> list[str]:
    paragraphs = transcript.split("\n")
    chunks, current = [], ""
    for p in paragraphs:
        if len(current) + len(p) + 1 > CHUNK_CHARS and current:
            chunks.append(current)
            current = p
        else:
            current = f"{current}\n{p}" if current else p
    if current:
        chunks.append(current)
    return chunks


def _norm_key(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", text.lower()).strip()


def _merge_analyses(parts: list[dict]) -> dict:
    merged = {"summary": "\n\n".join(p["summary"] for p in parts if p["summary"]),
              "topics": [], "key_discussions": [], "decisions": [],
              "follow_up_date": None, "action_items": []}
    seen = {"topics": set(), "key_discussions": set(), "decisions": set(), "tasks": set()}
    for p in parts:
        for field in ("topics", "key_discussions", "decisions"):
            for x in p[field]:
                if _norm_key(x) not in seen[field]:
                    seen[field].add(_norm_key(x))
                    merged[field].append(x)
        for it in p["action_items"]:
            k = _norm_key(it["task"])
            if k not in seen["tasks"]:
                seen["tasks"].add(k)
                merged["action_items"].append(it)
        fu = p["follow_up_date"]
        if fu and (merged["follow_up_date"] is None or fu < merged["follow_up_date"]):
            merged["follow_up_date"] = fu
    return merged


def analyze_transcript(transcript: str, meeting_date: Optional[date] = None,
                       force_mock: bool = False) -> dict:
    """Main entry point. Returns analysis dict with a 'mode' field ('groq' or 'mock')."""
    transcript = (transcript or "").strip()
    if len(transcript) < 30:
        raise AnalysisError("Transcript is too short to analyze (need at least a few sentences).")
    ref = meeting_date or date.today()

    if force_mock or not config.GROQ_API_KEY:
        result = mock_analyze(transcript, ref)
        result["mode"] = "mock"
        return result

    try:
        if len(transcript) <= MAX_CHARS:
            raw = _groq_call(transcript, ref)
            result = _coerce_analysis(raw, ref)
        else:
            parts = [_coerce_analysis(_groq_call(chunk, ref), ref)
                     for chunk in _chunk_transcript(transcript)]
            result = _merge_analyses(parts)
    except AnalysisError:
        raise
    except Exception as e:
        raise AnalysisError(f"Groq API call failed: {e}") from e
    result["mode"] = "groq"
    return result


# ---------------------------------------------------------------- mock / demo path
SPEAKER_RE = re.compile(r"^\s*(?:\[?\d{1,2}:\d{2}(?::\d{2})?\]?\s*)?([A-Z][\w .'-]{0,28}):\s*(.+)$")
ACTION_RE = re.compile(r"\b(will|'ll|need to|needs to|should|must|have to|has to|action item|follow up on|take care of|owns|assign(?:ed)?|can you|could you|please)\b", re.I)
DECISION_RE = re.compile(r"\b(decided|agreed|approved|going with|go with|finali[sz]ed|confirmed|decision|let's lock)\b", re.I)
AGENDA_RE = re.compile(r"\b(cover|discuss|go over|talk about|agenda|get started|quick update)\b", re.I)
FOLLOWUP_RE = re.compile(r"(follow[- ]?up (?:meeting|sync|call|session)|next (?:meeting|sync|review|check-in)|sync again|meet again)", re.I)
SELF_COMMIT_RE = re.compile(r"\bI(?:'ll| will| can|'m going to| am going to)\b")
NAME_MODAL_RE = re.compile(r"\b([A-Z][a-z]+(?: [A-Z][a-z]+)?)\s+(?:will|owns|is going to|needs to|has to|should|volunteered to)\b")
NAME_ASK_FIRST_RE = re.compile(r"\b([A-Z][a-z]+),\s*(?:can you|could you|please|you'll|you will|you own)\b", re.I)
NAME_ASK_LAST_RE = re.compile(r"(?:can you|could you|please)\b[^?.]*?,\s*([A-Z][a-z]+)\s*\?", re.I)
ASSIGN_RE = re.compile(r"\bassign(?:ed)?\s+to\s+([A-Z][a-z]+)\b", re.I)
DUE_PHRASE_RE = re.compile(r"\b(?:by|before|until|till|due(?: on)?|no later than)\s+([^,.;]+)", re.I)
BARE_DUE_RE = re.compile(r"\b(this week|next week|end of (?:the )?month|eom|eod|today|tonight|tomorrow)\b", re.I)
WEEKDAYS = {d: i for i, d in enumerate(["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"])}
MONTHS = r"january|february|march|april|may|june|july|august|september|october|november|december"
NAME_STOPWORDS = {"We", "You", "He", "She", "They", "It", "The", "This", "That", "Let", "Lets",
                  "Everyone", "Team", "Someone", "Somebody", "Nobody", "Okay", "So", "And", "But",
                  "First", "Then", "Next", "Also", "Great", "Sure", "Yeah", "Yes", "No", "Thanks",
                  "Thank", "Today", "Tomorrow", "One", "Quick", "Good", "Perfect", "Right", "Well"}
FILLER_RE = re.compile(r"^(okay|ok|so|um|uh|yeah|yes|sure|great|good|perfect|also|and|right|well|one more thing|done)[,\s]+", re.I)
STOPWORDS = set("the a an and or but of to in on at for with about into over after before is are was were be been being this that these those it its we you they he she i our your their my me us them will would should could can may might must shall do does did done have has had not no yes very just really quite also too more most some any all each every both few many much such than then there here when where which who whom what how why let's let get got go going gone okay sure great good thanks thank please".split())


def _extract_due(sentence: str, ref: date) -> Optional[date]:
    m = DUE_PHRASE_RE.search(sentence)
    phrase = m.group(1).strip() if m else None
    if phrase is None:
        m2 = BARE_DUE_RE.search(sentence)
        phrase = m2.group(1).strip() if m2 else None
    if not phrase:
        return None
    p = phrase.lower()
    if re.search(r"\beod\b|end of day|tonight|today", p):
        return ref
    if "tomorrow" in p:
        return ref + timedelta(days=1)
    if "next week" in p:
        return ref + timedelta(days=7)
    if "this week" in p:
        ahead = (4 - ref.weekday()) % 7 or 7  # Friday
        return ref + timedelta(days=ahead)
    if re.search(r"end of (the )?month|\beom\b", p):
        return date(ref.year, ref.month, calendar.monthrange(ref.year, ref.month)[1])
    for day, idx in WEEKDAYS.items():
        if day in p:
            ahead = (idx - ref.weekday()) % 7 or 7
            return ref + timedelta(days=ahead)
    iso = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", phrase)
    if iso:
        return _parse_date(iso.group(1), ref)
    if re.search(rf"\b({MONTHS})\b", p) or re.search(r"\b\d{1,2}(st|nd|rd|th)?\b", p):
        return _parse_date(phrase, ref)
    return None


def _extract_owner(sentence: str, speaker: Optional[str]) -> tuple[Optional[str], str]:
    for rx in (NAME_ASK_FIRST_RE, NAME_ASK_LAST_RE, ASSIGN_RE):
        m = rx.search(sentence)
        if m and m.group(1) not in NAME_STOPWORDS:
            return m.group(1), "high"
    m = NAME_MODAL_RE.search(sentence)
    if m and m.group(1).split()[0] not in NAME_STOPWORDS:
        return m.group(1), "high"
    if SELF_COMMIT_RE.search(sentence) and speaker:
        return speaker, "high"
    if speaker and not re.search(r"\bwe\b", sentence, re.I):
        return speaker, "low"
    return None, "low"


def _clean_task(sentence: str, owner: Optional[str]) -> str:
    s = sentence.strip()
    while FILLER_RE.match(s):
        s = FILLER_RE.sub("", s, count=1)
    s = re.sub(r"^[A-Z][a-z]+,\s*(?=(can you|could you|please))", "", s, flags=re.I)
    s = re.sub(r",\s*[A-Z][a-z]+\s*\?$", "?", s)
    s = re.sub(r"^(can you|could you|please)\s+", "", s, flags=re.I)
    s = re.sub(r"^I(?:'ll| will| can|'m going to| am going to)\s+", "", s)
    s = re.sub(r"^(we|we'll)\s+(need to|should|must|have to|will)\s+", "", s, flags=re.I)
    while FILLER_RE.match(s):
        s = FILLER_RE.sub("", s, count=1)
    s = re.sub(r"\s+", " ", s).strip(" ,")
    if s and s[0].islower():
        s = s[0].upper() + s[1:]
    if s and s[-1] not in ".!?":
        s += "."
    return s


def mock_analyze(transcript: str, ref: date) -> dict:
    """Transparent heuristic extraction — used in demo mode (no Groq key)."""
    actions, decisions, discussions = [], [], []
    follow_up: Optional[date] = None
    speakers: list[str] = []
    word_freq: dict[str, int] = {}

    for line in transcript.splitlines():
        line = line.strip()
        if not line:
            continue
        m = SPEAKER_RE.match(line)
        speaker, body = (m.group(1).strip(), m.group(2)) if m else (None, line)
        if speaker and speaker not in speakers:
            speakers.append(speaker)
        for sentence in re.split(r"(?<=[.!?])\s+", body):
            sentence = sentence.strip()
            if len(sentence) < 12:
                continue
            for w in re.findall(r"[A-Za-z][A-Za-z-]{4,}", sentence.lower()):
                if w not in STOPWORDS and w not in WEEKDAYS and not re.match(rf"^({MONTHS})$", w):
                    word_freq[w] = word_freq.get(w, 0) + 1

            if FOLLOWUP_RE.search(sentence):
                fu = _extract_due(sentence, ref)
                if fu is None:
                    on = re.search(r"\bon\s+([^.]+?)(?:\s+at\b|[.,]|$)", sentence, re.I)
                    if on:
                        fu = _parse_date(on.group(1), ref)
                if fu and (follow_up is None or fu < follow_up):
                    follow_up = fu

            is_decision = bool(DECISION_RE.search(sentence))
            has_commitment = bool(NAME_MODAL_RE.search(sentence) or SELF_COMMIT_RE.search(sentence)
                                  or NAME_ASK_FIRST_RE.search(sentence) or NAME_ASK_LAST_RE.search(sentence))
            if is_decision and not has_commitment:
                decisions.append(_clean_task(sentence, None))
                continue
            if ACTION_RE.search(sentence) and not AGENDA_RE.search(sentence[:60]):
                owner, conf = _extract_owner(sentence, speaker)
                task = _clean_task(sentence, owner)
                if len(task) > 12:
                    actions.append({"task": task, "owner": owner, "owner_confidence": conf,
                                    "due_date": _extract_due(sentence, ref), "priority": None,
                                    "evidence": sentence})
            elif len(sentence) > 50:
                discussions.append(sentence)

    # dedupe actions by core phrase (ignore owner name + due phrase)
    seen, unique_actions = set(), []
    for a in actions:
        core = re.sub(r"\b(by|before|until|till)\s+[^,.;]+", "", a["task"], flags=re.I).lower()
        core = re.sub(r"[^a-z0-9 ]", "", core)
        if a["owner"]:
            core = core.replace(a["owner"].lower(), "")
        core = " ".join(core.split())
        if core and core not in seen:
            seen.add(core)
            unique_actions.append(a)

    topics = [w.capitalize() for w, _ in sorted(word_freq.items(), key=lambda x: -x[1])[:6]]
    decisions = list(dict.fromkeys(decisions))
    discussions = sorted(set(discussions), key=len, reverse=True)[:5]

    summary_parts = []
    if topics:
        summary_parts.append(f"The meeting covered {', '.join(topics[:4]).lower()}.")
    if discussions:
        summary_parts.append(discussions[0])
    summary_parts.append(f"{len(decisions)} decision(s) were recorded and {len(unique_actions)} action item(s) were identified.")
    if follow_up:
        summary_parts.append(f"A follow-up was scheduled for {follow_up.isoformat()}.")

    return {"summary": " ".join(summary_parts), "topics": topics,
            "key_discussions": discussions, "decisions": decisions,
            "follow_up_date": follow_up, "action_items": unique_actions}