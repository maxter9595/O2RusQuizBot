#!/usr/bin/env sh
# Entrypoint: apply migrations, then run the container command.
set -e

echo "Applying database migrations..."
python manage.py migrate --noinput

if [ "${DJANGO_SETTINGS_MODULE}" = "config.settings.prod" ]; then
    echo "Collecting static files..."
    python manage.py collectstatic --noinput
fi

exec "$@"
