"""Wrapper quanh faster-whisper.

Quyết định P2: CPU-only cho MVP, nhưng device/compute_type đọc từ config
nên chuyển sang GPU sau này không cần sửa code — chỉ đổi config.json.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from faster_whisper import WhisperModel

from config.loader import STTConfig


@dataclass(frozen=True)
class TranscriptionResult:
    text: str
    confidence: float


def _pcm16_to_float32(pcm_bytes: bytes) -> np.ndarray:
    """faster-whisper nhận input dạng float32 trong khoảng [-1, 1]."""
    int16 = np.frombuffer(pcm_bytes, dtype=np.int16)
    return int16.astype(np.float32) / 32768.0


class WhisperTranscriber:
    """Load model 1 lần lúc khởi tạo, dùng lại cho mọi utterance.

    transcribe_pcm() là hàm CPU-bound đồng bộ — theo threading model đã
    chốt ở P0, luôn phải được gọi qua run_in_executor từ code async,
    không gọi trực tiếp trong event loop chính. Việc executor hoá nằm ở
    STTService (stt/service.py), không nằm ở đây.
    """

    def __init__(self, config: STTConfig) -> None:
        self._config = config
        self._model = WhisperModel(
            config.model_size,
            device=config.device,
            compute_type=config.compute_type,
        )

    def transcribe_pcm(self, pcm_bytes: bytes, sample_rate: int) -> TranscriptionResult:
        if sample_rate != 16000:
            raise ValueError(
                f"WhisperTranscriber yêu cầu input 16kHz, nhận {sample_rate}Hz. "
                f"Audio phải được resample trước khi tới /stt (đã làm ở P1 /audio)."
            )

        audio = _pcm16_to_float32(pcm_bytes)
        segments, _info = self._model.transcribe(
            audio,
            language=self._config.language,
            # VAD đã cắt utterance ở P1 (webrtcvad) rồi, không cần VAD lần 2
            # bên trong Whisper — tránh cắt trùng làm mất từ ở đầu/cuối câu.
            vad_filter=False,
        )

        texts: list[str] = []
        confidences: list[float] = []
        for segment in segments:
            stripped = segment.text.strip()
            if not stripped:
                continue
            texts.append(stripped)
            # avg_logprob là log-probability (âm); exp() để ra một con số
            # 0-1 dễ dùng làm ngưỡng lọc ở Decision Engine (P5) sau này.
            confidences.append(float(np.exp(segment.avg_logprob)))

        text = " ".join(texts).strip()
        confidence = sum(confidences) / len(confidences) if confidences else 0.0
        return TranscriptionResult(text=text, confidence=confidence)
