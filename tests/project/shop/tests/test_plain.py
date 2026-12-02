# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

from django.test import TestCase

from shop.models import Item

# This file talks about performance_monitor and dj_mercury, and uses neither.


class PlainTests(TestCase):
    def test_nothing_monitored(self):
        self.assertEqual(Item.objects.count(), 0)
