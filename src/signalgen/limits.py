"""Signal limits and safety checks.

Every path that produces audio (WAV export, local playback, HTTP API) goes through
``check_peak`` so no signal above the configured peak can leave the package.
"""

import os

import numpy as np

FREQ_MIN_HZ = 10.0
FREQ_MAX_HZ = 500.0

# 48 kHz is the native rate of most sound cards (no OS resampling) and gives
# ~96 samples per cycle at the 500 Hz maximum.
SAMPLE_RATE = 48_000

MIN_DURATION_S = 0.1
DEFAULT_MAX_DURATION_S = 1200.0  # 20 minutes
MAX_COMPONENTS = 16

# Shortest step of a stepped sweep.
MIN_STEP_S = 1.0

# Raised-cosine fade at start and end, to avoid clicks.
FADE_S = 0.05

# 0.1 full scale (-20 dBFS), to protect the amplifier and shaker. Raise SIGNALGEN_PEAK_LIMIT
# (up to 1) only after checking the amplifier's input level and gain.
DEFAULT_PEAK_LIMIT = 0.1

PEAK_LIMIT_ENV = "SIGNALGEN_PEAK_LIMIT"
MAX_DURATION_ENV = "SIGNALGEN_MAX_DURATION"


class SignalError(ValueError):
    """A requested signal violates a limit."""


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    try:
        return float(raw)
    except ValueError as exc:
        raise SignalError(f"{name} must be a number, got {raw!r}") from exc


def peak_limit() -> float:
    """Maximum allowed absolute sample value, in full-scale units (0, 1]."""
    limit = _env_float(PEAK_LIMIT_ENV, DEFAULT_PEAK_LIMIT)
    if not 0 < limit <= 1:
        raise SignalError(f"{PEAK_LIMIT_ENV} must be in (0, 1], got {limit}")
    return limit


def max_duration() -> float:
    """Maximum allowed signal duration in seconds."""
    value = _env_float(MAX_DURATION_ENV, DEFAULT_MAX_DURATION_S)
    if value < MIN_DURATION_S:
        raise SignalError(f"{MAX_DURATION_ENV} must be at least {MIN_DURATION_S}, got {value}")
    return value


def check_frequency(frequency: float) -> None:
    if not FREQ_MIN_HZ <= frequency <= FREQ_MAX_HZ:
        raise SignalError(f"frequency {frequency} Hz is outside {FREQ_MIN_HZ:g}-{FREQ_MAX_HZ:g} Hz")


def check_duration(duration: float) -> None:
    upper = max_duration()
    if not MIN_DURATION_S <= duration <= upper:
        raise SignalError(f"duration {duration} s is outside {MIN_DURATION_S:g}-{upper:g} s")


def check_peak(samples: np.ndarray, limit: float | None = None) -> float:
    """Return the signal's peak; raise if it is not finite or exceeds the limit."""
    limit = peak_limit() if limit is None else limit
    if samples.size == 0:
        return 0.0
    if not np.all(np.isfinite(samples)):
        raise SignalError("signal contains non-finite samples")
    peak = float(np.max(np.abs(samples)))
    if peak > limit + 1e-9:
        raise SignalError(
            f"signal peak {peak:.3f} exceeds the limit {limit:.3f}; "
            "lower the amplitudes or enable normalize"
        )
    return peak


def describe() -> dict:
    """Current limits, as served to clients."""
    return {
        "frequency_min_hz": FREQ_MIN_HZ,
        "frequency_max_hz": FREQ_MAX_HZ,
        "sample_rate": SAMPLE_RATE,
        "duration_min_s": MIN_DURATION_S,
        "duration_max_s": max_duration(),
        "max_components": MAX_COMPONENTS,
        "peak_limit": peak_limit(),
        "fade_s": FADE_S,
        "step_min_s": MIN_STEP_S,
    }
