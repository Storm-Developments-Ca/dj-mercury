# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""`performance_monitor`: the monitored block."""

from __future__ import annotations

import asyncio
import sys
import time
from types import TracebackType
from typing import Any, Final

from dj_mercury import report
from dj_mercury.options import SETTING, MercuryError, Options, resolve
from dj_mercury.record import Recorder, RoundTrip, Site
from dj_mercury.verdict import Duplicate, Repeated, exact_duplicates, failures, repeated_queries

_UNSET: Final[Any] = object()
clock = time.perf_counter


class Result:
    """What one monitored block cost. Filled in when the block ends."""

    def __init__(self, options: Options, where: Site) -> None:
        self.options = options
        self.where = where
        self.round_trips: list[RoundTrip] = []
        self.repeated: list[Repeated] = []
        self.duplicates: list[Duplicate] = []
        self.failures: list[str] = []
        self.stopwatch_ms = 0.0

    @property
    def queries(self) -> int:
        return len(self.round_trips)

    @property
    def most_rows(self) -> int:
        return max((trip.rows for trip in self.round_trips), default=0)

    @property
    def round_trip_cost_ms(self) -> float | None:
        """Round trips times `round_trip_ms`: a floor, and `None` when it is unset."""
        each = self.options.round_trip_ms
        return None if each is None else self.queries * each

    @property
    def passed(self) -> bool:
        return not self.failures

    def report(self) -> str:
        return report.text(self)

    def _finish(self, trips: list[RoundTrip], stopwatch_ms: float) -> None:
        self.round_trips = trips
        self.stopwatch_ms = stopwatch_ms
        self.repeated = repeated_queries(trips, self.options)
        self.duplicates = exact_duplicates(trips)
        self.failures = failures(trips, self.repeated, self.duplicates, self.round_trip_cost_ms, self.options)


class _Monitor:
    def __init__(self, result: Result) -> None:
        self._result = result
        self._recorder = Recorder()
        self._started = 0.0

    def __enter__(self) -> Result:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            pass
        else:
            # Queries in an async test run on another thread, where nothing would be counted.
            raise MercuryError("performance_monitor() does not work inside an async test yet.")
        self._recorder.start()
        self._started = clock()
        return self._result

    def __exit__(
        self, raised: type[BaseException] | None, error: BaseException | None, trace: TracebackType | None
    ) -> None:
        stopwatch_ms = (clock() - self._started) * 1000
        self._recorder.stop()
        self._result._finish(self._recorder.trips, stopwatch_ms)
        report.add(self._result)
        # The block's own exception is the news. Mercury never replaces it.
        if raised is None and self._result.failures:
            raise AssertionError(self._result.report())


def performance_monitor(
    *,
    queries: int | None = _UNSET,
    rows: int | None = _UNSET,
    round_trip_cost_ms: float | None = _UNSET,
    round_trip_ms: float | None = _UNSET,
    repeats: int = _UNSET,
    duplicates: bool = _UNSET,
) -> _Monitor:
    """Count the round trips of the `with` block and fail it when they are a bug.

    Each argument overrides the test file's `MERCURY_PERFORMANCE_TESTING`, which
    overrides the project's settings. `None` removes a limit for this block.
    """
    given = {
        "queries": queries,
        "rows": rows,
        "round_trip_cost_ms": round_trip_cost_ms,
        "round_trip_ms": round_trip_ms,
        "repeats": repeats,
        "duplicates": duplicates,
    }
    caller = sys._getframe(1)
    module = caller.f_globals
    options = resolve(
        module.get(SETTING),
        module.get("__name__", "the test file"),
        {key: value for key, value in given.items() if value is not _UNSET},
    )
    code = caller.f_code
    return _Monitor(Result(options, Site(code.co_filename, caller.f_lineno, code.co_qualname)))
