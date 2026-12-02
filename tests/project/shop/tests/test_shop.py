# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

import os

from django.test import TestCase

from dj_mercury import performance_monitor
from shop.models import Item


def count_items():
    with performance_monitor():
        return Item.objects.count()


class ShopTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for number in range(3):
            Item.objects.create(name=f"item {number}")

    def _listed(self):
        with performance_monitor(queries=1):
            return list(Item.objects.all())

    def test_direct(self):
        with performance_monitor(queries=1):
            Item.objects.count()
        if os.environ.get("FIXTURE_FAIL"):
            with performance_monitor(queries=0):
                Item.objects.count()

    def test_through_a_function(self):
        self.assertEqual(count_items(), 3)

    def test_through_a_method(self):
        self.assertEqual(len(self._listed()), 3)

    def test_ordinary(self):
        self.assertEqual(Item.objects.count(), 3)
