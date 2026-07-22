"""Event types cho pipeline STT (theo kiến trúc event-based đã chốt ở P0)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TranscriptEvent:
    """Kết quả transcribe của một AudioChunkEvent (một 'lượt nói').

    Đây là input trực tiếp cho Conversation Manager ở P5.
    """

    speaker_id: int
    speaker_name: str
    text: str
    start_time: float
    end_time: float
    confidence: float

    @property
    def duration_ms(self) -> float:
        return (self.end_time - self.start_time) * 1000
