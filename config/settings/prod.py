"""Production settings: secure, PostgreSQL, no debug output."""

from .base import *  # noqa: F401,F403
from .base import env

DEBUG = False

SECRET_KEY = env("DJANGO_SECRET_KEY")  # required in production
ALLOWED_HOSTS = env("ALLOWED_HOSTS")

# PostgreSQL is required in production. Use the Prometheus-instrumented backend
# so database metrics (query count/latency) are exported to /metrics.
DATABASES = {
    "default": {
        **env.db("DATABASE_URL"),
        "ENGINE": "django_prometheus.db.backends.postgresql",
    },
}

# Security hardening.
SECURE_SSL_REDIRECT = env("SECURE_SSL_REDIRECT", default=True, cast=bool)
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = env("SECURE_HSTS_SECONDS", default=31536000, cast=int)
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Never serve the browsable API in production.
REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # noqa: F405
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
}
