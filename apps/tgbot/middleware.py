"""Correlation-id middleware for structured request logging.

Reads/propagates an ``X-Request-ID`` header and stores it in thread-local
context so the JSON log formatter can attach it to every log line of a request.
"""

import uuid

from config.logging import set_correlation_id


class CorrelationIdMiddleware:
    """Attach a correlation id to each request for log grouping."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        request.correlation_id = request_id
        set_correlation_id(request_id)
        response = self.get_response(request)
        response["X-Request-ID"] = request_id
        return response
