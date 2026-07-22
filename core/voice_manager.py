from __future__ import annotations

import asyncio
from typing import Callable

import discord

from audio.events import AudioChunkEvent
from audio.sink import AiriSink
from config.loader import AudioConfig


class VoiceManager:
    """1 instance quản lý voice connection cho 1 guild tại 1 thời điểm.

    P1 scope: chỉ hỗ trợ 1 voice channel active. Multi-guild đồng thời để P9 (polish).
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
