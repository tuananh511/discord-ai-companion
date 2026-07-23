"""Event types cho pipeline TTS (theo kiến trúc event-based đã chốt ở P0)."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from llm.events import LLMResponseEvent


@dataclass(frozen=True)
class SpeechEvent:
    """Audio đã tổng hợp xong cho một LLMResponseEvent, sẵn sàng để phát.

    Giữ lại response gốc để log/debug biết audio này ứng với câu trả lời nào.
    audio_path trỏ tới file mp3 tạm — core/voice_manager.py sẽ phát trực
    tiếp từ file này qua discord.FFmpegPCMAudio.
    """

    response: LLMResponseEvent
    audio_path: Path
