import numpy as np
import pytest

from signalgen import (
    SAMPLE_RATE,
    SignalError,
    Sweep,
    Tone,
    render_mix,
    render_sweep,
    render_tone,
    step_frequencies,
)
from signalgen.limits import DEFAULT_PEAK_LIMIT, PEAK_LIMIT_ENV


def spectrum_peaks(samples, sample_rate, count):
    spectrum = np.abs(np.fft.rfft(samples))
    freqs = np.fft.rfftfreq(samples.size, 1 / sample_rate)
    return sorted(freqs[np.argsort(spectrum)[-count:]])


def test_single_tone_frequency_and_length():
    samples = render_tone(250, duration=2.0)
    assert samples.size == 2 * SAMPLE_RATE
    assert spectrum_peaks(samples, SAMPLE_RATE, 1) == pytest.approx([250], abs=0.5)


def test_mixture_contains_each_component():
    samples = render_mix([Tone(50, 0.04), Tone(120, 0.04)], duration=2.0)
    assert spectrum_peaks(samples, SAMPLE_RATE, 2) == pytest.approx([50, 120], abs=0.5)


def test_fade_starts_and_ends_at_zero():
    samples = render_tone(100, duration=1.0, phase=90)
    assert samples[0] == pytest.approx(0, abs=1e-12)
    assert abs(samples[-1]) < 1e-3


@pytest.mark.parametrize("frequency", [9.9, 500.1, -10])
def test_frequency_outside_range_is_rejected(frequency):
    with pytest.raises(SignalError):
        Tone(frequency)


@pytest.mark.parametrize("amplitude", [-0.1, 1.1, float("nan")])
def test_amplitude_outside_range_is_rejected(amplitude):
    with pytest.raises(SignalError):
        Tone(100, amplitude)


@pytest.mark.parametrize("duration", [0, 0.05, 10_000, float("nan")])
def test_duration_outside_range_is_rejected(duration):
    with pytest.raises(SignalError):
        render_tone(100, duration=duration)


def test_mixture_over_peak_limit_is_rejected():
    with pytest.raises(SignalError, match="exceeds the limit"):
        render_mix([Tone(50, 0.6), Tone(50, 0.6)], duration=1.0)


def test_normalize_scales_peak_to_limit():
    samples = render_mix([Tone(50, 0.6), Tone(50, 0.6)], duration=1.0, normalize=True)
    assert np.max(np.abs(samples)) == pytest.approx(DEFAULT_PEAK_LIMIT)


def test_peak_limit_from_environment(monkeypatch):
    monkeypatch.setenv(PEAK_LIMIT_ENV, "0.05")  # below the default, so 0.08 is rejected only here
    with pytest.raises(SignalError):
        render_tone(100, duration=1.0, amplitude=0.08)
    monkeypatch.setenv(PEAK_LIMIT_ENV, "1.5")
    with pytest.raises(SignalError, match=PEAK_LIMIT_ENV):
        render_tone(100, duration=1.0, amplitude=0.2)


def test_empty_mixture_is_rejected():
    with pytest.raises(SignalError):
        render_mix([], duration=1.0)


def dominant_frequency(samples, sample_rate, at, window=0.2):
    """Strongest frequency in a Hann-windowed slice centred at ``at`` seconds."""
    n = int(window * sample_rate)
    start = int(at * sample_rate) - n // 2
    chunk = samples[start : start + n] * np.hanning(n)
    padded = np.fft.rfft(chunk, 16 * n)  # zero-pad for a finer frequency grid
    return np.fft.rfftfreq(16 * n, 1 / sample_rate)[np.argmax(np.abs(padded))]


@pytest.mark.parametrize(
    ("law", "start", "end", "expected"),
    [
        # Instantaneous frequency at 10 %, 50 % and 90 % of a 10 s sweep.
        ("log", 20, 500, [20 * 25**0.1, 20 * 25**0.5, 20 * 25**0.9]),
        ("linear", 20, 500, [68, 260, 452]),
        ("log", 400, 50, [400 * 0.125**0.1, 400 * 0.125**0.5, 400 * 0.125**0.9]),
    ],
)
def test_sweep_instantaneous_frequency(law, start, end, expected):
    duration = 10.0
    samples = render_sweep(Sweep(start, end, 0.08, law), duration)
    assert samples.size == duration * SAMPLE_RATE
    measured = [dominant_frequency(samples, SAMPLE_RATE, x * duration) for x in (0.1, 0.5, 0.9)]
    # A 0.2 s window smears a moving frequency a little; allow 2 %.
    assert measured == pytest.approx(expected, rel=0.02)


def test_sweep_peak_and_fade():
    samples = render_sweep(Sweep(20, 500, 0.08), duration=2.0)
    assert np.max(np.abs(samples)) == pytest.approx(0.08, abs=1e-3)
    assert samples[0] == pytest.approx(0, abs=1e-12)
    assert abs(samples[-1]) < 1e-3


def test_sweep_over_peak_limit_is_rejected_unless_normalized(monkeypatch):
    monkeypatch.setenv(PEAK_LIMIT_ENV, "0.5")  # explicit, independent of the default
    with pytest.raises(SignalError, match="exceeds the limit"):
        render_sweep(Sweep(20, 500, 0.8), duration=1.0)
    samples = render_sweep(Sweep(20, 500, 0.8), duration=1.0, normalize=True)
    assert np.max(np.abs(samples)) == pytest.approx(0.5)


def test_sweep_duration_is_checked():
    with pytest.raises(SignalError):
        render_sweep(Sweep(20, 500), duration=10_000)


@pytest.mark.parametrize(
    "args",
    [(100, 100), (5, 500), (20, 501), (20, 500, 1.5), (20, 500, 0.4, "cubic")],
)
def test_invalid_sweep_is_rejected(args):
    with pytest.raises(SignalError):
        Sweep(*args)


@pytest.mark.parametrize(
    ("law", "expected"),
    [
        ("linear", [20, 140, 260, 380, 500]),
        ("log", [20 * 25 ** (i / 4) for i in range(5)]),
    ],
)
def test_stepped_sweep_holds_each_frequency(law, expected):
    sweep = Sweep(20, 500, 0.08, law, steps=5)
    assert step_frequencies(sweep) == pytest.approx(expected)
    samples = render_sweep(sweep, duration=5.0)
    assert samples.size == 5 * SAMPLE_RATE
    # Middle 0.5 s of each 1 s step: away from the changes and the fades.
    measured = [dominant_frequency(samples, SAMPLE_RATE, at=i + 0.5, window=0.5) for i in range(5)]
    assert measured == pytest.approx(expected, rel=0.005)


@pytest.mark.parametrize("steps", [2, 7, 10])
def test_stepped_sweep_is_phase_continuous(steps):
    amplitude = 0.08
    samples = render_sweep(Sweep(50, 500, amplitude, "linear", steps=steps), duration=10.0)
    # A sine at f can change by at most 2*pi*f*A/sr between samples; a jump would exceed it.
    bound = 2 * np.pi * 500 * amplitude / SAMPLE_RATE
    assert np.max(np.abs(np.diff(samples))) <= bound * 1.001


def test_stepped_sweep_down_and_step_lengths():
    samples = render_sweep(Sweep(400, 100, 0.08, "linear", steps=3), duration=3.0)
    # 144000 samples in 3 steps of 48000; FFT the middle of each step.
    measured = [dominant_frequency(samples, SAMPLE_RATE, at=0.5 + i, window=0.5) for i in range(3)]
    assert measured == pytest.approx([400, 250, 100], rel=0.005)


@pytest.mark.parametrize("steps", [1, 0, -3, 2.5, True])
def test_invalid_steps_are_rejected(steps):
    with pytest.raises(SignalError, match="steps"):
        Sweep(20, 500, steps=steps)


def test_steps_shorter_than_minimum_are_rejected():
    with pytest.raises(SignalError, match="per step"):
        render_sweep(Sweep(20, 500, steps=11), duration=10.0)
    render_sweep(Sweep(20, 500, steps=10), duration=10.0)  # exactly 1 s per step is fine


def test_step_frequencies_needs_steps():
    with pytest.raises(SignalError):
        step_frequencies(Sweep(20, 500))
