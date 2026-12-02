# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Mercury as a Django app: the `mercury` command, and a hunt's worker processes."""

from django.apps import AppConfig

from dj_mercury import hunt


class MercuryConfig(AppConfig):  # type: ignore[misc]
    name = "dj_mercury"

    def ready(self) -> None:
        # A worker started fresh by `--parallel` has not been told a hunt is on.
        hunt.join()
