from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path

import discord

from audio.events import AudioChunkEvent
from audio.wav_writer import save_debug_wav
from config.loader import AppConfig
from conversation.buffer import ConversationBuffer
from conversation.decision_engine import DecisionEngine
from conversation.manager import ConversationManager
from core.voice_manager import VoiceManager
from llm.debug import save_debug_response
from llm.events import LLMResponseEvent
from llm.gemini_client import GeminiClient
from llm.service import LLMService
from stt.debug import save_debug_transcript
from stt.events import TranscriptEvent
from stt.service import STTService
from tts.edge_tts_client import EdgeTTSClient
from tts.service import TTSService

logger = logging.getLogger("airi.core")

DEBUG_WAV_DIR = "debug_utterances"


class AiriBot(discord.Bot):
    """P5 scope: join/leave voice, nhận audio theo utterance, chạy STT, đưa
    qua Conversation Manager (buffer hội thoại + Decision Engine — quyết
    định có nên trả lời không, KHÔNG còn gọi Gemini cho mọi câu như P3/P4
    nữa), rồi nếu quyết định trả lời: gọi Gemini, tổng hợp giọng bằng
    edge-tts, phát ra voice channel. Sequential, chưa hỗ trợ ngắt lời/
    barge-in (để P9).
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
        self.tts_service: TTSService | None = None
        self.conversation_manager: ConversationManager | None = None

    async def start(self, token: str, *, reconnect: bool = True) -> None:  # type: ignore[override]
        # py-cord (khác discord.py) KHÔNG có hook `setup_hook` — nó không
        # bao giờ được framework tự gọi. Phải tự override start() để chạy
        # init trước khi login+connect, giữ đúng ý định ban đầu (services
        # sẵn sàng trước khi nhận event/command).
        await self._airi_setup()
        await super().start(token, reconnect=reconnect)

    async def _airi_setup(self) -> None:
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
        self.conversation_manager = ConversationManager(
            self.llm_service,
            ConversationBuffer(
                self.config.conversation.bot_name,
                self.config.conversation.buffer_max_turns,
            ),
            DecisionEngine(self.config.conversation),
        )
        self.tts_service = TTSService(
            EdgeTTSClient(self.config.tts), Path(DEBUG_WAV_DIR)
        )
        self.loop.create_task(self._consume_utterances())
        self.loop.create_task(self._consume_llm_responses())

    def _get_speaker_name(self, speaker_id: int) -> str:
        user = self.get_user(speaker_id)
        if user is not None:
            return user.display_name
        return str(speaker_id)

    async def _consume_utterances(self) -> None:
        """Pipeline P5: AudioChunkEvent -> STT -> TranscriptEvent ->
        Conversation Manager (buffer + Decision Engine) -> [nếu quyết định
        trả lời] Gemini -> LLMResponseEvent.

        Conversation Manager tự quyết định có nên trả lời không (trả về
        None nếu không) — không còn gọi Gemini cho mọi transcript như
        P3/P4 nữa. LLMResponseEvent (khi có) được đẩy vào llm_response_queue,
        tiêu thụ bởi _consume_llm_responses() (P4) để tổng hợp giọng + phát
        ra voice.
        """
        assert self.stt_service is not None
        assert self.conversation_manager is not None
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
                response = await self.conversation_manager.process(transcript)
            except Exception:
                logger.exception("Gemini call thất bại cho transcript: %s", transcript.text)
                continue

            if response is None:
                # Decision Engine quyết định không trả lời câu này.
                continue

            if self.config.llm.debug_responses_enabled:
                save_debug_response(response, debug_dir)

            await self.llm_response_queue.put(response)

    async def _consume_llm_responses(self) -> None:
        """Pipeline P4: LLMResponseEvent -> TTS (edge-tts) -> speak ra voice.

        Task riêng, tách khỏi _consume_utterances (đúng kiến trúc event-based
        đã chốt ở P0: module giao tiếp qua queue, không gọi thẳng nhau).
        Tuần tự — chờ 1 câu phát xong mới tổng hợp/phát câu tiếp theo, chưa
        có barge-in (P5/P9). Lỗi TTS hoặc phát audio được catch + log,
        không crash cả pipeline (cùng cách xử lý lỗi như Gemini ở P3).
        """
        assert self.tts_service is not None
        while True:
            response = await self.llm_response_queue.get()

            try:
                speech = await self.tts_service.synthesize(response)
            except Exception:
                logger.exception("TTS thất bại cho response: %s", response.text)
                continue

            assert self.voice_manager is not None
            try:
                await self.voice_manager.speak(speech.audio_path)
            except Exception:
                logger.exception("Phát audio thất bại: %s", speech.audio_path)
            finally:
                if not self.config.tts.debug_audio_enabled:
                    try:
                        os.remove(speech.audio_path)
                    except OSError:
                        pass

    async def on_ready(self) -> None:
        logger.info("Airi đã online: %s", self.user)


def build_bot(config: AppConfig) -> AiriBot:
    bot = AiriBot(config)

    @bot.command(description="Airi tham gia voice channel hiện tại của bạn")
    async def join(ctx: discord.ApplicationContext) -> None:
        if ctx.author.voice is None or ctx.author.voice.channel is None:
            await ctx.respond("Bạn cần đang ở trong 1 voice channel trước.")
            return
        # channel.connect() (voice websocket + UDP handshake) thường mất
        # >3s, vượt quá thời gian Discord cho phép ack 1 interaction ->
        # phải defer() ngay để tránh báo "The application did not respond".
        await ctx.defer()
        assert bot.voice_manager is not None
        await bot.voice_manager.join(ctx.author.voice.channel)
        await ctx.respond(f"Đã join {ctx.author.voice.channel.name}.")

    @bot.command(description="Airi rời voice channel")
    async def leave(ctx: discord.ApplicationContext) -> None:
        await ctx.defer()
        assert bot.voice_manager is not None
        await bot.voice_manager.leave()
        await ctx.respond("Đã leave voice.")

    return bot
