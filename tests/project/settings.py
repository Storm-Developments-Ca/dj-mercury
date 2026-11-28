"""A tiny project the command and run-report tests drive from outside."""

import os

SECRET_KEY = "fixture"
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
INSTALLED_APPS = ["shop", "dj_mercury"]
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
MERCURY_PERFORMANCE_TESTING = {"round_trip_ms": 2}
if os.environ.get("MERCURY_REPORT"):
    MERCURY_PERFORMANCE_TESTING["report_file"] = os.environ["MERCURY_REPORT"]
