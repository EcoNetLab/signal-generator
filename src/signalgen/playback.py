"""Playback on this machine's audio output (e.g. the sound card feeding the amplifier).

sounddevice is imported lazily so the rest of the package (and the API) works on
machines without PortAudio or an audio device.
"""

import os

import numpy as np

from .limits import SAMPLE_RATE, check_peak

DEVICE_ENV = "SIGNALGEN_OUTPUT_DEVICE"


class PlaybackError(RuntimeError):
    """Audio output is unavailable or failed."""


def _sd():
    try:
        import sounddevice
    except (ImportError, OSError) as exc:
        raise PlaybackError(f"audio output unavailable: {exc}") from exc
    return sounddevice


def default_device() -> int | str | None:
    """Output device from SIGNALGEN_OUTPUT_DEVICE (index or name), else the system default."""
    raw = os.environ.get(DEVICE_ENV)
    if not raw:
        return None
    return int(raw) if raw.isdigit() else raw


def list_devices() -> str:
    return str(_sd().query_devices())


def play(
    samples: np.ndarray,
    sample_rate: int = SAMPLE_RATE,
    *,
    device: int | str | None = None,
    blocking: bool = True,
) -> None:
    """Play mono samples. A new call replaces any playback in progress."""
    check_peak(samples)
    sd = _sd()
    try:
        sd.play(
            samples.astype(np.float32),
            sample_rate,
            device=device if device is not None else default_device(),
            blocking=blocking,
        )
    except Exception as exc:
        raise PlaybackError(f"playback failed: {exc}") from exc


def stop() -> None:
    _sd().stop()
