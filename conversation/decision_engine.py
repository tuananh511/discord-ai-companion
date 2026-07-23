"""Decision Engine (P5): quyết định True/False "có nên trả lời không".

Theo kiến trúc đã chốt ở P0 (STT -> Conversation Manager -> Decision Engine
-> nếu True thì mới gọi LLM). Rule-based đơn giản, KHÔNG gọi LLM để ra
quyết định — giữ đúng Cost Strategy (chỉ gọi LLM khi thật sự cần) và
Non-goal "AI luôn luôn trả lời / tranh quyền nói".

P5 chưa có personality-aware timing (đó là P6) — 2 rule đơn giản:
1. Được gọi tên (mention bot_name) -> trả lời (nếu qua cooldown).
2. Ngẫu nhiên với xác suất thấp -> thỉnh thoảng tự nhiên chen vào, đúng
   tinh thần "Trong voice có thêm một người" ở Vision.
Cooldown áp dụng cho cả 2 rule để không trả lời dồn dập.
"""
from __future__ import annotations

import logging
import random
import time

from config.loader import ConversationConfig
from stt.events import TranscriptEvent

logger = logging.getLogger("airi.conversation")


class DecisionEngine:
    def __init__(self, config: ConversationConfig) -> None:
        self._config = config
        self._last_response_ts: float = 0.0

    def should_respond(self, transcript: TranscriptEvent) -> bool:
        now = time.monotonic()
        cooldown_ok = (now - self._last_response_ts) >= self._config.cooldown_seconds
        if not cooldown_ok:
            return False

        mentioned = self._config.bot_name.lower() in transcript.text.lower()
        if mentioned:
            logger.debug("Decision: trả lời vì được gọi tên (%s)", transcript.text)
            return True

        chime_in = random.random() < self._config.chime_in_probability
        if chime_in:
            logger.debug("Decision: chime-in ngẫu nhiên (%s)", transcript.text)
        return chime_in

    def mark_responded(self) -> None:
        self._last_response_ts = time.monotonic()
