from dataclasses import dataclass

from .limits import SignalError, check_frequency


@dataclass(frozen=True)
class Tone:
    """One sine component.

    frequency: Hz, within the package limits (10-500 Hz).
    amplitude: peak value in full-scale units, 0-1.
    phase: starting phase in degrees.
    """

    frequency: float
    amplitude: float = 0.05
    phase: float = 0.0

    def __post_init__(self) -> None:
        check_frequency(self.frequency)
        if not 0 <= self.amplitude <= 1:
            raise SignalError(f"amplitude {self.amplitude} is outside 0-1")


SWEEP_LAWS = ("log", "linear")


@dataclass(frozen=True)
class Sweep:
    """A sine whose frequency goes from ``start`` to ``end`` over the signal.

    start, end: Hz, within the package limits; they must differ (down-sweeps allowed).
    amplitude: peak value in full-scale units, 0-1.
    law: "log" or "linear". For a continuous sweep, log spends equal time per octave and
        linear changes at a constant Hz/s. For a stepped sweep it sets the spacing of the
        step frequencies: equal ratios (log) or equal Hz (linear).
    steps: None for a continuous sweep, or N >= 2 for a stepped sine: N frequencies from
        ``start`` to ``end`` inclusive, each held for duration / N, with phase-continuous
        changes between them.
    """

    start: float
    end: float
    amplitude: float = 0.05
    law: str = "log"
    steps: int | None = None

    def __post_init__(self) -> None:
        check_frequency(self.start)
        check_frequency(self.end)
        if self.start == self.end:
            raise SignalError("sweep start and end frequencies must differ")
        if not 0 <= self.amplitude <= 1:
            raise SignalError(f"amplitude {self.amplitude} is outside 0-1")
        if self.law not in SWEEP_LAWS:
            raise SignalError(f"sweep law must be one of {', '.join(SWEEP_LAWS)}, got {self.law!r}")
        if self.steps is not None:
            if isinstance(self.steps, bool) or not isinstance(self.steps, int):
                raise SignalError(f"steps must be a whole number, got {self.steps!r}")
            if self.steps < 2:
                raise SignalError(f"steps must be at least 2, got {self.steps}")
