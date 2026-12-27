"""Structured logging configuration for pipeline and analytics modules."""

from __future__ import annotations

import logging
import sys


class KeyValueFormatter(logging.Formatter):
    """Format log records as structured `key=value` lines."""

    def format(self, record: logging.LogRecord) -> str:
        """Format a single log record with ISO timestamp, level, logger name, and message."""
        timestamp = self.formatTime(record, datefmt="%Y-%m-%dT%H:%M:%S")
        base = (
            f"ts={timestamp} level={record.levelname} "
            f"logger={record.name} msg={record.getMessage()!r}"
        )
        if record.exc_info:
            exc_text = self.formatException(record.exc_info)
            return f"{base}\n{exc_text}"
        return base


def configure_logging(level: str = "INFO", logger_name: str = "retail_analytics") -> logging.Logger:
    """Configure and return a structured logger without duplicating stream handlers."""
    numeric_level = getattr(logging, level.upper(), None)
    if not isinstance(numeric_level, int):
        raise ValueError(f"Invalid log level: {level!r}")

    logger = logging.getLogger(logger_name)
    logger.setLevel(numeric_level)
    logger.propagate = False

    if not logger.handlers:
        handler = logging.StreamHandler(stream=sys.stderr)
        handler.setFormatter(KeyValueFormatter())
        logger.addHandler(handler)
    else:
        for existing_handler in logger.handlers:
            existing_handler.setLevel(numeric_level)

    return logger


def log_event(logger: logging.Logger, level: int, event: str, **fields: object) -> None:
    """Emit a structured log message with sorted `key=value` context fields."""
    if not fields:
        logger.log(level, event)
        return
    context = " ".join(f"{key}={fields[key]!r}" for key in sorted(fields))
    logger.log(level, "%s %s", event, context)
