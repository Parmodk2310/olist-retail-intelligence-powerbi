"""Smoke tests for configuration, structured logging, and repository hygiene."""

from __future__ import annotations

import io
import logging
from pathlib import Path

import pytest

from src.config import PROJECT_ROOT, Settings, get_settings
from src.logging_setup import KeyValueFormatter, configure_logging, log_event


def test_settings_defaults_without_env_file() -> None:
    """Default Settings resolve repository paths and keep secrets empty."""
    settings = Settings(_env_file=None)

    assert settings.pghost == "localhost"
    assert settings.pgport == 5432
    assert settings.pgpassword.get_secret_value() == ""
    assert settings.raw_dir == PROJECT_ROOT / "data" / "raw"
    assert settings.interim_dir == PROJECT_ROOT / "data" / "interim"
    assert settings.processed_dir == PROJECT_ROOT / "data" / "processed"
    assert settings.database_url.drivername == "postgresql+psycopg2"
    assert settings.database_url.host == "localhost"


def test_settings_handles_empty_optional_strings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Empty string env overrides fall back to None and default paths."""
    monkeypatch.setenv("DATA_DIR", "")
    monkeypatch.setenv("KAGGLE_USERNAME", "")
    monkeypatch.setenv("KAGGLE_KEY", "")

    get_settings.cache_clear()
    settings = Settings(_env_file=None)

    assert settings.data_dir is None
    assert settings.resolved_data_dir == PROJECT_ROOT / "data"
    assert settings.kaggle_username is None
    assert settings.kaggle_key is None


def test_secret_not_leaked_in_repr(monkeypatch: pytest.MonkeyPatch) -> None:
    """Password SecretStr is masked in string representations."""
    monkeypatch.setenv("PGPASSWORD", "super_secret_test_value")
    settings = Settings(_env_file=None)

    assert "super_secret_test_value" not in repr(settings)


def test_configure_logging_and_log_event_format() -> None:
    """Structured logger formats key=value events without duplicating handlers."""
    logger_name = "test_smoke_logger"
    logger = configure_logging(level="INFO", logger_name=logger_name)
    configure_logging(level="DEBUG", logger_name=logger_name)

    assert len(logger.handlers) == 1
    assert logger.level == logging.DEBUG

    buffer = io.StringIO()
    stream_handler = logging.StreamHandler(buffer)
    stream_handler.setFormatter(KeyValueFormatter())
    logger.handlers = [stream_handler]

    log_event(logger, logging.INFO, "pipeline_start", stage="m1", rows=42)
    output = buffer.getvalue().strip()

    assert "level=INFO" in output
    assert "logger=test_smoke_logger" in output
    assert "pipeline_start" in output
    assert "rows=42" in output
    assert "stage='m1'" in output


def test_invalid_log_level_raises() -> None:
    """Invalid log levels fail loudly."""
    with pytest.raises(ValueError, match="Invalid log level"):
        configure_logging(level="NOT_A_LEVEL", logger_name="test_invalid_logger")


def test_env_example_contains_required_keys() -> None:
    """Verify `.env.example` documents all core environment variables."""
    env_example = Path(PROJECT_ROOT) / ".env.example"
    assert env_example.exists()
    content = env_example.read_text(encoding="utf-8")

    for key in ("PGHOST=", "PGPORT=", "PGDATABASE=", "PGUSER=", "PGPASSWORD=", "DATA_DIR="):
        assert key in content
