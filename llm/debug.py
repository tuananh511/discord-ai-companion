"""Debug response: ghi response Gemini ra debug_utterances/, cạnh transcript.

Cùng tinh thần debug_utterances đã chốt ở P2: giữ bật trong lúc dev,
quyết định tắt ở production để sau.
"""
from __future__ import annotations

from pathlib import Path

from llm.events import LLMResponseEvent


def save_debug_response(event: LLMResponseEvent, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    # Cùng pattern tên file với transcript (speaker_id_starttimestamp),
    # thêm .response.txt để không đè lên file .txt transcript của P2.
    t = event.transcript
    filename = out_dir / f"{t.speaker_id}_{t.start_time:.3f}.response.txt"
    with open(filename, "w", encoding="utf-8") as f:
        f.write(f"prompt (từ {t.speaker_name}): {t.text}\n")
        f.write(f"response: {event.text}\n")
    return filename
