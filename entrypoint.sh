#!/bin/sh
# Apply database migrations, then start gunicorn.
set -eu

if [ -z "${DJANGO_SECRET_KEY:-}" ]; then
  echo "DJANGO_SECRET_KEY is required. Pass it with -e DJANGO_SECRET_KEY=..." >&2
  exit 1
fi

python manage.py migrate --noinput
exec gunicorn task_management_API.wsgi:application --bind "0.0.0.0:${PORT:-8000}"
