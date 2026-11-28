"""`manage.py mercury` and the run report, driven from outside on a tiny project."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

from django.test import SimpleTestCase

REPO = Path(__file__).parent.parent
PROJECT = Path(__file__).parent / "project"


def django(*arguments: str, **environment: str) -> subprocess.CompletedProcess[str]:
    """Run a management command in the fixture project, as a developer would."""
    env = {**os.environ, "PYTHONPATH": str(REPO), "DJANGO_SETTINGS_MODULE": "settings", **environment}
    env = {key: value for key, value in env.items() if value != ""}
    return subprocess.run(
        [sys.executable, "-m", "django", *arguments], cwd=PROJECT, env=env, capture_output=True, text=True
    )


class CommandTests(SimpleTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.report = self.folder / "report.md"

    def test_it_runs_the_performance_tests_and_nothing_else(self):
        run = django("mercury")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("Mercury found 3 performance tests:", run.stdout)
        self.assertIn("  shop.tests.test_shop.ShopTests.test_through_a_method", run.stdout)
        self.assertNotIn("test_ordinary", run.stdout)
        self.assertNotIn("test_plain", run.stdout)
        self.assertIn("Ran 3 tests", run.stderr)

    def test_a_label_may_be_an_app_a_module_or_a_path(self):
        for label in ("shop", "shop.tests.test_shop", "shop/tests", "shop/tests/test_shop.py"):
            with self.subTest(label=label):
                run = django("mercury", label)
                self.assertIn("Ran 3 tests", run.stderr)

    def test_finding_nothing_exits_five_without_running_a_single_test(self):
        run = django("mercury", "shop/tests/test_plain.py")
        self.assertEqual(run.returncode, 5)
        self.assertIn("found no test that uses performance_monitor()", run.stderr)
        self.assertNotIn("Ran", run.stderr)

    def test_a_label_that_is_nothing_is_refused(self):
        run = django("mercury", "no_such_app")
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("cannot find 'no_such_app'", run.stderr)
        self.assertNotIn("Ran", run.stderr)

    def test_output_writes_the_runs_report(self):
        run = django("mercury", "--output", str(self.report))
        self.assertEqual(run.returncode, 0, run.stderr)
        text = self.report.read_text()
        self.assertIn("3 monitored blocks: 3 passed, 0 failed.", text)
        self.assertIn("ShopTests.test_direct | passed | 1 | 2 ms |", text)
        self.assertIn("`shop/tests/test_shop.py:", text)

    def test_output_wins_over_the_file_settings_name(self):
        settings_file = self.folder / "from-settings.md"
        run = django("mercury", "--output", str(self.report), MERCURY_REPORT=str(settings_file))
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertTrue(self.report.exists())
        self.assertFalse(settings_file.exists())

    def test_a_failing_block_fails_the_command_and_is_in_the_report(self):
        run = django("mercury", "--output", str(self.report), FIXTURE_FAIL="1")
        self.assertEqual(run.returncode, 1)
        text = self.report.read_text()
        self.assertIn("4 monitored blocks: 3 passed, 1 failed.", text)
        self.assertIn("- 1 round trips, over the limit of 0.", text)
        self.assertIn("## FAILED `shop/tests/test_shop.py:", text)

    def test_djangos_own_options_still_work(self):
        run = django("mercury", "--keepdb", "--noinput", "--buffer", "-v", "2")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("test_direct (shop.tests.test_shop.ShopTests.test_direct) ... ok", run.stderr)


class RunReportTests(SimpleTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.report = self.folder / "report.md"

    def test_no_file_is_written_unless_settings_name_one(self):
        run = django("test", MERCURY_REPORT="")
        self.assertIn("Ran 5 tests", run.stderr)
        self.assertEqual(list(self.folder.iterdir()), [])
        self.assertEqual([path.name for path in PROJECT.glob("*.md")], [])

    def test_an_ordinary_test_run_writes_the_file_settings_name(self):
        run = django("test", MERCURY_REPORT=str(self.report))
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("3 monitored blocks: 3 passed, 0 failed.", self.report.read_text())

    def test_a_second_run_replaces_the_file(self):
        django("test", MERCURY_REPORT=str(self.report), FIXTURE_FAIL="1")
        self.assertIn("4 monitored blocks", self.report.read_text())
        django("test", MERCURY_REPORT=str(self.report))
        text = self.report.read_text()
        self.assertIn("3 monitored blocks", text)
        self.assertEqual(text.count("# Mercury report"), 1)

    def test_a_run_with_no_monitored_block_writes_nothing(self):
        django("test", "shop.tests.test_plain", MERCURY_REPORT=str(self.report))
        self.assertFalse(self.report.exists())

    def test_a_parallel_run_writes_nothing_and_says_so(self):
        run = django("test", "--parallel", "2", MERCURY_REPORT=str(self.report))
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertFalse(self.report.exists())
        self.assertIn("Mercury: no report file is written under --parallel.", run.stderr)
