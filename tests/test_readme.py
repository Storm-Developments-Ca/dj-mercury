# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The README's numbers, examples and option table are kept true here."""

import ast
import re
import tomllib
from dataclasses import fields
from pathlib import Path

from django.test import TestCase

from dj_mercury import performance_monitor
from dj_mercury.options import Options, resolve
from tests.app.models import Customer, Order

REPO = Path(__file__).parent.parent
README = (REPO / "README.md").read_text()


def blocks(language: str) -> list[str]:
    return re.findall(rf"```{language}\n(.*?)```", README, re.DOTALL)


def labels(report: str) -> set[str]:
    """The fixed words that open each line of a block's report."""
    return {
        re.split(r"\s{2,}|:", line.strip())[0]
        for line in report.splitlines()
        if not line.startswith("      ")
    }


class ReadmeTests(TestCase):
    def test_the_badges_match_the_repository(self):
        # Parsed, not searched: test_discovery.py holds test code inside strings.
        tests = sum(
            isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name.startswith("test")
            for file in (REPO / "tests").glob("test_*.py")
            for cls in ast.parse(file.read_text()).body
            if isinstance(cls, ast.ClassDef)
            for node in cls.body
        )
        sources = sum(1 for file in (REPO / "dj_mercury").rglob("*.py") if file.read_text().strip())
        project = tomllib.loads((REPO / "pyproject.toml").read_text())["project"]
        for badge in (
            f"badge/tests-{tests}-",
            f"badge/source_files-{sources}-",
            f"badge/dependencies-{len(project['dependencies'])}-",
        ):
            self.assertIn(badge, README, "update the number in the README badge")

    def test_every_python_example_is_python(self):
        examples = blocks("python")
        self.assertEqual(len(examples), 2)
        for example in examples:
            compile(example, "README.md", "exec")

    def test_the_option_table_lists_every_option_and_no_other(self):
        listed = re.findall(r"^\| `(\w+)` \|", README, re.MULTILINE)
        self.assertEqual(listed, [field.name for field in fields(Options)])
        self.assertIn(
            f"| `repeats` | one line sends the same query this many times | `{Options().repeats}` |", README
        )

    def test_the_settings_in_the_example_are_real_options(self):
        written = re.findall(r"MERCURY_PERFORMANCE_TESTING = (\{.*\})", README)
        self.assertEqual(len(written), 2)
        project, file = (eval(layer) for layer in written)
        with self.settings(MERCURY_PERFORMANCE_TESTING=project):
            options = resolve(file, "orders.tests", {"queries": 3, "duplicates": False})
        self.assertEqual((options.queries, options.round_trip_ms, options.duplicates), (3, 2, False))

    def test_the_sample_report_has_the_lines_a_real_report_has(self):
        for name in ("ann", "bob", "cyd"):
            Order.objects.create(customer=Customer.objects.create(name=name))
        with self.assertRaises(AssertionError), performance_monitor(queries=1, round_trip_ms=2) as result:
            for order in Order.objects.all():
                order.customer.name
        (sample,) = (block for block in blocks("text") if block.startswith("Mercury FAILED"))
        self.assertEqual(labels(sample), labels(result.report()))

    def test_the_documented_exit_status_is_the_commands(self):
        from dj_mercury.management.commands.mercury import NO_TESTS_EXIT

        self.assertIn(f"exits with\nstatus {NO_TESTS_EXIT} and runs nothing", README)
