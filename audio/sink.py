"""Sink nhận audio thô từ Pycord, phân theo user, đẩy qua VADSegmenter.

Yêu cầu: py-cord[voice] (KHÔNG phải discord.py — mainstream discord.py
không hỗ trợ nhận audio, chỉ gửi).
"""
from __future__ import annotations

import asyncio
from typing import Callable

import discord

from audio.events import AudioChunkEvent
from audio.vad_segmenter import VADSegmenter
from config.loader import AudioConfig


class AiriSink(discord.sinks.Sink):
    """discord.sinks.Sink.write() được gọi mỗi khi có packet audio decode xong.

    data: PCM 16-bit, 48kHz, stereo (theo chuẩn Discord voice).
    user: discord.User (có thể None nếu chưa resolve được lúc đầu).
    """

    def __init__(
        self,
        audio_cfg: AudioConfig,
        on_utterance: Callable[[AudioChunkEvent], None],
        loop: asyncio.AbstractEventLoop,
    ) -> None:
        super().__init__()
        self._audio_cfg = audio_cfg
        self._on_utterance = on_utterance
        self._loop = loop
        self._segmenters: dict[int, VADSegmenter] = {}

    def _get_segmenter(self, user_id: int) -> VADSegmenter:
        if user_id not in self._segmenters:
            self._segmenters[user_id] = VADSegmenter(
                speaker_id=user_id,
                on_utterance=self._on_utterance,
                target_sample_rate=self._audio_cfg.target_sample_rate,
                vad_aggressiveness=self._audio_cfg.vad_aggressiveness,
                silence_ms_to_end=self._audio_cfg.silence_ms_to_end_utterance,
                min_utterance_ms=self._audio_cfg.min_utterance_ms,
            )
        return self._segmenters[user_id]

    @discord.sinks.Filters.container
    def write(self, data: bytes, user) -> None:
        user_id = user if isinstance(user, int) else getattr(user, "id", 0)
        segmenter = self._get_segmenter(user_id)
        # write() chạy trong thread nhận audio của Pycord, không phải event loop,
        # nên xử lý VAD (CPU-bound nhẹ) trực tiếp ở đây là ổn — chỉ callback ra
        # ngoài mới cần schedule lại vào event loop.
        segmenter.feed(data)

    def cleanup(self) -> None:
        for segmenter in self._segmenters.values():
            segmenter.flush()
        super().cleanup()
