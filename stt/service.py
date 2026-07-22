"""Nối AudioChunkEvent (từ /audio, P1) -> STT -> TranscriptEvent.

Theo kiến trúc event-based đã chốt ở P0: module này không gọi thẳng
Conversation Manager, chỉ emit TranscriptEvent ra ngoài qua callback/return
— P5 sẽ là bên consume.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Callable

from audio.events import AudioChunkEvent
from config.loader import STTConfig
from stt.events import TranscriptEvent
from stt.transcriber import WhisperTranscriber

logger = logging.getLogger("airi.stt")


class STTService:
    def __init__(
        self,
        config: STTConfig,
        loop: asyncio.AbstractEventLoop,
        get_speaker_name: Callable[[int], str],
    ) -> None:
        """
        get_speaker_name: tra display name từ speaker_id (Discord user id).
        Truyền vào từ core/bot.py vì chỉ bot mới có cache Member/User —
        giữ /stt không phụ thuộc trực tiếp vào discord.py/Pycord.
        """
        self._loop = loop
        self._get_speaker_name = get_speaker_name
        # Load model ngay lúc khởi tạo (không lazy) — tránh delay ở lượt
        # nói đầu tiên của người dùng.
        self._transcriber = WhisperTranscriber(config)

    async def transcribe(self, event: AudioChunkEvent) -> TranscriptEvent:
        """Chạy STT (CPU-bound) qua run_in_executor, không block event loop."""
        result = await self._loop.run_in_executor(
            None, self._transcriber.transcribe_pcm, event.pcm_bytes, event.sample_rate
        )
        transcript = TranscriptEvent(
            speaker_id=event.speaker_id,
            speaker_name=self._get_speaker_name(event.speaker_id),
            text=result.text,
            start_time=event.start_ts,
            end_time=event.end_ts,
            confidence=result.confidence,
        )
        logger.info(
            "Transcript speaker=%s (%s) conf=%.2f dur=%.0fms: %s",
            transcript.speaker_id,
            transcript.speaker_name,
            transcript.confidence,
            transcript.duration_ms,
            transcript.text or "<rỗng>",
        )
        return transcript
