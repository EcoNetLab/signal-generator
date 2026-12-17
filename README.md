# signalgen

Generate pure sine waves, mixtures of sines, and continuous or stepped sine sweeps (10–500 Hz) to feed an amplifier. Use it from Python, the command line, an HTTP API, or a web page.

## Install

Requires Python 3.10+ and the PortAudio library for local playback (Debian/Ubuntu: `sudo apt install libportaudio2`).

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
```

## Use

### Python

```python
from signalgen import Tone, render_mix, render_tone, SAMPLE_RATE
from signalgen.export import write_wav
from signalgen.playback import play

mix = render_mix([Tone(50, 0.06), Tone(120, 0.03, phase=90)], duration=5.0)
write_wav("mix.wav", mix)
play(mix, SAMPLE_RATE)  # blocks until done
```

`Tone(frequency, amplitude, phase)`: frequency in Hz, amplitude as peak in full-scale units (0–1), phase in degrees. A single tone is a mixture of one (`render_tone`).

```python
from signalgen import Sweep, render_sweep

sweep = render_sweep(Sweep(20, 500, 0.08, law="log"), duration=10.0)
steps = render_sweep(Sweep(20, 500, 0.08, law="log", steps=20), duration=20.0)  # 1 s per step
```

`Sweep(start, end, amplitude, law)` moves from `start` to `end` Hz over the duration (down-sweeps allowed). `law="log"` (default) spends equal time per octave, which is the usual choice for frequency-response measurements. `law="linear"` changes at a constant Hz/s.

With `steps=N` it is a **stepped sine** instead: N frequencies from `start` to `end` inclusive, each held for duration / N. `law` then sets their spacing: equal ratios (`log`) or equal Hz (`linear`). Changes between steps are phase-continuous, so the waveform has no jump and makes no click. `step_frequencies(sweep)` lists the frequencies. Each step must last at least 1 s. Stepped sines are a standard way to measure a response one frequency at a time. Leave each step long enough for the system to settle, and measure after the change, not right at it.

### Command line

```bash
signalgen play 50:0.06 120:0.03 -d 10       # FREQ[:AMP[:PHASE_DEG]], 10 s
signalgen play 50 -d 5 --device 17          # choose an output device
signalgen wav 50:0.06 120:0.03 -d 10 -o mix.wav
signalgen wav --sweep 20:500:0.08 --law log -d 10 -o sweep.wav   # START:END[:AMP] instead of tones
signalgen wav --sweep 20:500:0.08 --steps 20 -d 20 -o steps.wav  # stepped sine, 1 s per step
signalgen devices                           # list audio devices
signalgen serve                             # web page at http://127.0.0.1:8000
```

### Web page and HTTP API

`signalgen serve` serves the page at `/` and the API under `/api` (interactive docs at `/docs`). It binds to 127.0.0.1 by default; pass `--host 0.0.0.0` only on a trusted network, as there is no authentication.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/limits` | Current limits (frequency, duration, peak, sample rate) |
| POST | `/api/signals/preview` | Downsampled 200 ms window from the middle of the signal |
| POST | `/api/signals/wav` | The signal as a 24-bit WAV file |
| POST | `/api/play` | Play on the server's audio output (replaces any current playback) |
| POST | `/api/sweeps/preview`, `/api/sweeps/wav`, `/api/sweeps/play` | The same, for a sweep |
| POST | `/api/stop` | Stop server playback |

Request body for the mixture endpoints:

```json
{"components": [{"frequency": 50, "amplitude": 0.08, "phase": 0}], "duration": 5, "normalize": false}
```

Sweep request body:

```json
{"start": 20, "end": 500, "amplitude": 0.08, "law": "log", "duration": 10, "normalize": false}
```

Add `"steps": 20` for a stepped sine. Leave it out, or set it to `null`, for a continuous sweep.

Invalid requests return 422; unavailable audio output returns 503.

## Signal limits and safety

| Setting | Value | Override |
|---|---|---|
| Frequency | 10–500 Hz per component or sweep end | — |
| Sample rate | 48 000 Hz | — |
| Peak limit | 0.1 full scale (−20 dBFS) | `SIGNALGEN_PEAK_LIMIT` (0–1] |
| Duration | 0.1–1200 s (20 min) | `SIGNALGEN_MAX_DURATION` |
| Components | up to 16 | — |
| Stepped sweep | at least 1 s per step | — |
| Fade in/out | 50 ms raised cosine | — |
| Output device | system default | `SIGNALGEN_OUTPUT_DEVICE` (index or name) |

- A mixture or sweep whose peak exceeds the limit is rejected. With `normalize` (`-n` on the CLI) it is instead scaled so its peak equals the limit.
- Every output path (WAV, local playback, API) checks the peak again before audio leaves the package.
- The default limit is 0.1 of full scale (−20 dBFS), so amplitudes in a mixture must sum to at most 0.1 and a sweep's amplitude must be at most 0.1. This protects the amplifier, which has up to 40 dB of gain, and the shaker. Raise `SIGNALGEN_PEAK_LIMIT` (up to 1) only after checking the amplifier's input level and gain.
- The amplifier's pre-filter may attenuate parts of the 10–500 Hz band. Measure its response at a few frequencies before relying on the shape of a mixture.

## Develop

```bash
.venv/bin/pytest                       # all tests
.venv/bin/pytest tests/test_api.py -k wav   # a single test
.venv/bin/ruff check . && .venv/bin/ruff format .
```

Layout: `src/signalgen/generate.py` holds the pure NumPy rendering, `limits.py` the bounds and peak checks, and `export.py` / `playback.py` the I/O. The FastAPI app is in `api/` and the static page in `web/`. Keep rendering free of I/O so every interface shares it.
