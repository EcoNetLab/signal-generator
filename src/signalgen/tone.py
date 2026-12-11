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
