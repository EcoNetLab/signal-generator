import pytest

from signalgen.limits import MAX_DURATION_ENV, PEAK_LIMIT_ENV


@pytest.fixture(autouse=True)
def default_limits(monkeypatch):
    """Tests run against the built-in limits, whatever the shell environment sets."""
    monkeypatch.delenv(PEAK_LIMIT_ENV, raising=False)
    monkeypatch.delenv(MAX_DURATION_ENV, raising=False)
