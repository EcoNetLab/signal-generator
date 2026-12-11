import numpy as np
import pytest

from signalgen import SAMPLE_RATE, SignalError, Tone, render_mix, render_tone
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
    samples = render_mix([Tone(50, 0.2), Tone(120, 0.2)], duration=2.0)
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
        render_mix([Tone(50, 0.4), Tone(50, 0.4)], duration=1.0)


def test_normalize_scales_peak_to_limit():
    samples = render_mix([Tone(50, 0.4), Tone(50, 0.4)], duration=1.0, normalize=True)
    assert np.max(np.abs(samples)) == pytest.approx(DEFAULT_PEAK_LIMIT)


def test_peak_limit_from_environment(monkeypatch):
    monkeypatch.setenv(PEAK_LIMIT_ENV, "0.1")
    with pytest.raises(SignalError):
        render_tone(100, duration=1.0, amplitude=0.2)
    monkeypatch.setenv(PEAK_LIMIT_ENV, "1.5")
    with pytest.raises(SignalError, match=PEAK_LIMIT_ENV):
        render_tone(100, duration=1.0, amplitude=0.2)


def test_empty_mixture_is_rejected():
    with pytest.raises(SignalError):
        render_mix([], duration=1.0)
