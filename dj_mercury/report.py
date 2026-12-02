# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""What Mercury found: plain text per block, one Markdown file per run."""

from __future__ import annotations

import atexit
import multiprocessing
import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dj_mercury.monitor import Result

_SHAPE_WIDTH = 240
_run: list[Result] = []
_state = {"output": "", "registered": False, "warned": False}


def text(result: Result) -> str:
    """One block, for the terminal. Shapes only: a value is never printed."""
    verdict = "passed" if result.passed else "FAILED"
    lines = [
        f"Mercury {verdict}: {result.where} in {result.where.function}",
        f"  round trips      {result.queries}" + _limit(result.options.queries),
    ]
    cost = result.round_trip_cost_ms
    if cost is not None:
        each = result.options.round_trip_ms
        lines.append(f"  round-trip cost  at least {cost:g} ms, at {each:g} ms per round trip")
    lines.append(f"  stopwatch        {result.stopwatch_ms:.1f} ms on this machine, never a reason to fail")
    lines.append(f"  most rows        {result.most_rows} from one query" + _limit(result.options.rows))
    for repeat in result.repeated:
        lines += [f"  repeated query   {repeat.count} times from {repeat.site}", _indented(repeat.shape)]
    for duplicate in result.duplicates:
        lines += [
            f"  exact duplicate  {duplicate.count} times from {duplicate.where}",
            _indented(duplicate.shape),
        ]
    return "\n".join(lines + [f"  fails: {failure}" for failure in result.failures])


def markdown(results: list[Result]) -> str:
    """The whole run. Passing blocks are listed too."""
    failed = [result for result in results if not result.passed]
    lines = [
        "# Mercury report",
        "",
        f"{len(results)} monitored blocks: {len(results) - len(failed)} passed, {len(failed)} failed.",
        "",
        "| Block | Verdict | Round trips | Round-trip cost | Stopwatch | Most rows |",
        "|---|---|---|---|---|---|",
    ]
    for result in results:
        cost = result.round_trip_cost_ms
        lines.append(
            f"| `{result.where}` {result.where.function} | {'passed' if result.passed else 'FAILED'} "
            f"| {result.queries} | {'not set' if cost is None else f'{cost:g} ms'} "
            f"| {result.stopwatch_ms:.1f} ms | {result.most_rows} |"
        )
    for result in failed:
        lines += ["", f"## FAILED `{result.where}` {result.where.function}", ""]
        lines += [f"- {failure}" for failure in result.failures]
        for shape in [r.shape for r in result.repeated] + [d.shape for d in result.duplicates]:
            lines += ["", "```sql", shape, "```"]
    return "\n".join(lines) + "\n"


def add(result: Result) -> None:
    """Keep the block for the run report, if the project asked for one."""
    path = _state["output"] or result.options.report_file
    if not path:
        return
    if multiprocessing.parent_process() is not None:
        if not _state["warned"]:
            print("Mercury: no report file is written under --parallel.", file=sys.stderr)
            _state["warned"] = True
        return
    _run.append(result)
    if not _state["registered"]:
        # Django has no end-of-run signal, so the file is written as the process exits.
        atexit.register(write, str(path))
        _state["registered"] = True


def write(path: str) -> None:
    """Replace the report file with this run."""
    Path(path).write_text(markdown(_run), encoding="utf-8")


def set_output(path: str) -> None:
    """`manage.py mercury --output`: one file for this run, whatever settings say."""
    _state["output"] = path


def _limit(limit: int | None) -> str:
    return "" if limit is None else f" (limit {limit})"


def _indented(shape: str) -> str:
    clipped = shape if len(shape) <= _SHAPE_WIDTH else shape[: _SHAPE_WIDTH - 3] + "..."
    return f"      {clipped}"
