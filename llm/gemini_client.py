"""Wrapper quanh Gemini API (google-genai SDK).

Quyết định P3: Gemini Flash làm model mặc định (theo Cost Strategy đã
chốt ở P0 — rẻ, đủ nhanh cho hội thoại). Gọi qua SDK async native
(client.aio) — đây là việc I/O-bound (network), KHÁC với STT (CPU-bound),
nên không cần run_in_executor.
"""
from __future__ import annotations

import logging

from google import genai

from config.loader import LLMConfig

logger = logging.getLogger("airi.llm")


class GeminiClient:
    def __init__(self, config: LLMConfig) -> None:
        self._config = config
        self._client = genai.Client(api_key=config.api_key)

    async def generate(self, prompt: str) -> str:
        """Gửi prompt tới Gemini, trả về text response.

        P3 chưa có system prompt/personality (đó là P6) hay conversation
        history (P5 Conversation Manager) — chỉ gửi prompt trần để verify
        roundtrip gọi API hoạt động đúng.
        """
        response = await self._client.aio.models.generate_content(
            model=self._config.model,
            contents=prompt,
        )
        text = (response.text or "").strip()
        return text
