#!/usr/bin/env bash
# Render her yayında bunu çalıştırır. Bir adım başarısız olursa yayın durur.
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input
python manage.py clearsessions
