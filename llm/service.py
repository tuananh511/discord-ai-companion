"""Nối TranscriptEvent (từ /stt, P2) -> Gemini -> LLMResponseEvent.

P3 scope: verify roundtrip gọi Gemini hoạt động đúng. CHƯA có logic
"có nên trả lời không" (Decision Engine, P5) — bot.py hiện gọi LLM cho
mọi transcript không rỗng, chỉ để test pipeline.
"""
from __future__ import annotations

import logging

from llm.events import LLMResponseEvent
from llm.gemini_client import GeminiClient
from stt.events import TranscriptEvent

logger = logging.getLogger("airi.llm")


class LLMService:
    def __init__(self, client: GeminiClient) -> None:
        self._client = client

    async def process(self, transcript: TranscriptEvent) -> LLMResponseEvent:
        text = await self._client.generate(transcript.text)
        logger.info(
            "LLM response cho %s (%s): %s",
            transcript.speaker_name,
            transcript.text,
            text[:200],
        )
        return LLMResponseEvent(transcript=transcript, text=text)
