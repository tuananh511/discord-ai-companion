"""Ghi debug audio ra wav: nghe lại xem VAD cắt utterance có đúng không.
Từ P2, mỗi wav sẽ có 1 file .txt transcript đi kèm (xem stt/debug.py).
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
