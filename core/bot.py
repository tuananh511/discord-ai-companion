from __future__ import annotations

import asyncio
import logging
from pathlib import Path

import discord

from audio.events import AudioChunkEvent
from audio.wav_writer import save_debug_wav
from config.loader import AppConfig
from core.voice_manager import VoiceManager
from llm.debug import save_debug_response
from llm.events import LLMResponseEvent
from llm.gemini_client import GeminiClient
from llm.service import LLMService
from stt.debug import save_debug_transcript
from stt.events import TranscriptEvent
from stt.service import STTService

logger = logging.getLogger("airi.core")

DEBUG_WAV_DIR = "debug_utterances"


class AiriBot(discord.Bot):
    """P3 scope: join/leave voice, nhận audio theo utterance, chạy STT, rồi
    gọi Gemini cho mọi transcript không rỗng (verify roundtrip, CHƯA có
    Decision Engine — đó là P5). Chưa nói ra được voice — TTS là P4.
    """

    def __init__(self, config: AppConfig) -> None:
        intents = discord.Intents.default()
        intents.voice_states = True
        intents.message_content = True
        super().__init__(intents=intents)

        self.config = config
        self.utterance_queue: asyncio.Queue[AudioChunkEvent] = asyncio.Queue()
        self.transcript_queue: asyncio.Queue[TranscriptEvent] = asyncio.Queue()
        self.llm_response_queue: asyncio.Queue[LLMResponseEvent] = asyncio.Queue()
        self.voice_manager: VoiceManager | None = None
        self.stt_service: STTService | None = None
        self.llm_service: LLMService | None = None

    async def setup_hook(self) -> None:
        loop = asyncio.get_running_loop()

        def on_utterance(event: AudioChunkEvent) -> None:
            # Sink.write() chạy ở thread khác event loop chính -> phải
            # schedule threadsafe khi đẩy vào asyncio.Queue.
            loop.call_soon_threadsafe(self.utterance_queue.put_nowait, event)

        self.voice_manager = VoiceManager(self.config.audio, on_utterance)
        # Load model ở setup_hook (không phải __init__) để không block trước
        # khi event loop chạy — WhisperModel() có thể mất vài giây.
        self.stt_service = STTService(
            self.config.stt, loop, get_speaker_name=self._get_speaker_name
        )
        self.llm_service = LLMService(GeminiClient(self.config.llm))
        self.loop.create_task(self._consume_utterances())

    def _get_speaker_name(self, speaker_id: int) -> str:
        user = self.get_user(speaker_id)
        if user is not None:
            return user.display_name
        return str(speaker_id)

    async def _consume_utterances(self) -> None:
        """Pipeline P3: AudioChunkEvent -> STT -> TranscriptEvent -> Gemini
        -> LLMResponseEvent.

        Gọi LLM cho MỌI transcript không rỗng — đây chỉ là verify roundtrip,
        chưa phải logic "có nên trả lời" thật (Decision Engine ở P5).
        LLMResponseEvent hiện chỉ log + ghi debug; P4 (TTS) sẽ là bên tiêu
        thụ thật để phát ra voice.
        """
        assert self.stt_service is not None
        assert self.llm_service is not None
        debug_dir = Path(DEBUG_WAV_DIR)
        while True:
            audio_event = await self.utterance_queue.get()

            if self.config.stt.debug_utterances_enabled:
                save_debug_wav(audio_event, debug_dir)

            transcript = await self.stt_service.transcribe(audio_event)

            if self.config.stt.debug_utterances_enabled:
                save_debug_transcript(transcript, debug_dir)

            await self.transcript_queue.put(transcript)

            if not transcript.text:
                continue

            try:
                response = await self.llm_service.process(transcript)
            except Exception:
                logger.exception("Gemini call thất bại cho transcript: %s", transcript.text)
                continue

            if self.config.llm.debug_responses_enabled:
                save_debug_response(response, debug_dir)

            await self.llm_response_queue.put(response)

    async def on_ready(self) -> None:
        logger.info("Airi đã online: %s", self.user)


def build_bot(config: AppConfig) -> AiriBot:
    bot = AiriBot(config)

    @bot.command(description="Airi tham gia voice channel hiện tại của bạn")
    async def join(ctx: discord.ApplicationContext) -> None:
        if ctx.author.voice is None or ctx.author.voice.channel is None:
            await ctx.respond("Bạn cần đang ở trong 1 voice channel trước.")
            return
        assert bot.voice_manager is not None
        await bot.voice_manager.join(ctx.author.voice.channel)
        await ctx.respond(f"Đã join {ctx.author.voice.channel.name}.")

    @bot.command(description="Airi rời voice channel")
    async def leave(ctx: discord.ApplicationContext) -> None:
        assert bot.voice_manager is not None
        await bot.voice_manager.leave()
        await ctx.respond("Đã leave voice.")

    return bot
