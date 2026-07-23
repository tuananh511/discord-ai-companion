"""Wrapper quanh edge-tts (Microsoft Edge neural TTS, unofficial nhưng free,
không cần API key).

Quyết định P4: dùng edge-tts thay vì local model (Coqui/VITS...) vì:
- Giọng tiếng Việt neural sẵn có (vi-VN-HoaiMyNeural nữ, vi-VN-NamMinhNeural nam),
  chất lượng tốt hơn hẳn so với local model chưa fine-tune cho tiếng Việt.
- Miễn phí, không tốn quota — đúng Cost Strategy đã chốt ở P0.
- Cùng tinh thần với quyết định P3 (Gemini): ưu tiên chất lượng hội thoại
  hơn là local-first tuyệt đối — LLM đã là cloud call rồi, TTS cloud-free
  không phải trade-off mới.

I/O-bound (network call tới edge server), giống Gemini ở P3 — dùng async
native, KHÔNG cần run_in_executor.
"""
from __future__ import annotations

import logging
from pathlib import Path

import edge_tts

from config.loader import TTSConfig

logger = logging.getLogger("airi.tts")


class EdgeTTSClient:
    def __init__(self, config: TTSConfig) -> None:
        self._config = config

    async def synthesize_to_file(self, text: str, out_path: Path) -> Path:
        """Tổng hợp `text` thành audio, ghi ra `out_path` (mp3).

        edge-tts trả stream audio dạng mp3 — không cần convert thủ công,
        vì bước phát ra Discord (P4, core/voice_manager.py) dùng
        discord.FFmpegPCMAudio, tự decode + resample bất kỳ format nào
        FFmpeg đọc được (mp3 -> 48kHz stereo PCM), nên không cần resample
        bằng scipy như audio/resample.py ở chiều thu (P1).
        """
        out_path.parent.mkdir(parents=True, exist_ok=True)
        communicate = edge_tts.Communicate(
            text,
            voice=self._config.voice,
            rate=self._config.rate,
            pitch=self._config.pitch,
        )
        await communicate.save(str(out_path))
        logger.debug("TTS synthesize xong: %s -> %s", text[:50], out_path)
        return out_path
