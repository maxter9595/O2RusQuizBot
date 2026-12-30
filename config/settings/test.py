"""Test settings: fast, isolated, in-memory SQLite, eager Celery."""

from .base import *  # noqa: F401,F403

DEBUG = False

# Dummy-but-valid token so the bot instance can be constructed in tests.
BOT_TOKEN = "1234567890:TEST_DUMMY_TOKEN"

# In-memory SQLite for fast, isolated tests.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

# Run Celery tasks synchronously in tests.
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

# Use the fast password hasher to speed up tests.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

# Never throttle in tests.
REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # noqa: F405
    "DEFAULT_THROTTLE_CLASSES": [],
    "DEFAULT_THROTTLE_RATES": {},
}
