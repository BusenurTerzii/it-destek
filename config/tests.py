"""Canlı ayarları ayrı bir süreçte dener, çünkü ayarlar program açılırken bir kez okunur."""

import os
import subprocess
import sys

from django.conf import settings
from django.test import SimpleTestCase

PRODUCTION = {
    "DEBUG": "0",
    "SECRET_KEY": "yalnizca-test-icin-uzun-bir-deger-0123456789-abcdefghijklmnopqrstuvwxyz",
    "DATABASE_URL": "postgres://u:p@localhost/db",
    "RENDER_EXTERNAL_HOSTNAME": "ornek.onrender.com",
}

FORM_POST = """
import django; django.setup()
from django.conf import settings
from django.http import HttpResponse
from django.middleware.csrf import CsrfViewMiddleware, get_token
from django.test import RequestFactory
settings.ALLOWED_HOSTS == ["ornek.onrender.com"] or exit("ALLOWED_HOSTS")
request = RequestFactory().post("/giris/", headers={
    "host": "ornek.onrender.com", "origin": "https://ornek.onrender.com", "x-forwarded-proto": "https"})
token = get_token(request)
request.COOKIES[settings.CSRF_COOKIE_NAME] = request.META["CSRF_COOKIE"]
request.META["HTTP_X_CSRFTOKEN"] = token
middleware = CsrfViewMiddleware(lambda r: HttpResponse())
middleware.process_request(request)
request.is_secure() or exit("is_secure")
middleware.process_view(request, lambda r: None, (), {}) is None or exit("csrf")
"""


class ProductionSettingsTests(SimpleTestCase):
    def run_python(self, *args, **changes):
        env = {**os.environ, "DJANGO_SETTINGS_MODULE": "config.settings", "PYTHONUTF8": "1", **PRODUCTION, **changes}
        return subprocess.run([sys.executable, *args], cwd=settings.BASE_DIR, env=env,
                              capture_output=True, text=True, encoding="utf-8")

    def test_deploy_check_is_clean(self):
        result = self.run_python("manage.py", "check", "--deploy", "--fail-level", "WARNING")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_missing_values_stop_the_app(self):
        # Boş DATABASE_URL ile SQLite'a dönülseydi canlı veriler sessizce kaybolurdu
        for name in ("SECRET_KEY", "DATABASE_URL"):
            with self.subTest(name=name):
                result = self.run_python("manage.py", "check", **{name: ""})
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(name, result.stderr)

    def test_forms_work_behind_https_proxy(self):
        result = self.run_python("-c", FORM_POST)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_demo_is_off_by_default(self):
        result = self.run_python("-c", "from django.conf import settings; exit(settings.DEMO_MODE)", DEMO_MODE="")
        self.assertEqual(result.returncode, 0, result.stderr)
