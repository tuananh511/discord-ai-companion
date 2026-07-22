"""Resample audio. Không dùng audioop vì bị deprecate/xoá ở Python 3.13+."""
from __future__ import annotations

import numpy as np
from scipy.signal import resample_poly


def stereo_to_mono(pcm_stereo: bytes) -> np.ndarray:
    """PCM 16-bit stereo bytes -> mảng int16 mono (trung bình 2 kênh)."""
    samples = np.frombuffer(pcm_stereo, dtype=np.int16).reshape(-1, 2)
    mono = samples.mean(axis=1).astype(np.int16)
    return mono


def resample_pcm(mono_int16: np.ndarray, orig_rate: int, target_rate: int) -> bytes:
    """Resample mảng int16 mono từ orig_rate -> target_rate, trả về bytes PCM 16-bit."""
    if orig_rate == target_rate:
        return mono_int16.tobytes()

    # resample_poly cần tỉ lệ nguyên đơn giản hoá qua gcd
    from math import gcd

    g = gcd(orig_rate, target_rate)
    up = target_rate // g
    down = orig_rate // g

    # resample_poly làm việc tốt hơn trên float, convert rồi convert lại int16
    float_samples = mono_int16.astype(np.float32)
    resampled = resample_poly(float_samples, up, down)
    resampled = np.clip(resampled, -32768, 32767).astype(np.int16)
    return resampled.tobytes()
