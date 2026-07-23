"""Conversation Manager (P5): nối TranscriptEvent (từ /stt, P2) qua buffer +
Decision Engine, chỉ gọi LLM (P3) khi Decision Engine trả True.

Đây là điểm mà bot.py trước đây (P3/P4) gọi Gemini cho MỌI transcript
không rỗng ("verify roundtrip") — từ P5 trở đi, ConversationManager thay
thế logic đó bằng quyết định thật.
"""
from __future__ import annotations

import logging

from conversation.buffer import ConversationBuffer
from conversation.decision_engine import DecisionEngine
from llm.events import LLMResponseEvent
from llm.service import LLMService
from stt.events import TranscriptEvent

logger = logging.getLogger("airi.conversation")


class ConversationManager:
    def __init__(
        self,
        llm_service: LLMService,
        buffer: ConversationBuffer,
        decision_engine: DecisionEngine,
    ) -> None:
        self._llm = llm_service
        self._buffer = buffer
        self._decision = decision_engine

    async def process(self, transcript: TranscriptEvent) -> LLMResponseEvent | None:
        """Trả về LLMResponseEvent nếu Airi quyết định trả lời, None nếu không.

        Luôn ghi transcript vào buffer trước (kể cả khi không trả lời) —
        để giữ context đầy đủ cho những lần quyết định trả lời sau đó.
        """
        self._buffer.add_user_turn(transcript)

        if not self._decision.should_respond(transcript):
            return None

        context = self._buffer.render_context()
        response = await self._llm.process(transcript, context=context)

        self._buffer.add_bot_turn(response.text)
        self._decision.mark_responded()
        return response
