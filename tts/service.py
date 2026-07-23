"""Nối LLMResponseEvent (từ /llm, P3) -> Edge TTS -> SpeechEvent.

P4 scope: chỉ tổng hợp giọng nói và trả về đường dẫn file audio. Việc
phát ra voice channel là core/voice_manager.py (VoiceManager.speak).
Chưa có barge-in / ngắt lời (đó là P5 Decision Engine + P9 polish) —
mỗi SpeechEvent được phát tuần tự, chờ xong mới lấy cái tiếp theo.
"""
from __future__ import annotations

import logging
from pathlib import Path

from llm.events import LLMResponseEvent
from tts.edge_tts_client import EdgeTTSClient
from tts.events import SpeechEvent

logger = logging.getLogger("airi.tts")


class TTSService:
    def __init__(self, client: EdgeTTSClient, out_dir: Path) -> None:
        self._client = client
        self._out_dir = out_dir

    async def synthesize(self, response: LLMResponseEvent) -> SpeechEvent:
        t = response.transcript
        # Cùng pattern tên file với debug_utterances của P2/P3
        # (speaker_id_starttimestamp) để dễ đối chiếu wav/txt/response.txt/tts.mp3.
        out_path = self._out_dir / f"{t.speaker_id}_{t.start_time:.3f}.tts.mp3"
        audio_path = await self._client.synthesize_to_file(response.text, out_path)
        logger.info("TTS xong cho response: %s", response.text[:100])
        return SpeechEvent(response=response, audio_path=audio_path)
