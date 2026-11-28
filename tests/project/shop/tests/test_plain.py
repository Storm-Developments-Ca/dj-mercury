from django.test import TestCase

from shop.models import Item

# This file talks about performance_monitor and dj_mercury, and uses neither.


class PlainTests(TestCase):
    def test_nothing_monitored(self):
        self.assertEqual(Item.objects.count(), 0)
