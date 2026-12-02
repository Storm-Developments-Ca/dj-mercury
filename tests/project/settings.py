# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""A tiny project the command and run-report tests drive from outside."""

import os

SECRET_KEY = "fixture"
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
INSTALLED_APPS = ["shop", "dj_mercury"]
ROOT_URLCONF = "urls"
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
MERCURY_PERFORMANCE_TESTING = {"round_trip_ms": 2}
if os.environ.get("FIXTURE_SPAWN"):
    import multiprocessing

    # A worker started fresh, as on macOS: nothing the parent patched comes along.
    multiprocessing.set_start_method("spawn", force=True)
if os.environ.get("MERCURY_REPORT"):
    MERCURY_PERFORMANCE_TESTING["report_file"] = os.environ["MERCURY_REPORT"]
