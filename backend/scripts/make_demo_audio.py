"""Generate a synthetic multi-speaker demo meeting recording (offline espeak-ng TTS).

The voices are robotic but intelligible — useful for exercising the full
audio → FFmpeg → Whisper → AI pipeline without a real meeting recording.
Output: samples/demo_meeting.wav

Run:  python scripts/make_demo_audio.py   (requires espeak-ng + ffmpeg)
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))

VOICES = {"Priya": "en-us+f3", "Arjun": "en-gb+m3", "Sarah": "en-gb+f2", "Mike": "en-us+m2"}
DEFAULT_VOICE = "en-us"


def main() -> None:
    for tool in ("espeak-ng", "ffmpeg"):
        if not shutil.which(tool):
            sys.exit(f"{tool} is not installed — cannot generate demo audio.")
    src = BASE / "samples" / "team_standup.txt"
    out = BASE / "samples" / "demo_meeting.wav"
    tmp = Path(tempfile.mkdtemp(prefix="smartmeet_tts_"))
    parts = []
    for i, line in enumerate(src.read_text(encoding="utf-8").splitlines()):
        line = line.strip()
        if not line:
            continue
        speaker, _, text = line.partition(":")
        voice = VOICES.get(speaker.strip(), DEFAULT_VOICE)
        part = tmp / f"{i:03d}.wav"
        subprocess.run(["espeak-ng", "-v", voice, "-s", "155", "-w", str(part), text.strip()],
                       check=True)
        parts.append(part)
    listing = tmp / "list.txt"
    listing.write_text("".join(f"file '{p}'\n" for p in parts))
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
                    "-ar", "16000", "-ac", "1", str(out)], check=True, capture_output=True)
    print(f"Wrote {out} ({out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
