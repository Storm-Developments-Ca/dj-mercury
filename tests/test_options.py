# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The three layers: settings, the test file, the call."""

from django.test import SimpleTestCase, override_settings

from dj_mercury import MercuryError, performance_monitor
from dj_mercury.options import Options, resolve

SETTINGS = {"queries": 20, "round_trip_ms": 2, "repeats": 5}


class LayerTests(SimpleTestCase):
    def test_nothing_configured_gives_the_defaults_and_no_limits(self):
        self.assertEqual(resolve(None, "tests.x", {}), Options())
        self.assertEqual(Options().repeats, 3)
        self.assertIs(Options().duplicates, True)
        self.assertIsNone(Options().queries)

    @override_settings(MERCURY_PERFORMANCE_TESTING=SETTINGS)
    def test_a_layer_changes_only_the_keys_it_names(self):
        options = resolve({"queries": 8}, "tests.x", {"repeats": 4})
        self.assertEqual((options.queries, options.round_trip_ms, options.repeats), (8, 2, 4))

    @override_settings(MERCURY_PERFORMANCE_TESTING=SETTINGS)
    def test_the_nearest_layer_wins(self):
        self.assertEqual(resolve({"queries": 8}, "tests.x", {"queries": 3}).queries, 3)
        self.assertEqual(resolve({"queries": 8}, "tests.x", {}).queries, 8)
        self.assertEqual(resolve(None, "tests.x", {}).queries, 20)

    @override_settings(MERCURY_PERFORMANCE_TESTING=SETTINGS)
    def test_none_removes_a_limit_a_farther_layer_set(self):
        self.assertIsNone(resolve(None, "tests.x", {"queries": None}).queries)

    def test_an_unknown_key_names_itself_and_its_layer(self):
        with self.assertRaisesMessage(MercuryError, "MERCURY_PERFORMANCE_TESTING in tests.x: unknown"):
            resolve({"querys": 1}, "tests.x", {})
        with (
            override_settings(MERCURY_PERFORMANCE_TESTING={"querys": 1}),
            self.assertRaisesMessage(
                MercuryError, "settings.MERCURY_PERFORMANCE_TESTING: unknown option 'querys'"
            ),
        ):
            resolve(None, "tests.x", {})
        with self.assertRaisesMessage(MercuryError, "performance_monitor(): unknown option 'querys'"):
            resolve(None, "tests.x", {"querys": 1})

    def test_the_call_refuses_an_unknown_argument(self):
        with self.assertRaises(TypeError):
            performance_monitor(querys=1)

    def test_the_report_file_is_set_in_settings_only(self):
        with override_settings(MERCURY_PERFORMANCE_TESTING={"report_file": "report.md"}):
            self.assertEqual(resolve(None, "tests.x", {}).report_file, "report.md")
        with self.assertRaisesMessage(MercuryError, "Set it in settings"):
            resolve({"report_file": "report.md"}, "tests.x", {})
        with self.assertRaisesMessage(MercuryError, "Set it in settings"):
            resolve(None, "tests.x", {"report_file": "report.md"})

    def test_a_value_of_the_wrong_kind_is_refused(self):
        refused = [
            {"queries": True},
            {"queries": -1},
            {"queries": 1.5},
            {"queries": "5"},
            {"rows": -1},
            {"repeats": 1},
            {"repeats": None},
            {"duplicates": None},
            {"duplicates": 1},
            {"round_trip_ms": -0.5},
            {"round_trip_ms": True},
            {"round_trip_cost_ms": "fast"},
        ]
        for layer in refused:
            with self.subTest(layer=layer), self.assertRaises(MercuryError):
                resolve(None, "tests.x", layer)
        allowed = {"queries": 0, "rows": 0, "repeats": 2, "duplicates": False, "round_trip_ms": 0.5}
        self.assertEqual(resolve(None, "tests.x", allowed).round_trip_ms, 0.5)

    def test_a_layer_that_is_not_a_dict_is_refused(self):
        with self.assertRaisesMessage(MercuryError, "must be a dict, not list"):
            resolve([("queries", 1)], "tests.x", {})
        with (
            override_settings(MERCURY_PERFORMANCE_TESTING="queries=1"),
            self.assertRaisesMessage(MercuryError, "settings.MERCURY_PERFORMANCE_TESTING must be a dict"),
        ):
            resolve(None, "tests.x", {})
