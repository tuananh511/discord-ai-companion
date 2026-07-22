"""Debug transcript: ghi text cạnh file wav trong debug_utterances/.

Theo quyết định P2: giữ debug_utterances bật trong lúc dev (audio + transcript),
quyết định tắt ở production để sau.
"""
from __future__ import annotations

from pathlib import Path

from stt.events import TranscriptEvent


def save_debug_transcript(event: TranscriptEvent, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    # Cùng pattern tên file với save_debug_wav() ở audio/wav_writer.py
    # (speaker_id_starttimestamp) để dễ đối chiếu 2 file với nhau.
    filename = out_dir / f"{event.speaker_id}_{event.start_time:.3f}.txt"
    with open(filename, "w", encoding="utf-8") as f:
        f.write(f"speaker_name: {event.speaker_name}\n")
        f.write(f"confidence: {event.confidence:.3f}\n")
        f.write(f"duration_ms: {event.duration_ms:.0f}\n")
        f.write(f"text: {event.text}\n")
    return filename
