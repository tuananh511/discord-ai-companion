"""Buffer hội thoại ngắn hạn cho Conversation Manager (P5).

Theo Memory Phase 1 đã chốt: chỉ giữ short conversation buffer trong RAM,
KHÔNG có long-term memory / SQLite (đó là Phase 2, P7).

Buffer giữ cả lượt nói của user lẫn lượt trả lời của Airi, để LLM (P3)
có context — tránh lặp lại điều vừa nói, hiểu được câu trả lời trước đó
đang nói về ai/việc gì.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from stt.events import TranscriptEvent


@dataclass(frozen=True)
class ConversationTurn:
    speaker_name: str
    text: str
    is_bot: bool


class ConversationBuffer:
    def __init__(self, bot_name: str, max_turns: int) -> None:
        self._bot_name = bot_name
        self._turns: deque[ConversationTurn] = deque(maxlen=max_turns)

    def add_user_turn(self, transcript: TranscriptEvent) -> None:
        self._turns.append(
            ConversationTurn(transcript.speaker_name, transcript.text, is_bot=False)
        )

    def add_bot_turn(self, text: str) -> None:
        self._turns.append(ConversationTurn(self._bot_name, text, is_bot=True))

    def render_context(self) -> str:
        """Format buffer thành text đơn giản để nhét vào prompt Gemini.

        P5 chưa dùng structured chat history của SDK (multi-turn `contents`)
        — chỉ nối chuỗi "tên: câu nói" theo thứ tự thời gian, đơn giản và
        đủ dùng cho MVP. Có thể nâng cấp lên structured history sau nếu cần.
        """
        if not self._turns:
            return ""
        return "\n".join(f"{t.speaker_name}: {t.text}" for t in self._turns)
