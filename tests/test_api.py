import io

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from signalgen import playback
from signalgen.api import create_app
from signalgen.limits import PEAK_LIMIT_ENV, SAMPLE_RATE

BODY = {"components": [{"frequency": 50, "amplitude": 0.08}], "duration": 1.0}


@pytest.fixture
def client():
    return TestClient(create_app())


def test_limits(client):
    data = client.get("/api/limits").json()
    assert data["frequency_min_hz"] == 10
    assert data["frequency_max_hz"] == 500
    assert data["sample_rate"] == SAMPLE_RATE


def test_index_and_static(client):
    assert "Signal generator" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200


def test_wav(client):
    res = client.post("/api/signals/wav", json=BODY)
    assert res.status_code == 200
    assert res.headers["content-type"] == "audio/wav"
    samples, rate = sf.read(io.BytesIO(res.content))
    assert rate == SAMPLE_RATE
    assert samples.size == SAMPLE_RATE
    assert np.max(np.abs(samples)) == pytest.approx(0.08, abs=1e-3)


def test_preview(client):
    data = client.post("/api/signals/preview", json=BODY).json()
    assert 0 < len(data["points"]) <= 2000
    assert data["peak"] == pytest.approx(0.08, abs=1e-3)


@pytest.mark.parametrize(
    "body",
    [
        {**BODY, "components": [{"frequency": 5}]},
        {**BODY, "components": []},
        {**BODY, "duration": 100_000},
        {**BODY, "components": [{"frequency": 50, "amplitude": 0.6}] * 2},
    ],
)
def test_invalid_requests_are_422(client, body):
    assert client.post("/api/signals/wav", json=body).status_code == 422


def test_play_and_stop(client, monkeypatch):
    calls = []
    monkeypatch.setattr(playback, "play", lambda s, sr, **kw: calls.append((s.size, sr, kw)))
    monkeypatch.setattr(playback, "stop", lambda: calls.append("stop"))
    assert client.post("/api/play", json=BODY).json()["status"] == "playing"
    assert client.post("/api/stop").json()["status"] == "stopped"
    assert calls == [(SAMPLE_RATE, SAMPLE_RATE, {"blocking": False}), "stop"]


def test_playback_unavailable_is_503(client, monkeypatch):
    def fail(*args, **kwargs):
        raise playback.PlaybackError("no device")

    monkeypatch.setattr(playback, "play", fail)
    assert client.post("/api/play", json=BODY).status_code == 503


SWEEP = {"start": 20, "end": 500, "amplitude": 0.08, "law": "log", "duration": 1.0}


def test_sweep_wav_and_preview(client):
    res = client.post("/api/sweeps/wav", json=SWEEP)
    assert res.status_code == 200
    assert 'filename="sweep.wav"' in res.headers["content-disposition"]
    samples, rate = sf.read(io.BytesIO(res.content))
    assert (rate, samples.size) == (SAMPLE_RATE, SAMPLE_RATE)
    assert np.max(np.abs(samples)) == pytest.approx(0.08, abs=1e-3)
    data = client.post("/api/sweeps/preview", json={**SWEEP, "law": "linear"}).json()
    assert 0 < len(data["points"]) <= 2000


@pytest.mark.parametrize(
    "body",
    [
        {**SWEEP, "start": 5},
        {**SWEEP, "end": 600},
        {**SWEEP, "end": 20},
        {**SWEEP, "law": "cubic"},
        {**SWEEP, "duration": 100_000},
    ],
)
def test_invalid_sweeps_are_422(client, body):
    assert client.post("/api/sweeps/wav", json=body).status_code == 422


def test_sweep_over_peak_limit_is_422(client, monkeypatch):
    monkeypatch.setenv(PEAK_LIMIT_ENV, "0.5")
    assert client.post("/api/sweeps/wav", json={**SWEEP, "amplitude": 0.8}).status_code == 422


def test_sweep_play(client, monkeypatch):
    calls = []
    monkeypatch.setattr(playback, "play", lambda s, sr, **kw: calls.append((s.size, sr, kw)))
    assert client.post("/api/sweeps/play", json=SWEEP).json()["status"] == "playing"
    assert calls == [(SAMPLE_RATE, SAMPLE_RATE, {"blocking": False})]


def test_stepped_sweep_wav(client):
    res = client.post("/api/sweeps/wav", json={**SWEEP, "steps": 4, "duration": 4.0})
    assert res.status_code == 200
    samples, _ = sf.read(io.BytesIO(res.content))
    assert samples.size == 4 * SAMPLE_RATE


@pytest.mark.parametrize("extra", [{"steps": 1}, {"steps": 2.5}, {"steps": 20, "duration": 1.0}])
def test_invalid_steps_are_422(client, extra):
    assert client.post("/api/sweeps/wav", json={**SWEEP, **extra}).status_code == 422


def test_limits_include_step_minimum(client):
    assert client.get("/api/limits").json()["step_min_s"] == 1.0
