# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""`manage.py mercury`: run the performance tests and nothing else."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

from django.core.management.base import CommandParser
from django.core.management.commands.test import Command as TestCommand

from dj_mercury import hunt, report
from dj_mercury.discovery import performance_tests

NO_TESTS_EXIT = 5


class Command(TestCommand):  # type: ignore[misc]
    help = "Runs only the tests that use performance_monitor()."

    def add_arguments(self, parser: CommandParser) -> None:
        super().add_arguments(parser)
        parser.add_argument("--output", help="Write the run's Markdown report to this file.")
        parser.add_argument(
            "--hunt",
            action="store_true",
            help="Run every test, watch each page it loads, and report the queries that repeat.",
        )

    def handle(self, *test_labels: str, **options: Any) -> None:
        output = options.pop("output")
        if options.pop("hunt"):
            self._hunt(output or "mercury-hunt.md", test_labels, options)
            return
        found = performance_tests([_root(label) for label in test_labels] or [Path.cwd()])
        if not found:
            # An empty list would make Django run every test, so it never gets one.
            self.stderr.write("Mercury found no test that uses performance_monitor().")
            sys.exit(NO_TESTS_EXIT)
        self.stdout.write(f"Mercury found {len(found)} performance tests:")
        for label in found:
            self.stdout.write(f"  {label}")
        if output:
            report.set_output(output)
            if options.get("parallel"):
                self.stderr.write("Mercury: no report file is written under --parallel.")
        super().handle(*found, **options)

    def _hunt(self, output: str, test_labels: tuple[str, ...], options: dict[str, Any]) -> None:
        hunt.start(output)
        try:
            super().handle(*test_labels, **options)
        finally:
            # Failing tests exit the command, and the hunt still reports.
            self.stdout.write(f"Mercury hunt: {hunt.finish(output)}, in {output}")


def _root(label: str) -> Path:
    """A label is a path, or the dotted name of an app, a package or a module."""
    if Path(label).exists():
        return Path(label)
    spec = importlib.util.find_spec(label)
    if spec is None:
        raise SystemExit(f"Mercury cannot find {label!r} as a path or a module.")
    if spec.submodule_search_locations:
        return Path(next(iter(spec.submodule_search_locations)))
    return Path(str(spec.origin))
