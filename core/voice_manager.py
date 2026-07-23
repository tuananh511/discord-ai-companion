from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Callable

import discord

from audio.events import AudioChunkEvent
from audio.sink import AiriSink
from config.loader import AudioConfig

logger = logging.getLogger("airi.core")


class VoiceManager:
    """1 instance quản lý voice connection cho 1 guild tại 1 thời điểm.

    P1 scope: chỉ hỗ trợ 1 voice channel active. Multi-guild đồng thời để P9 (polish).
    P4: thêm speak() để phát audio TTS ra voice channel.
    """

    def __init__(self, audio_cfg: AudioConfig, on_utterance: Callable[[AudioChunkEvent], None]) -> None:
        self._audio_cfg = audio_cfg
        self._on_utterance = on_utterance
        self._voice_client: discord.VoiceClient | None = None
        self._sink: AiriSink | None = None

    @property
    def is_connected(self) -> bool:
        return self._voice_client is not None and self._voice_client.is_connected()

    async def join(self, channel: discord.VoiceChannel) -> None:
        if self.is_connected:
            await self.leave()

        self._voice_client = await channel.connect()
        loop = asyncio.get_running_loop()
        self._sink = AiriSink(self._audio_cfg, self._on_utterance, loop)
        # finished_callback bắt buộc theo API của Pycord recording, không cần logic đặc biệt ở P1
        self._voice_client.start_recording(self._sink, self._on_recording_finished)

    async def leave(self) -> None:
        if self._voice_client is None:
            return
        if self._voice_client.recording:
            self._voice_client.stop_recording()
        await self._voice_client.disconnect()
        self._voice_client = None
        self._sink = None

    async def _on_recording_finished(self, sink: AiriSink, *args) -> None:
        sink.cleanup()

    async def speak(self, audio_path: Path) -> None:
        """Phát 1 file audio (mp3, từ /tts P4) ra voice channel hiện tại.

        Dùng discord.FFmpegPCMAudio thay vì tự resample bằng scipy như
        chiều thu ở P1 — FFmpeg tự decode mp3 và encode ra 48kHz stereo
        PCM mà Discord cần, không phải tự viết lại logic đó.

        Chờ phát xong mới return (dùng asyncio.Event, set trong callback
        `after` — callback này chạy trên thread khác của discord.py/pycord
        player nên phải set threadsafe). P4 chưa có barge-in: nếu đang
        phát mà có SpeechEvent mới tới, TTSService/bot.py phải tự chờ
        (queue tuần tự) — VoiceManager không tự ngắt audio đang phát.
        """
        if not self.is_connected:
            logger.warning("speak() gọi khi chưa join voice, bỏ qua: %s", audio_path)
            return
        assert self._voice_client is not None

        loop = asyncio.get_running_loop()
        done = asyncio.Event()

        def _after(error: Exception | None) -> None:
            if error is not None:
                logger.error("Lỗi khi phát audio %s: %s", audio_path, error)
            loop.call_soon_threadsafe(done.set)

        source = discord.FFmpegPCMAudio(str(audio_path))
        self._voice_client.play(source, after=_after)
        await done.wait()
