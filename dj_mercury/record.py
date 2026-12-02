# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Records every round trip a monitored block makes."""

from __future__ import annotations

import os
import sys
import sysconfig
from contextlib import ExitStack
from dataclasses import dataclass
from functools import cache
from typing import Any

import django
from django.db import connections
from django.db.backends.utils import CursorWrapper

from dj_mercury.shape import shape

KIND_DATABASE = "database"


@dataclass(frozen=True)
class Site:
    """A line of the project's code."""

    file: str
    line: int
    function: str

    def __str__(self) -> str:
        return f"{display_path(self.file)}:{self.line}"


@dataclass
class RoundTrip:
    """One request sent over a network. `values` is compared, never shown."""

    kind: str
    alias: str
    shape: str
    sql: str
    values: str
    site: Site | None
    rows: int = 0


def display_path(file: str) -> str:
    """The path as the developer would type it from where they stand."""
    relative = os.path.relpath(file)
    return file if relative.startswith("..") else relative


@cache
def _not_the_project() -> tuple[str, ...]:
    paths = sysconfig.get_paths()
    roots = [os.path.dirname(django.__file__), os.path.dirname(__file__)]
    roots += [paths[name] for name in ("stdlib", "platstdlib", "purelib", "platlib")]
    return tuple(os.path.join(os.path.realpath(root), "") for root in roots)


@cache
def _is_project(file: str) -> bool:
    return not file.startswith("<") and not os.path.realpath(file).startswith(_not_the_project())


def call_site(depth: int = 1) -> Site | None:
    """The nearest frame that is the project's own: not Django, Mercury or a library."""
    frame = sys._getframe(depth)
    while frame is not None:
        code = frame.f_code
        if _is_project(code.co_filename):
            return Site(code.co_filename, frame.f_lineno, code.co_qualname)
        frame = frame.f_back  # type: ignore[assignment]
    return None


class Recorder:
    """Wraps every configured connection while a block runs."""

    def __init__(self) -> None:
        self.trips: list[RoundTrip] = []
        self._wrappers = ExitStack()

    def start(self) -> None:
        for connection in connections.all():
            self._wrappers.enter_context(connection.execute_wrapper(self._record))

    def stop(self) -> None:
        self._wrappers.close()

    def _record(self, execute: Any, sql: Any, params: Any, many: bool, context: dict[str, Any]) -> Any:
        text = str(sql)
        trip = RoundTrip(
            kind=KIND_DATABASE,
            alias=context["connection"].alias,
            shape=shape(text),
            sql=text,
            values=repr(params),
            site=call_site(),
        )
        self.trips.append(trip)
        _count_rows(context["cursor"], trip)
        return execute(sql, params, many, context)


def _count_rows(cursor: CursorWrapper, trip: RoundTrip) -> None:
    """Count what is fetched, since SQLite reports no row count for a SELECT."""
    for name in ("fetchone", "fetchmany", "fetchall"):
        # Asked of the class, so a cursor reused for a second query is not wrapped twice.
        fetch = CursorWrapper.__getattr__(cursor, name)
        setattr(cursor, name, _counting(fetch, trip, one=name == "fetchone"))


def _counting(fetch: Any, trip: RoundTrip, *, one: bool) -> Any:
    def counted(*args: Any, **kwargs: Any) -> Any:
        fetched = fetch(*args, **kwargs)
        if fetched is not None:
            trip.rows += 1 if one else len(fetched)
        return fetched

    return counted
