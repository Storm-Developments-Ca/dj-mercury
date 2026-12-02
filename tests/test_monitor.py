# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""One monitored block: what it records, and what makes it fail."""

from pathlib import Path
from unittest import mock

from django.db import connection, connections, transaction
from django.test import TestCase

from dj_mercury import MercuryError, monitor, performance_monitor
from tests.app.models import Customer, Order

HERE = Path(__file__)


def line_of(marker: str) -> int:
    """The line of this file that carries `marker` as a trailing comment."""
    lines = HERE.read_text().splitlines()
    return next(number for number, line in enumerate(lines, 1) if line.rstrip().endswith(f"# {marker}"))


class MonitorTests(TestCase):
    databases = frozenset({"default", "other"})

    @classmethod
    def setUpTestData(cls):
        for name in ("ann", "bob", "cyd"):
            Order.objects.create(customer=Customer.objects.create(name=name))

    def test_a_block_records_each_round_trip_with_its_rows(self):
        with performance_monitor() as result:
            names = [customer.name for customer in Customer.objects.all()]
            total = Order.objects.count()
            present = Customer.objects.filter(name="nobody").exists()
        self.assertEqual((names, total, present), (["ann", "bob", "cyd"], 3, False))
        self.assertEqual(result.queries, 3)
        self.assertEqual([trip.rows for trip in result.round_trips], [3, 1, 0])
        self.assertEqual({trip.kind for trip in result.round_trips}, {"database"})
        self.assertEqual({trip.alias for trip in result.round_trips}, {"default"})
        self.assertEqual(result.most_rows, 3)
        self.assertTrue(result.passed)

    def test_the_result_is_empty_until_the_block_ends_and_recording_then_stops(self):
        with performance_monitor() as result:
            Customer.objects.count()
            self.assertEqual(result.queries, 0)
        Customer.objects.count()
        self.assertEqual(result.queries, 1)
        self.assertEqual(connection.execute_wrappers, [])

    def test_a_round_trip_names_the_line_of_this_file_that_caused_it(self):
        with performance_monitor() as result:
            Customer.objects.count()  # the counted line
        site = result.round_trips[0].site
        self.assertEqual((Path(site.file), site.line), (HERE, line_of("the counted line")))
        self.assertEqual(
            site.function, "MonitorTests.test_a_round_trip_names_the_line_of_this_file_that_caused_it"
        )
        self.assertEqual(str(site), f"tests/test_monitor.py:{site.line}")

    def test_django_mercury_and_libraries_are_never_the_projects_line(self):
        import django

        from dj_mercury import record

        elsewhere = {name: "/nowhere" for name in ("stdlib", "platstdlib", "purelib", "platlib")}
        for cached in (record._not_the_project, record._is_project):
            cached.cache_clear()
            self.addCleanup(cached.cache_clear)
        with mock.patch.object(record.sysconfig, "get_paths", return_value=elsewhere):
            self.assertFalse(record._is_project(django.__file__))
            self.assertFalse(record._is_project(record.__file__))
            self.assertFalse(record._is_project("<frozen importlib._bootstrap>"))
            self.assertFalse(record._is_project("/nowhere/unittest/case.py"))
            self.assertTrue(record._is_project(__file__))

    def test_a_loop_fails_with_no_limit_written_and_names_its_line(self):
        with self.assertRaises(AssertionError) as raised, performance_monitor() as result:
            for order in Order.objects.all():
                order.customer.name  # the loop line
        (repeat,) = result.repeated
        self.assertEqual((repeat.count, repeat.site.line), (3, line_of("the loop line")))
        self.assertEqual(result.failures, [f"A query repeated 3 times from {repeat.site}."])
        message = str(raised.exception)
        self.assertIn(f"repeated query   3 times from tests/test_monitor.py:{repeat.site.line}", message)
        self.assertIn('FROM "app_customer" WHERE "app_customer"."id" = ?', message)
        self.assertIn("Mercury FAILED: tests/test_monitor.py:", message)

    def test_the_same_shape_from_three_different_lines_passes(self):
        first, second, third = Customer.objects.values_list("pk", flat=True)
        with performance_monitor() as result:
            Customer.objects.get(pk=first)
            Customer.objects.get(pk=second)
            Customer.objects.get(pk=third)
        self.assertEqual((result.queries, result.repeated, result.failures), (3, [], []))

    def test_a_loop_over_two_rows_passes_and_three_is_the_default(self):
        Order.objects.filter(customer__name="cyd").delete()
        with performance_monitor() as result:
            for order in Order.objects.all():
                order.customer.name
        self.assertEqual((result.queries, result.repeated), (3, []))
        with self.assertRaises(AssertionError), performance_monitor(repeats=2):
            for order in Order.objects.all():
                order.customer.name

    def test_the_same_query_with_the_same_values_fails_unless_switched_off(self):
        with self.assertRaises(AssertionError) as raised, performance_monitor() as result:
            Customer.objects.filter(name="zebra-secret").count()  # first duplicate
            Customer.objects.filter(name="zebra-secret").count()  # second duplicate
        (duplicate,) = result.duplicates
        self.assertEqual(duplicate.count, 2)
        self.assertEqual(
            [site.line for site in duplicate.sites], [line_of("first duplicate"), line_of("second duplicate")]
        )
        first, second = duplicate.sites
        self.assertEqual(
            result.failures, [f"The same query with the same values ran 2 times, from {first}, {second}."]
        )
        self.assertIn("exact duplicate  2 times from", str(raised.exception))
        with performance_monitor(duplicates=False) as result:
            Customer.objects.filter(name="zebra-secret").count()
            Customer.objects.filter(name="zebra-secret").count()
        self.assertEqual((len(result.duplicates), result.failures), (1, []))

    def test_different_values_are_not_a_duplicate(self):
        with performance_monitor() as result:
            Customer.objects.filter(name="ann").count()
            Customer.objects.filter(name="bob").count()
        self.assertEqual(result.duplicates, [])

    def test_no_report_ever_shows_a_value(self):
        from dj_mercury import report

        with performance_monitor(duplicates=False) as result:
            Customer.objects.filter(name="zebra-secret").count()
            Customer.objects.filter(name="zebra-secret").count()
        self.assertEqual(len(result.duplicates), 1)
        self.assertNotIn("zebra", result.report())
        self.assertNotIn("zebra", report.markdown([result]))
        self.assertIn('"app_customer"."name" = ?', result.report())

    def test_a_query_limit_fails_only_when_exceeded(self):
        with performance_monitor(queries=2) as result:
            Customer.objects.count()
            Order.objects.count()
        self.assertTrue(result.passed)
        with self.assertRaises(AssertionError) as raised, performance_monitor(queries=1) as result:
            Customer.objects.count()
            Order.objects.count()
        self.assertEqual(result.failures, ["2 round trips, over the limit of 1."])
        self.assertIn("round trips      2 (limit 1)", str(raised.exception))

    def test_a_row_limit_sees_what_a_query_count_cannot(self):
        with performance_monitor(queries=1, rows=3) as result:
            list(Customer.objects.all())
        self.assertTrue(result.passed)
        with self.assertRaises(AssertionError), performance_monitor(queries=1, rows=2) as result:
            list(Customer.objects.all())
        self.assertEqual(result.failures, ["One query returned 3 rows, over the limit of 2."])
        with self.assertRaises(AssertionError), performance_monitor(rows=0) as result:
            list(Customer.objects.all()[:1])
        self.assertEqual(result.failures, ["One query returned 1 row, over the limit of 0."])

    def test_round_trip_cost_is_arithmetic_and_absent_without_a_distance(self):
        with performance_monitor() as result:
            Customer.objects.count()
        self.assertIsNone(result.round_trip_cost_ms)
        self.assertNotIn("round-trip cost", result.report())
        with performance_monitor(round_trip_ms=2) as result:
            Customer.objects.count()
            Order.objects.count()
            Customer.objects.exists()
        self.assertEqual(result.round_trip_cost_ms, 6)
        self.assertIn("round-trip cost  at least 6 ms, at 2 ms per round trip", result.report())

    def test_round_trip_cost_fails_against_a_written_limit(self):
        with performance_monitor(round_trip_ms=2, round_trip_cost_ms=4) as result:
            Customer.objects.count()
            Order.objects.count()
        self.assertTrue(result.passed)
        with (
            self.assertRaises(AssertionError),
            performance_monitor(round_trip_ms=2.5, round_trip_cost_ms=4) as result,
        ):
            Customer.objects.count()
            Order.objects.count()
        self.assertEqual(result.failures, ["Round-trip cost of 5 ms, over the limit of 4 ms."])

    def test_stopwatch_time_is_reported_and_never_fails(self):
        with (
            mock.patch.object(monitor, "clock", side_effect=[10.0, 10.5]),
            performance_monitor(queries=1) as result,
        ):
            Customer.objects.count()
        self.assertEqual(result.stopwatch_ms, 500.0)
        self.assertTrue(result.passed)
        self.assertIn("stopwatch        500.0 ms on this machine, never a reason to fail", result.report())

    def test_the_blocks_own_exception_is_never_replaced(self):
        with self.assertRaises(ZeroDivisionError), performance_monitor() as result:
            for order in Order.objects.all():
                order.customer.name
            1 / 0
        self.assertEqual(len(result.failures), 1)
        self.assertEqual(connection.execute_wrappers, [])

    def test_every_configured_database_is_counted(self):
        Customer.objects.using("other").create(name="dee")
        with performance_monitor() as result:
            Customer.objects.count()
            Customer.objects.using("other").count()
        self.assertEqual([trip.alias for trip in result.round_trips], ["default", "other"])
        self.assertEqual(connections["other"].execute_wrappers, [])

    def test_the_same_query_on_two_databases_is_not_a_duplicate(self):
        with performance_monitor() as result:
            Customer.objects.filter(name="ann").count()
            Customer.objects.using("other").filter(name="ann").count()
        self.assertEqual(result.duplicates, [])

    def test_savepoints_are_round_trips_and_never_findings(self):
        with performance_monitor() as result:
            for _ in range(3):
                with transaction.atomic():
                    pass
        self.assertEqual(result.queries, 6)
        self.assertEqual({trip.shape for trip in result.round_trips}, {"SAVEPOINT ?", "RELEASE SAVEPOINT ?"})
        self.assertEqual((result.repeated, result.duplicates, result.failures), ([], [], []))

    def test_a_cursor_used_twice_counts_each_querys_rows_once(self):
        with performance_monitor(duplicates=False) as result, connection.cursor() as cursor:
            cursor.execute("SELECT id FROM app_customer")
            cursor.fetchall()
            cursor.execute("SELECT id FROM app_customer WHERE name = %s", ["ann"])
            cursor.fetchone()
            cursor.fetchone()
            cursor.execute("SELECT id FROM app_customer")
            cursor.fetchmany(2)
        self.assertEqual([trip.rows for trip in result.round_trips], [3, 1, 2])

    def test_a_raw_query_with_no_parameters_still_gets_a_shape(self):
        with performance_monitor() as result, connection.cursor() as cursor:
            cursor.execute("SELECT id FROM app_customer WHERE name = 'ann' AND id > 0")
        self.assertEqual(result.round_trips[0].shape, "SELECT id FROM app_customer WHERE name = ? AND id > ?")

    async def test_an_async_test_is_refused_out_loud(self):
        with (
            self.assertRaisesMessage(MercuryError, "does not work inside an async test"),
            performance_monitor(),
        ):
            pass
        self.assertEqual(connection.execute_wrappers, [])

    def test_blocks_may_nest_and_each_counts_its_own(self):
        with performance_monitor() as outer:
            Customer.objects.count()
            with performance_monitor() as inner:
                Order.objects.count()
        self.assertEqual((outer.queries, inner.queries), (2, 1))
