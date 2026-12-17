"""Pure signal rendering: no audio devices, files or network."""

from collections.abc import Sequence

import numpy as np

from .limits import (
    FADE_S,
    FREQ_MAX_HZ,
    MAX_COMPONENTS,
    MIN_STEP_S,
    SAMPLE_RATE,
    SignalError,
    check_duration,
    check_peak,
    peak_limit,
)
from .tone import Sweep, Tone


def apply_fade(samples: np.ndarray, sample_rate: int, fade: float = FADE_S) -> np.ndarray:
    """Apply raised-cosine fade-in and fade-out in place and return the array."""
    n = min(int(round(fade * sample_rate)), samples.size // 2)
    if n > 0:
        ramp = 0.5 * (1 - np.cos(np.pi * np.arange(n) / n))
        samples[:n] *= ramp
        samples[-n:] *= ramp[::-1]
    return samples


def render_mix(
    tones: Sequence[Tone],
    duration: float,
    sample_rate: int = SAMPLE_RATE,
    *,
    normalize: bool = False,
    fade: float = FADE_S,
) -> np.ndarray:
    """Render the sum of ``tones`` as a float64 array.

    The result's peak never exceeds the configured peak limit. With ``normalize``
    the mixture is scaled so its peak equals the limit; without it, a mixture
    whose peak exceeds the limit raises ``SignalError``.
    """
    if not tones:
        raise SignalError("at least one tone is required")
    if len(tones) > MAX_COMPONENTS:
        raise SignalError(f"at most {MAX_COMPONENTS} tones are allowed")
    t = _time_axis(duration, sample_rate)
    samples = np.zeros(t.size)
    for tone in tones:
        samples += tone.amplitude * np.sin(2 * np.pi * tone.frequency * t + np.radians(tone.phase))
    return _finish(samples, sample_rate, fade, normalize)


def render_sweep(
    sweep: Sweep,
    duration: float,
    sample_rate: int = SAMPLE_RATE,
    *,
    normalize: bool = False,
    fade: float = FADE_S,
) -> np.ndarray:
    """Render a sine sweep from ``sweep.start`` to ``sweep.end`` Hz over ``duration``.

    Continuous, or stepped when ``sweep.steps`` is set. Peak handling is the same as
    ``render_mix``.
    """
    t = _time_axis(duration, sample_rate)
    f0, f1 = sweep.start, sweep.end
    # Phase is 2*pi times the integral of the instantaneous frequency.
    if sweep.steps is not None:
        if duration / sweep.steps < MIN_STEP_S:
            raise SignalError(
                f"{sweep.steps} steps in {duration:g} s is shorter than {MIN_STEP_S:g} s per step"
            )
        cycles = _stepped_cycles(sweep, t.size, sample_rate)
    elif sweep.law == "linear":
        cycles = f0 * t + (f1 - f0) * t**2 / (2 * duration)
    else:
        k = np.log(f1 / f0)
        cycles = f0 * duration / k * np.expm1(k * t / duration)
    samples = sweep.amplitude * np.sin(2 * np.pi * cycles)
    return _finish(samples, sample_rate, fade, normalize)


def step_frequencies(sweep: Sweep) -> np.ndarray:
    """The frequencies of a stepped sweep, from start to end inclusive."""
    if sweep.steps is None:
        raise SignalError("the sweep is continuous; it has no steps")
    x = np.arange(sweep.steps) / (sweep.steps - 1)
    if sweep.law == "linear":
        return sweep.start + (sweep.end - sweep.start) * x
    return sweep.start * (sweep.end / sweep.start) ** x


def _stepped_cycles(sweep: Sweep, n: int, sample_rate: int) -> np.ndarray:
    """Cycle count of a stepped sweep at each sample, continuous across step changes."""
    freqs = step_frequencies(sweep)
    bounds = np.round(np.arange(sweep.steps + 1) * n / sweep.steps).astype(np.int64)
    lengths = np.diff(bounds)
    # Each step starts from the cycles completed by all the steps before it.
    offsets = np.concatenate(([0.0], np.cumsum(freqs * lengths / sample_rate)[:-1]))
    within = np.arange(n) - np.repeat(bounds[:-1], lengths)
    return np.repeat(offsets, lengths) + np.repeat(freqs, lengths) * within / sample_rate


def _time_axis(duration: float, sample_rate: int) -> np.ndarray:
    if sample_rate <= 2 * FREQ_MAX_HZ:
        raise SignalError(f"sample rate {sample_rate} Hz must exceed {2 * FREQ_MAX_HZ:g} Hz")
    check_duration(duration)
    return np.arange(int(round(duration * sample_rate))) / sample_rate


def _finish(samples: np.ndarray, sample_rate: int, fade: float, normalize: bool) -> np.ndarray:
    """Fade, then scale to or check against the peak limit. Every renderer ends here."""
    apply_fade(samples, sample_rate, fade)
    limit = peak_limit()
    if normalize:
        peak = float(np.max(np.abs(samples)))
        if peak > 0:
            samples *= limit / peak
    check_peak(samples, limit)
    return samples


def render_tone(
    frequency: float,
    duration: float,
    amplitude: float = 0.05,
    phase: float = 0.0,
    sample_rate: int = SAMPLE_RATE,
) -> np.ndarray:
    """Render a single sine; a mixture of one tone."""
    return render_mix([Tone(frequency, amplitude, phase)], duration, sample_rate)
