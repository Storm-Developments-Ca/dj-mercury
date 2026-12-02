# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Finding the performance tests in a file's source."""

from pathlib import Path
from textwrap import dedent

from django.test import SimpleTestCase

from dj_mercury.discovery import performance_tests, tests_in

PROJECT = Path(__file__).parent / "project"


def found(source: str) -> list[str]:
    return tests_in(dedent(source))


class TestsInTests(SimpleTestCase):
    def test_a_test_that_monitors_is_found_and_its_neighbour_is_not(self):
        source = """
            from dj_mercury import performance_monitor

            class T(TestCase):
                def test_monitored(self):
                    with performance_monitor(queries=1):
                        pass

                def test_ordinary(self):
                    pass

                def helper_not_a_test(self):
                    with performance_monitor():
                        pass
            """
        self.assertEqual(found(source), ["T.test_monitored"])

    def test_a_test_is_found_through_a_function_or_method_of_the_same_file(self):
        source = """
            from dj_mercury import performance_monitor

            def measured():
                with performance_monitor():
                    pass

            def twice_removed():
                return measured()

            class T(TestCase):
                def _measured(self):
                    with performance_monitor():
                        pass

                def test_through_a_function(self):
                    measured()

                def test_through_two_functions(self):
                    twice_removed()

                def test_through_a_method(self):
                    self._measured()

                def test_ordinary(self):
                    unrelated()
            """
        self.assertEqual(
            found(source),
            ["T.test_through_a_function", "T.test_through_two_functions", "T.test_through_a_method"],
        )

    def test_the_monitor_is_found_under_another_name(self):
        renamed = """
            from dj_mercury import performance_monitor as watch

            class T(TestCase):
                def test_it(self):
                    with watch():
                        pass
            """
        by_module = """
            import dj_mercury as mercury

            class T(TestCase):
                def test_it(self):
                    with mercury.performance_monitor():
                        pass
            """
        self.assertEqual(found(renamed), ["T.test_it"])
        self.assertEqual(found(by_module), ["T.test_it"])

    def test_a_mention_is_not_a_use(self):
        mentions = """
            # performance_monitor from dj_mercury would go here
            class T(TestCase):
                def test_it(self):
                    note = "performance_monitor()"
            """
        another = """
            from elsewhere import performance_monitor

            class T(TestCase):
                def test_it(self):
                    with performance_monitor():
                        pass
            """
        imported_only = """
            from dj_mercury import performance_monitor

            class T(TestCase):
                def test_it(self):
                    pass
            """
        for source in (mentions, another, imported_only):
            self.assertEqual(found(source), [])

    def test_helpers_that_call_each_other_do_not_loop_forever(self):
        source = """
            from dj_mercury import performance_monitor

            def ping():
                pong()

            def pong():
                ping()

            class T(TestCase):
                def test_it(self):
                    ping()
            """
        self.assertEqual(found(source), [])

    def test_a_method_does_not_borrow_another_classs_helper(self):
        source = """
            from dj_mercury import performance_monitor

            class A(TestCase):
                def _measured(self):
                    with performance_monitor():
                        pass

            class B(TestCase):
                def test_it(self):
                    self._measured()
            """
        self.assertEqual(found(source), [])


class PerformanceTestsTests(SimpleTestCase):
    def test_a_folder_gives_dotted_labels_for_its_performance_tests_only(self):
        self.assertEqual(
            performance_tests([PROJECT]),
            [
                "shop.tests.test_shop.ShopTests.test_direct",
                "shop.tests.test_shop.ShopTests.test_through_a_function",
                "shop.tests.test_shop.ShopTests.test_through_a_method",
            ],
        )

    def test_a_single_file_or_a_folder_named_twice_is_read_once(self):
        file = PROJECT / "shop" / "tests" / "test_shop.py"
        self.assertEqual(len(performance_tests([file])), 3)
        self.assertEqual(len(performance_tests([PROJECT, PROJECT / "shop"])), 3)
        self.assertEqual(performance_tests([PROJECT / "shop" / "tests" / "test_plain.py"]), [])
