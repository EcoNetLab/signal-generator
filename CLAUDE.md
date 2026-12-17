# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Purpose

`signalgen` generates sine waves, sine mixtures and sine sweeps (10–500 Hz) that are fed into an amplifier. It is used through a Python API, a CLI, a FastAPI server, and a static web page served by that server. Output safety (peak limiting) matters more than features. Never add an output path that bypasses `check_peak`.

## Commands

```bash
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'   # setup (local playback needs libportaudio2)
.venv/bin/pytest                                             # all tests
.venv/bin/pytest tests/test_generate.py::test_normalize_scales_peak_to_limit   # one test
.venv/bin/ruff check . && .venv/bin/ruff format .           # lint + format (line length 100)
.venv/bin/signalgen serve                                    # page + API on 127.0.0.1:8000, docs at /docs
.venv/bin/signalgen wav 50:0.06 120:0.03 -d 2 -o out.wav     # tones are FREQ[:AMP[:PHASE_DEG]]
.venv/bin/signalgen wav --sweep 20:500:0.08 --law log -d 10 -o sweep.wav   # sweep instead of tones
.venv/bin/signalgen wav --sweep 20:500:0.08 --steps 20 -d 20 -o steps.wav # stepped sine, 1 s per step
```

Don't run `signalgen play`, `/api/play`, `/api/sweeps/play` or `examples/sine_tone.py` without asking. They produce real sound on the machine, which may be connected to the amplifier.

## Architecture

The rule is that rendering is pure and every interface shares it:

- `limits.py` is the single source of truth for bounds: frequency, sample rate (48 kHz), duration, component count, minimum step length (1 s), fade and peak limit. `SIGNALGEN_PEAK_LIMIT` (default 0.1, i.e. −20 dBFS) and `SIGNALGEN_MAX_DURATION` (default 1200 s, i.e. 20 min) are read at call time, not import time, so tests can monkeypatch them. `limits.describe()` feeds `GET /api/limits`, which the web page uses to set its form bounds. Change a limit here, not in the JS or the schemas.
- `tone.py` holds `Tone` and `Sweep` (log or linear law), both validated on construction. `Sweep.steps` (None or N ≥ 2) makes it a stepped sine: N frequencies, each held for duration / N, with `law` setting their spacing. `generate.render_mix` sums tones and `render_sweep` integrates the sweep's instantaneous frequency into phase; for steps, `_stepped_cycles` carries the phase across each change so there is no sample jump. Both end in `_finish`, which applies the raised-cosine fade, then either scales the peak to the limit (`normalize=True`) or raises `SignalError` if the peak exceeds it. Any new renderer must end in `_finish` too. `render_tone` is a mix of one tone.
- `export.py` (24-bit WAV via soundfile) and `playback.py` (sounddevice) call `check_peak` again before any audio leaves the package. `playback` imports sounddevice lazily, so the API and tests work without PortAudio. Its errors are `PlaybackError`.
- `api/`: `schemas.py` gives fast field-level 422s, but duration's upper bound and the signal peak are only enforced by the renderers. Mixtures use `/api/signals/{preview,wav}` and `/api/play`; sweeps use `/api/sweeps/{preview,wav,play}`. `app.py` maps `SignalError` to 422 and `PlaybackError` to 503. Play is non-blocking, and a new play replaces any current one.
- `web/` (inside the package so it ships with it) is vanilla JS with no build step. It is served at `/` and `/static`, and has a Mixture/Sweep mode switch.

## Conventions

- Phases are in degrees and amplitudes are peak values in full-scale units (0–1).
- Tests mock `signalgen.playback.play` and `stop` instead of touching audio devices. `tests/conftest.py` clears the limit env vars for every test.
- Check frequencies in tests with an FFT, not by inspecting samples.
