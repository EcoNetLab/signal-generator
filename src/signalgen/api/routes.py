import numpy as np
from fastapi import APIRouter, Response

from .. import limits, playback
from ..export import to_wav_bytes
from ..generate import render_mix
from .schemas import PlayResponse, PreviewResponse, SignalRequest

router = APIRouter(prefix="/api")

PREVIEW_WINDOW_S = 0.2
PREVIEW_MAX_POINTS = 2000


def _render(req: SignalRequest) -> np.ndarray:
    tones = [c.to_tone() for c in req.components]
    return render_mix(tones, req.duration, limits.SAMPLE_RATE, normalize=req.normalize)


@router.get("/limits")
def get_limits() -> dict:
    return limits.describe()


@router.post("/signals/preview", response_model=PreviewResponse)
def preview(req: SignalRequest) -> PreviewResponse:
    """A short window from the middle of the signal (past the fade-in), downsampled."""
    samples = _render(req)
    sr = limits.SAMPLE_RATE
    window = min(int(PREVIEW_WINDOW_S * sr), samples.size)
    start = (samples.size - window) // 2
    step = max(1, -(-window // PREVIEW_MAX_POINTS))  # ceiling division
    points = samples[start : start + window : step]
    return PreviewResponse(
        sample_rate=sr,
        duration=req.duration,
        peak=float(np.max(np.abs(samples))),
        window_start=start / sr,
        step=step / sr,
        points=[round(float(p), 5) for p in points],
    )


@router.post("/signals/wav")
def wav(req: SignalRequest) -> Response:
    data = to_wav_bytes(_render(req), limits.SAMPLE_RATE)
    return Response(
        content=data,
        media_type="audio/wav",
        headers={"Content-Disposition": 'attachment; filename="signal.wav"'},
    )


@router.post("/play", response_model=PlayResponse)
def play(req: SignalRequest) -> PlayResponse:
    """Play on the server's audio output. Replaces any playback in progress."""
    samples = _render(req)
    playback.play(samples, limits.SAMPLE_RATE, blocking=False)
    return PlayResponse(
        status="playing", duration=req.duration, peak=float(np.max(np.abs(samples)))
    )


@router.post("/stop")
def stop() -> dict:
    playback.stop()
    return {"status": "stopped"}
