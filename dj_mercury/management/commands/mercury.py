"""`manage.py mercury`: run the performance tests and nothing else."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

from django.core.management.base import CommandParser
from django.core.management.commands.test import Command as TestCommand

from dj_mercury import report
from dj_mercury.discovery import performance_tests

NO_TESTS_EXIT = 5


class Command(TestCommand):  # type: ignore[misc]
    help = "Runs only the tests that use performance_monitor()."

    def add_arguments(self, parser: CommandParser) -> None:
        super().add_arguments(parser)
        parser.add_argument("--output", help="Write the run's Markdown report to this file.")

    def handle(self, *test_labels: str, **options: Any) -> None:
        output = options.pop("output")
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
