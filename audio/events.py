"""Event types cho pipeline audio (theo kiến trúc event-based đã chốt ở P0)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AudioChunkEvent:
    """Một 'lượt nói' hoàn chỉnh của một người, đã cắt bởi VAD.

    pcm_bytes: PCM 16-bit mono, đã resample về target_sample_rate (mặc định 16kHz).
    Đây là input trực tiếp cho module /stt ở P2.
    """

    speaker_id: int
    pcm_bytes: bytes
    sample_rate: int
    start_ts: float
    end_ts: float

    @property
    def duration_ms(self) -> float:
        return (self.end_ts - self.start_ts) * 1000
