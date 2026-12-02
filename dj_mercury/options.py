# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The options a monitored block runs with, resolved from the three layers."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, fields
from typing import Any

from django.conf import settings

SETTING = "MERCURY_PERFORMANCE_TESTING"


class MercuryError(Exception):
    """Mercury was configured or used in a way it refuses."""


@dataclass(frozen=True)
class Options:
    """One monitored block's options. `None` means no limit was written."""

    queries: int | None = None
    rows: int | None = None
    round_trip_cost_ms: float | None = None
    round_trip_ms: float | None = None
    repeats: int = 3
    duplicates: bool = True
    report_file: str | None = None


_WHOLE = {"queries", "rows", "repeats"}
_NUMBER = {"round_trip_cost_ms", "round_trip_ms"}
_ALWAYS_SET = {"repeats", "duplicates"}
_SETTINGS_ONLY = {"report_file"}
_NAMES = [field.name for field in fields(Options)]


def resolve(file_layer: object, file_name: str, call_layer: Mapping[str, Any]) -> Options:
    """Merge the layers, nearest last. A layer changes only the keys it names."""
    layers = [
        (f"settings.{SETTING}", getattr(settings, SETTING, {}), True),
        (f"{SETTING} in {file_name}", {} if file_layer is None else file_layer, False),
        ("performance_monitor()", call_layer, False),
    ]
    merged: dict[str, Any] = {}
    for where, layer, in_settings in layers:
        if not isinstance(layer, Mapping):
            raise MercuryError(f"{where} must be a dict, not {type(layer).__name__}.")
        for key, value in layer.items():
            _check(where, key, value, in_settings)
            merged[key] = os.fspath(value) if key == "report_file" and value else value
    return Options(**merged)


def _check(where: str, key: str, value: object, in_settings: bool) -> None:
    if key not in _NAMES:
        raise MercuryError(f"{where}: unknown option {key!r}. The options are {', '.join(_NAMES)}.")
    if key in _SETTINGS_ONLY and not in_settings:
        raise MercuryError(f"{where}: {key!r} is one file for the whole run. Set it in settings.")
    if value is None:
        if key in _ALWAYS_SET:
            raise MercuryError(f"{where}: {key!r} cannot be None.")
        return
    # bool is an int in Python, so it is refused by name where a number is due.
    is_number = isinstance(value, int | float) and not isinstance(value, bool)
    if key == "duplicates":
        valid = isinstance(value, bool)
    elif key == "report_file":
        valid = isinstance(value, str | os.PathLike)
    elif key in _WHOLE:
        valid = isinstance(value, int) and is_number and value >= (2 if key == "repeats" else 0)
    else:
        valid = key in _NUMBER and is_number and value >= 0  # type: ignore[operator]
    if not valid:
        raise MercuryError(f"{where}: {key!r} cannot be {value!r}.")
