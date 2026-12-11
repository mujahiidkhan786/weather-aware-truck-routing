import pytest


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch):
    """Retry back-off must never slow the suite down."""
    monkeypatch.setattr("core.http._sleep", lambda s: None)
