#!/usr/bin/env python
"""Django komutlarını çalıştırır: python manage.py runserver"""

import os
import sys


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    # Bilgisayarda geliştirme modu açık olsun. Canlı sunucuda DEBUG=0 tanımlanır.
    os.environ.setdefault("DEBUG", "1")

    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
