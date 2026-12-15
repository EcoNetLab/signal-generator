import numpy as np
from fastapi import APIRouter, Response

from .. import limits, playback
from ..export import to_wav_bytes
from ..generate import render_mix, render_sweep
from .schemas import PlayResponse, PreviewResponse, SignalRequest, SweepRequest

router = APIRouter(prefix="/api")

PREVIEW_WINDOW_S = 0.2
PREVIEW_MAX_POINTS = 2000


def _render(req: SignalRequest) -> np.ndarray:
    tones = [c.to_tone() for c in req.components]
    return render_mix(tones, req.duration, limits.SAMPLE_RATE, normalize=req.normalize)


def _render_sweep(req: SweepRequest) -> np.ndarray:
    return render_sweep(req.to_sweep(), req.duration, limits.SAMPLE_RATE, normalize=req.normalize)


def _preview(samples: np.ndarray, duration: float) -> PreviewResponse:
    """A short window from the middle of the signal (past the fade-in), downsampled."""
    sr = limits.SAMPLE_RATE
    window = min(int(PREVIEW_WINDOW_S * sr), samples.size)
    start = (samples.size - window) // 2
    step = max(1, -(-window // PREVIEW_MAX_POINTS))  # ceiling division
    points = samples[start : start + window : step]
    return PreviewResponse(
        sample_rate=sr,
        duration=duration,
        peak=float(np.max(np.abs(samples))),
        window_start=start / sr,
        step=step / sr,
        points=[round(float(p), 5) for p in points],
    )


def _wav(samples: np.ndarray, filename: str) -> Response:
    return Response(
        content=to_wav_bytes(samples, limits.SAMPLE_RATE),
        media_type="audio/wav",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _play(samples: np.ndarray, duration: float) -> PlayResponse:
    """Play on the server's audio output. Replaces any playback in progress."""
    playback.play(samples, limits.SAMPLE_RATE, blocking=False)
    return PlayResponse(status="playing", duration=duration, peak=float(np.max(np.abs(samples))))


@router.get("/limits")
def get_limits() -> dict:
    return limits.describe()


@router.post("/signals/preview", response_model=PreviewResponse)
def preview(req: SignalRequest) -> PreviewResponse:
    """A short window from the middle of the mixture (past the fade-in), downsampled."""
    return _preview(_render(req), req.duration)


@router.post("/signals/wav")
def wav(req: SignalRequest) -> Response:
    return _wav(_render(req), "signal.wav")


@router.post("/play", response_model=PlayResponse)
def play(req: SignalRequest) -> PlayResponse:
    """Play a mixture on the server's audio output. Replaces any playback in progress."""
    return _play(_render(req), req.duration)


@router.post("/sweeps/preview", response_model=PreviewResponse)
def sweep_preview(req: SweepRequest) -> PreviewResponse:
    """A short window from the middle of the sweep, downsampled."""
    return _preview(_render_sweep(req), req.duration)


@router.post("/sweeps/wav")
def sweep_wav(req: SweepRequest) -> Response:
    return _wav(_render_sweep(req), "sweep.wav")


@router.post("/sweeps/play", response_model=PlayResponse)
def sweep_play(req: SweepRequest) -> PlayResponse:
    """Play a sweep on the server's audio output. Replaces any playback in progress."""
    return _play(_render_sweep(req), req.duration)


@router.post("/stop")
def stop() -> dict:
    playback.stop()
    return {"status": "stopped"}
