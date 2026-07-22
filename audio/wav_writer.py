"""Chỉ dùng để debug P1: nghe lại xem VAD cắt utterance có đúng không.
Sẽ bỏ/tắt khi P2 (STT) nối vào — lúc đó AudioChunkEvent đi thẳng vào STT
thay vì ghi ra đĩa.
"""
from __future__ import annotations

import wave
from pathlib import Path

from audio.events import AudioChunkEvent


def save_debug_wav(event: AudioChunkEvent, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    filename = out_dir / f"{event.speaker_id}_{event.start_ts:.3f}.wav"
    with wave.open(str(filename), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)  # 16-bit
        wf.setframerate(event.sample_rate)
        wf.writeframes(event.pcm_bytes)
    return filename
