"""Load config.json cho toàn bộ project.

Theo quyết định P0: config dạng JSON, không dùng UI cấu hình.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

DEFAULT_CONFIG_PATH = Path(__file__).parent / "config.json"


@dataclass
class AudioConfig:
    input_sample_rate: int = 48000
    target_sample_rate: int = 16000
    channels_in: int = 2
    vad_aggressiveness: int = 2
    silence_ms_to_end_utterance: int = 700
    min_utterance_ms: int = 250


@dataclass
class DiscordConfig:
    bot_token: str = ""
    guild_id: int | None = None
    voice_channel_id: int | None = None


@dataclass
class STTConfig:
    # Theo quyết định P2: base là mặc định, đổi qua small/medium chỉ bằng
    # sửa config.json, không cần sửa code.
    model_size: str = "base"
    device: str = "cpu"  # MVP CPU-only; "cuda" dùng được sau mà không đổi code.
    compute_type: str = "int8"  # int8 hợp với CPU; "float16" nếu chuyển sang GPU.
    language: str = "vi"
    debug_utterances_enabled: bool = True  # giữ bật trong lúc dev, quyết định tắt sau


@dataclass
class LLMConfig:
    # Theo Cost Strategy đã chốt ở P0: Gemini Flash làm mặc định (rẻ, đủ nhanh).
    api_key: str = ""
    model: str = "gemini-3.5-flash-lite"
    debug_responses_enabled: bool = True


@dataclass
class TTSConfig:
    # Theo quyết định P4: edge-tts, giọng nữ tiếng Việt mặc định.
    # Đổi voice qua config.json, không cần sửa code (cùng tinh thần STT/LLM).
    voice: str = "vi-VN-HoaiMyNeural"
    rate: str = "+0%"
    pitch: str = "+0Hz"
    # True: giữ lại file audio đã tổng hợp trong debug_utterances/ để nghe lại.
    # False: xoá ngay sau khi phát xong (production).
    debug_audio_enabled: bool = True


@dataclass
class ConversationConfig:
    # Theo quyết định P5: bot_name dùng để Decision Engine phát hiện mention,
    # đồng thời dùng làm nhãn "người nói" của Airi trong ConversationBuffer.
    bot_name: str = "Airi"
    buffer_max_turns: int = 20
    cooldown_seconds: float = 15.0
    # Xác suất chime-in ngẫu nhiên khi KHÔNG được gọi tên (mỗi transcript
    # không rỗng, sau khi qua cooldown). Thấp vì Non-goal "AI luôn luôn trả lời".
    chime_in_probability: float = 0.05


@dataclass
class AppConfig:
    discord: DiscordConfig
    audio: AudioConfig
    stt: STTConfig
    llm: LLMConfig
    tts: TTSConfig
    conversation: ConversationConfig


def load_config(path: Path | None = None) -> AppConfig:
    """Đọc config.json. Nếu chưa có file thật, copy từ config.example.json trước."""
    cfg_path = path or DEFAULT_CONFIG_PATH
    if not cfg_path.exists():
        raise FileNotFoundError(
            f"Không tìm thấy {cfg_path}. "
            f"Copy config.example.json thành config.json và điền bot_token trước."
        )

    with open(cfg_path, "r", encoding="utf-8") as f:
        raw = json.load(f)

    return AppConfig(
        discord=DiscordConfig(**raw.get("discord", {})),
        audio=AudioConfig(**raw.get("audio", {})),
        stt=STTConfig(**raw.get("stt", {})),
        llm=LLMConfig(**raw.get("llm", {})),
        tts=TTSConfig(**raw.get("tts", {})),
        conversation=ConversationConfig(**raw.get("conversation", {})),
    )
