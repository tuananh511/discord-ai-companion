"""Nối TranscriptEvent (từ /stt, P2) -> Gemini -> LLMResponseEvent.

P5: prompt gửi Gemini giờ dùng context từ ConversationBuffer (conversation/
buffer.py) khi có, thay vì chỉ gửi trần transcript.text như P3 — cho LLM
thấy được vài lượt hội thoại gần nhất, không chỉ câu nói cuối cùng.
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

    async def process(self, transcript: TranscriptEvent, context: str = "") -> LLMResponseEvent:
        # context (nếu có) đã là buffer hội thoại render sẵn, kết thúc bằng
        # chính dòng transcript hiện tại (xem ConversationBuffer.render_context)
        # -> dùng thẳng làm prompt, không nối thêm transcript.text lần nữa.
        prompt = context if context else transcript.text
        text = await self._client.generate(prompt)
        logger.info(
            "LLM response cho %s (%s): %s",
            transcript.speaker_name,
            transcript.text,
            text[:200],
        )
        return LLMResponseEvent(transcript=transcript, text=text)
