#!/usr/bin/env bash
# Exit immediately if any command exits with a non-zero status.
set -o errexit

# Install Python dependencies
pip install --upgrade pip
pip install -r requirements.txt

# Collect static files for WhiteNoise
python manage.py collectstatic --noinput

# Apply database migrations (SQLite)
python manage.py migrate --noinput
