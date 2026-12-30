"""Celery application configuration.

The Celery app is created here so that it can be imported from
``config/__init__.py`` and picked up by ``DJANGO_SETTINGS_MODULE``
autodiscovery (``celery -A config worker``).
"""

import os

from celery import Celery

# Set the default Django settings module for the Celery worker.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("o2rus_quiz_bot")

# Load Celery-related settings from the Django settings module, all keys
# prefixed with ``CELERY_`` (namespace=...).
app.config_from_object("django.conf:settings", namespace="CELERY")

# Auto-discover tasks registered in installed apps (``tasks.py`` modules).
app.autodiscover_tasks()


@app.task(bind=True)
def debug_task(self):
    """Utility task used to verify the worker is alive."""
    print(f"Request: {self.request!r}")
