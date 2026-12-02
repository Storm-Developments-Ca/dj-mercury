# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Turns a block's round trips into findings and failures."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from dj_mercury.options import Options
from dj_mercury.record import RoundTrip, Site
from dj_mercury.shape import is_transaction_control


@dataclass(frozen=True)
class Repeated:
    """One query shape sent from one line of the project, `count` times."""

    shape: str
    site: Site
    count: int


@dataclass(frozen=True)
class Duplicate:
    """One query sent with the same values, `count` times."""

    shape: str
    sites: tuple[Site, ...]
    count: int

    @property
    def where(self) -> str:
        """The lines it was sent from, for a sentence."""
        return ", ".join(str(site) for site in self.sites) or "an unknown line"


def repeated_queries(trips: list[RoundTrip], options: Options) -> list[Repeated]:
    """Same shape, same line: a loop. Three different lines are three decisions."""
    counts: dict[tuple[str, Site], int] = defaultdict(int)
    for trip in trips:
        if trip.site is not None and not is_transaction_control(trip.shape):
            counts[trip.shape, trip.site] += 1
    return [Repeated(s, site, n) for (s, site), n in counts.items() if n >= options.repeats]


def exact_duplicates(trips: list[RoundTrip]) -> list[Duplicate]:
    groups: dict[tuple[str, str, str], list[RoundTrip]] = defaultdict(list)
    for trip in trips:
        if not is_transaction_control(trip.shape):
            groups[trip.alias, trip.sql, trip.values].append(trip)
    return [
        Duplicate(group[0].shape, tuple(dict.fromkeys(t.site for t in group if t.site)), len(group))
        for group in groups.values()
        if len(group) > 1
    ]


def failures(
    trips: list[RoundTrip],
    repeated: list[Repeated],
    duplicates: list[Duplicate],
    cost_ms: float | None,
    options: Options,
) -> list[str]:
    """Why the block fails, one sentence each. Stopwatch time is never here."""
    found = [f"A query repeated {r.count} times from {r.site}." for r in repeated]
    if options.duplicates:
        found += [
            f"The same query with the same values ran {d.count} times, from {d.where}." for d in duplicates
        ]
    if options.queries is not None and len(trips) > options.queries:
        found.append(f"{count(len(trips), 'round trip')}, over the limit of {options.queries}.")
    most = max((trip.rows for trip in trips), default=0)
    if options.rows is not None and most > options.rows:
        found.append(f"One query returned {count(most, 'row')}, over the limit of {options.rows}.")
    limit = options.round_trip_cost_ms
    if limit is not None and cost_ms is not None and cost_ms > limit:
        found.append(f"Round-trip cost of {cost_ms:g} ms, over the limit of {limit:g} ms.")
    return found


def count(n: int, noun: str) -> str:
    """`1 row`, `2 rows`."""
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"
