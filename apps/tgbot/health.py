"""Health-check endpoints for orchestrators (Docker, k8s)."""

from django.db import connections
from django.db.utils import OperationalError
from django.http import JsonResponse


def healthz(request):
    """Liveness + readiness: verifies the database is reachable."""
    status = 200
    db_ok = True
    try:
        connections["default"].cursor()
    except OperationalError:
        db_ok = False
        status = 503

    return JsonResponse(
        {"status": "ok" if db_ok else "unavailable", "database": "up" if db_ok else "down"},
        status=status,
    )
