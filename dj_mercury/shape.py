# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""A query's shape: the query with its values removed."""

from __future__ import annotations

import re

# Quoted names are kept. Strings, numbers and placeholders are values.
_TOKEN = re.compile(
    r"""
    (?P<name>"(?:[^"]|"")*"|`[^`]*`|\[[^\]]*\])
    | (?P<value>'(?:[^']|'')*'|%s|%\(\w+\)s|\$\d+|(?<![\w.])\d+(?:\.\d+)?(?![\w.]))
    """,
    re.VERBOSE,
)
_SAVEPOINT = re.compile(r"(?i)\b(SAVEPOINT)\s+(?:\"[^\"]*\"|`[^`]*`|\w+)")
_LIST = re.compile(r"\(\s*\?(?:\s*,\s*\?)*\s*\)")
_ROWS = re.compile(r"\(\?\)(?:\s*,\s*\(\?\))+")
_CONTROL = ("SAVEPOINT", "RELEASE", "ROLLBACK", "BEGIN", "COMMIT", "START TRANSACTION")


def shape(sql: str) -> str:
    """Two queries that differ only in their values have the same shape."""
    text = _SAVEPOINT.sub(r"\1 ?", sql)
    text = _TOKEN.sub(lambda found: found.group("name") or "?", text)
    # `IN (?, ?, ?)` and a three-row insert are the same shape as one.
    text = _ROWS.sub("(?)", _LIST.sub("(?)", text))
    return " ".join(text.split())


def is_transaction_control(query_shape: str) -> bool:
    """SAVEPOINT, RELEASE and the like: round trips, never findings."""
    return query_shape.upper().startswith(_CONTROL)
