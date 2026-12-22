import pytest

from app.core.config import Settings


def test_defaults() -> None:
    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert settings.environment == "development"
    assert "http://localhost:5173" in settings.cors_origins


def test_env_vars_override_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("FINNHUB_API_KEY", "dummy")

    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert settings.environment == "test"
    assert settings.finnhub_api_key == "dummy"
