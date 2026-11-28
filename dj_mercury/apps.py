"""Mercury as a Django app: the `mercury` command, and a hunt's worker processes."""

from django.apps import AppConfig

from dj_mercury import hunt


class MercuryConfig(AppConfig):  # type: ignore[misc]
    name = "dj_mercury"

    def ready(self) -> None:
        # A worker started fresh by `--parallel` has not been told a hunt is on.
        hunt.join()
