"""URLs for health checks (``/healthz/``)."""

from django.urls import path

from apps.tgbot.health import healthz

urlpatterns = [
    path("", healthz, name="healthz"),
]
