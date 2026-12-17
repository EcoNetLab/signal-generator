from typing import Literal

from pydantic import BaseModel, Field

from ..limits import FREQ_MAX_HZ, FREQ_MIN_HZ, MAX_COMPONENTS
from ..tone import Sweep, Tone


class ToneIn(BaseModel):
    frequency: float = Field(ge=FREQ_MIN_HZ, le=FREQ_MAX_HZ, description="Hz")
    amplitude: float = Field(default=0.05, ge=0, le=1, description="Peak, full-scale units")
    phase: float = Field(default=0.0, ge=-360, le=360, description="Degrees")

    def to_tone(self) -> Tone:
        return Tone(self.frequency, self.amplitude, self.phase)


class SignalRequest(BaseModel):
    components: list[ToneIn] = Field(min_length=1, max_length=MAX_COMPONENTS)
    duration: float = Field(gt=0, description="Seconds; upper bound from /api/limits")
    normalize: bool = Field(
        default=False, description="Scale the mixture so its peak equals the peak limit"
    )


class SweepRequest(BaseModel):
    start: float = Field(ge=FREQ_MIN_HZ, le=FREQ_MAX_HZ, description="Start frequency, Hz")
    end: float = Field(ge=FREQ_MIN_HZ, le=FREQ_MAX_HZ, description="End frequency, Hz")
    amplitude: float = Field(default=0.05, ge=0, le=1, description="Peak, full-scale units")
    law: Literal["log", "linear"] = Field(
        default="log",
        description="log: equal time per octave; linear: constant Hz/s. "
        "With steps, the spacing of the step frequencies (equal ratios or equal Hz).",
    )
    steps: int | None = Field(
        default=None,
        ge=2,
        description="Stepped sine: number of frequencies, each held for duration / steps. "
        "Omit for a continuous sweep.",
    )
    duration: float = Field(gt=0, description="Seconds; upper bound from /api/limits")
    normalize: bool = Field(default=False, description="Scale the sweep's peak to the peak limit")

    def to_sweep(self) -> Sweep:
        return Sweep(self.start, self.end, self.amplitude, self.law, self.steps)


class PreviewResponse(BaseModel):
    sample_rate: int
    duration: float
    peak: float
    window_start: float = Field(description="Seconds from signal start")
    step: float = Field(description="Seconds between preview points")
    points: list[float]


class PlayResponse(BaseModel):
    status: str
    duration: float
    peak: float
