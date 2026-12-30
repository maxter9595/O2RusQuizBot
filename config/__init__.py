"""Config package (Django project root).

Exposes the shared Celery application so that running
``celery -A config worker`` finds the app through ``config.celery.app``.
"""

from .celery import app as celery_app

__all__ = ("celery_app",)
