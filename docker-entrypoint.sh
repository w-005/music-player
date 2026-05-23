#!/bin/bash
set -e

# Run migrations
python manage.py migrate --noinput

# Collect static files (optional, uncomment if needed)
# python manage.py collectstatic --noinput

# Determine which service to run
case "$1" in
    web)
        exec python manage.py runserver 0.0.0.0:8000
        ;;
    worker)
        exec celery -A mysite worker -l info
        ;;
    beat)
        exec celery -A mysite beat -l info
        ;;
    *)
        # Default: if argument looks like a command, run it directly
        exec "$@"
        ;;
esac
