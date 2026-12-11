import io
from pathlib import Path

import numpy as np
import soundfile as sf

from .limits import SAMPLE_RATE, check_peak

WAV_SUBTYPE = "PCM_24"


def write_wav(path: str | Path, samples: np.ndarray, sample_rate: int = SAMPLE_RATE) -> None:
    check_peak(samples)
    sf.write(str(path), samples, sample_rate, subtype=WAV_SUBTYPE)


def to_wav_bytes(samples: np.ndarray, sample_rate: int = SAMPLE_RATE) -> bytes:
    check_peak(samples)
    buffer = io.BytesIO()
    sf.write(buffer, samples, sample_rate, format="WAV", subtype=WAV_SUBTYPE)
    return buffer.getvalue()
