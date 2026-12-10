import pytest


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    """A developer shell with these set must not turn the other tests red."""
    monkeypatch.delenv("API_TOKEN", raising=False)
    monkeypatch.delenv("READY_AFTER_SECONDS", raising=False)
