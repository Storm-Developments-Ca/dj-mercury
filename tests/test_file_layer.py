# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The middle layer: a dict at the top of the test file."""

from django.test import TestCase, override_settings

from dj_mercury import performance_monitor
from tests.app.models import Customer

MERCURY_PERFORMANCE_TESTING = {"queries": 1}


class FileLayerTests(TestCase):
    def test_the_files_limit_applies_to_a_block_that_names_none(self):
        with self.assertRaises(AssertionError), performance_monitor() as result:
            Customer.objects.count()
            Customer.objects.exists()
        self.assertEqual(result.failures, ["2 round trips, over the limit of 1."])

    def test_the_call_overrides_the_file(self):
        with performance_monitor(queries=2) as result:
            Customer.objects.count()
            Customer.objects.exists()
        self.assertTrue(result.passed)

    @override_settings(MERCURY_PERFORMANCE_TESTING={"queries": 9, "round_trip_ms": 4})
    def test_the_file_overrides_settings_and_inherits_the_rest(self):
        with performance_monitor() as result:
            Customer.objects.count()
        self.assertEqual((result.options.queries, result.options.round_trip_ms), (1, 4))
        self.assertEqual(result.round_trip_cost_ms, 4)

    def test_none_at_the_call_removes_the_files_limit(self):
        with performance_monitor(queries=None) as result:
            Customer.objects.count()
            Customer.objects.exists()
        self.assertIsNone(result.options.queries)
        self.assertTrue(result.passed)

    def test_the_block_knows_where_it_was_written(self):
        with performance_monitor() as result:
            pass
        self.assertEqual(result.where.function, "FileLayerTests.test_the_block_knows_where_it_was_written")
        self.assertTrue(str(result.where).startswith("tests/test_file_layer.py:"))
