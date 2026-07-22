"""Cắt audio thành utterance dựa trên khoảng lặng (VAD), theo speaker.

Mỗi speaker có 1 instance riêng. Nhận PCM 48kHz stereo liên tục từ Sink,
xuất ra AudioChunkEvent khi phát hiện kết thúc 1 lượt nói.
"""
from __future__ import annotations

import time
from typing import Callable

import numpy as np
import webrtcvad

from audio.events import AudioChunkEvent
from audio.resample import resample_pcm, stereo_to_mono

RAW_SAMPLE_RATE = 48000
FRAME_MS = 20
FRAME_SAMPLES = RAW_SAMPLE_RATE * FRAME_MS // 1000  # 960 samples
FRAME_BYTES = FRAME_SAMPLES * 2  # 16-bit mono


class VADSegmenter:
    def __init__(
        self,
        speaker_id: int,
        on_utterance: Callable[[AudioChunkEvent], None],
        target_sample_rate: int = 16000,
        vad_aggressiveness: int = 2,
        silence_ms_to_end: int = 700,
        min_utterance_ms: int = 250,
    ) -> None:
        self.speaker_id = speaker_id
        self.on_utterance = on_utterance
        self.target_sample_rate = target_sample_rate
        self.silence_ms_to_end = silence_ms_to_end
        self.min_utterance_ms = min_utterance_ms

        self._vad = webrtcvad.Vad(vad_aggressiveness)
        self._mono_buffer = bytearray()  # bytes chưa đủ 1 frame
        self._utterance_frames: list[np.ndarray] = []
        self._is_speaking = False
        self._silence_run_ms = 0
        self._utterance_start_ts: float | None = None

    def feed(self, stereo_pcm: bytes) -> None:
        """Nhận 1 packet PCM 48kHz stereo từ Sink, xử lý theo từng frame 20ms."""
        mono = stereo_to_mono(stereo_pcm)
        self._mono_buffer += mono.tobytes()

        while len(self._mono_buffer) >= FRAME_BYTES:
            frame_bytes = bytes(self._mono_buffer[:FRAME_BYTES])
            del self._mono_buffer[:FRAME_BYTES]
            self._process_frame(frame_bytes)

    def _process_frame(self, frame_bytes: bytes) -> None:
        is_speech = self._vad.is_speech(frame_bytes, RAW_SAMPLE_RATE)
        now = time.time()

        if is_speech:
            if not self._is_speaking:
                self._is_speaking = True
                self._utterance_start_ts = now
                self._utterance_frames = []
            self._silence_run_ms = 0
            self._utterance_frames.append(np.frombuffer(frame_bytes, dtype=np.int16))
        elif self._is_speaking:
            # vẫn giữ frame im lặng trong buffer để không cắt cụt từ cuối câu
            self._utterance_frames.append(np.frombuffer(frame_bytes, dtype=np.int16))
            self._silence_run_ms += FRAME_MS
            if self._silence_run_ms >= self.silence_ms_to_end:
                self._finalize_utterance(now)

    def _finalize_utterance(self, end_ts: float) -> None:
        self._is_speaking = False
        self._silence_run_ms = 0
        start_ts = self._utterance_start_ts or end_ts
        duration_ms = (end_ts - start_ts) * 1000

        if duration_ms >= self.min_utterance_ms and self._utterance_frames:
            mono_48k = np.concatenate(self._utterance_frames)
            pcm_16k = resample_pcm(mono_48k, RAW_SAMPLE_RATE, self.target_sample_rate)
            event = AudioChunkEvent(
                speaker_id=self.speaker_id,
                pcm_bytes=pcm_16k,
                sample_rate=self.target_sample_rate,
                start_ts=start_ts,
                end_ts=end_ts,
            )
            self.on_utterance(event)

        self._utterance_frames = []
        self._utterance_start_ts = None

    def flush(self) -> None:
        """Gọi khi user ngừng nói hẳn / rời voice, để không mất câu cuối đang dở."""
        if self._is_speaking:
            self._finalize_utterance(time.time())
