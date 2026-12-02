# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The hunt: watch every page the tests load and note the queries that repeat."""

from __future__ import annotations

import json
import os
from collections import defaultdict
from dataclasses import replace
from pathlib import Path
from typing import Any

from django.test.client import Client

from dj_mercury.options import Options, resolve
from dj_mercury.record import Recorder
from dj_mercury.verdict import count, exact_duplicates, repeated_queries

ENV = "MERCURY_HUNT"
# Test data is small: a loop over two rows is still a loop, and nothing here fails a test.
REPEATS = 2
_SHAPE_WIDTH = 500
_request = Client.request


def start(output: str) -> None:
    """Begin a hunt whose report goes to `output`. Worker processes join through `ENV`."""
    os.environ[ENV] = os.path.abspath(output)
    notes(output).unlink(missing_ok=True)
    join()


def join() -> None:
    """Watch this process's test client, if a hunt is on."""
    if os.environ.get(ENV):
        Client.request = _watched


def notes(output: str) -> Path:
    """Where findings wait until the run ends: one JSON line each, from every process."""
    return Path(f"{output}.notes")


def _watched(self: Client, **request: Any) -> Any:
    recorder = Recorder()
    recorder.start()
    try:
        return _request(self, **request)
    finally:
        recorder.stop()
        _note(f"{request.get('REQUEST_METHOD', 'GET')} {request.get('PATH_INFO', '')}", recorder.trips)


def _options() -> Options:
    return replace(resolve(None, "", {}), repeats=REPEATS)


def _note(page: str, trips: list[Any]) -> None:
    """A finding never fails the test that met it. It is written down."""
    found = [("repeated query", str(r.site), r.shape, r.count) for r in repeated_queries(trips, _options())]
    found += [("exact duplicate", d.where, d.shape, d.count) for d in exact_duplicates(trips)]
    if not found:
        return
    lines = "".join(
        json.dumps(
            {"kind": kind, "where": where, "shape": shape[:_SHAPE_WIDTH], "count": count, "page": page}
        )
        + "\n"
        for kind, where, shape, count in found
    )
    # One write per page, appended: worker processes share the file.
    with notes(os.environ[ENV]).open("a") as file:
        file.write(lines)


def finish(output: str) -> str:
    """Write the hunt's report from the notes and say how many findings it holds."""
    file = notes(output)
    found = [json.loads(line) for line in file.read_text().splitlines()] if file.exists() else []
    file.unlink(missing_ok=True)
    os.environ.pop(ENV, None)
    Client.request = _request
    groups: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for note in found:
        groups[note["kind"], note["where"], note["shape"]].append(note)
    # The page everyone loads outranks the one bad page: page loads first, then the count.
    ranked = sorted(
        groups.items(), key=lambda item: (-len(item[1]), -max(n["count"] for n in item[1]), item[0])
    )
    Path(output).write_text(_markdown(ranked))
    return count(len(ranked), "finding")


def _markdown(ranked: list[tuple[tuple[str, str, str], list[dict[str, Any]]]]) -> str:
    lines = [
        "# Mercury hunt",
        "",
        f"{count(len(ranked), 'finding')} in the pages the tests loaded. Most seen first. None failed.",
    ]
    for (kind, where, shape), seen in ranked:
        worst = max(seen, key=lambda note: note["count"])
        lines += [
            "",
            f"## {kind}, {worst['count']} times from `{where}`",
            "",
            f"- seen on {count(len(seen), 'page load')}, worst on `{worst['page']}`",
            "",
            "```sql",
            shape,
            "```",
        ]
    return "\n".join(lines) + "\n"
