"""Structured logging helpers.

Provides a JSON line formatter that adds a correlation id (request id)
extracted from thread-local context so that logs coming from the same
request/task can be grouped together.
"""

import json
import logging
import threading

_correlation = threading.local()


def get_correlation_id():
    """Return the current correlation id or ``None``."""
    return getattr(_correlation, "value", None)


def set_correlation_id(value):
    """Store a correlation id for the current thread/request."""
    _correlation.value = value


class JsonFormatter(logging.Formatter):
    """Format a log record as a single JSON line with extra context."""

    def format(self, record):
        payload = {
            "timestamp": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "correlation_id": get_correlation_id(),
        }
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        for key in ("path", "method", "status_code"):
            value = getattr(record, key, None)
            if value is not None:
                payload[key] = value
        return json.dumps(payload, ensure_ascii=False, default=str)
