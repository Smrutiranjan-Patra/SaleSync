#!/bin/sh
set -e

python -m app.wait_for_db
alembic upgrade head
python -m app.seed

# Hosting platforms such as Render set PORT; locally it defaults to 8000.
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips "*"
