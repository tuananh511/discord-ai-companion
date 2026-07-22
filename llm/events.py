"""Event types cho pipeline LLM (theo kiến trúc event-based đã chốt ở P0)."""
from __future__ import annotations

from dataclasses import dataclass

from stt.events import TranscriptEvent


@dataclass(frozen=True)
class LLMResponseEvent:
    """Response Gemini trả về cho một TranscriptEvent.

    Giữ lại transcript gốc để P4 (TTS)/P5 (Conversation Manager) biết
    response này trả lời cho câu nói nào, của ai.
    """

    transcript: TranscriptEvent
    text: str
