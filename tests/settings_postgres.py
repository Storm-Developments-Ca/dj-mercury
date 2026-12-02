# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Mercury's own tests on PostgreSQL: `make test-postgres`, and CI's second run."""

import os

from tests.settings import *  # noqa: F403

_SERVER = {
    "ENGINE": "django.db.backends.postgresql",
    "HOST": os.environ.get("MERCURY_PG_HOST", "127.0.0.1"),
    "PORT": os.environ.get("MERCURY_PG_PORT", "5432"),
    "USER": os.environ.get("MERCURY_PG_USER", "postgres"),
    "PASSWORD": os.environ.get("MERCURY_PG_PASSWORD", ""),
}
DATABASES = {
    "default": {**_SERVER, "NAME": "mercury_default"},
    "other": {**_SERVER, "NAME": "mercury_other"},
}
