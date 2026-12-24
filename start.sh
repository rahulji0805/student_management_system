#!/usr/bin/env bash
# Container entrypoint: apply database migrations, then start Gunicorn.
set -o errexit
python manage.py migrate --no-input
exec gunicorn sms.wsgi --bind 0.0.0.0:8000 --workers 1 --threads 4 --timeout 60 --access-logfile -
