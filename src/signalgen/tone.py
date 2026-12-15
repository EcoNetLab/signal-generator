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
    amplitude: float = 0.4
    phase: float = 0.0

    def __post_init__(self) -> None:
        check_frequency(self.frequency)
        if not 0 <= self.amplitude <= 1:
            raise SignalError(f"amplitude {self.amplitude} is outside 0-1")


SWEEP_LAWS = ("log", "linear")


@dataclass(frozen=True)
class Sweep:
    """A sine whose frequency moves from ``start`` to ``end`` over the signal.

    start, end: Hz, within the package limits; they must differ (down-sweeps allowed).
    amplitude: peak value in full-scale units, 0-1.
    law: "log" (exponential, equal time per octave) or "linear" (constant Hz/s).
    """

    start: float
    end: float
    amplitude: float = 0.4
    law: str = "log"

    def __post_init__(self) -> None:
        check_frequency(self.start)
        check_frequency(self.end)
        if self.start == self.end:
            raise SignalError("sweep start and end frequencies must differ")
        if not 0 <= self.amplitude <= 1:
            raise SignalError(f"amplitude {self.amplitude} is outside 0-1")
        if self.law not in SWEEP_LAWS:
            raise SignalError(f"sweep law must be one of {', '.join(SWEEP_LAWS)}, got {self.law!r}")
