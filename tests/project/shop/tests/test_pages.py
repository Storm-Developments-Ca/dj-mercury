import os

from django.test import TestCase

from shop.models import Item


class PageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for number in range(4):
            Item.objects.create(name=f"item {number}")

    def test_items(self):
        self.assertEqual(self.client.get("/items/").status_code, 200)
        Item.objects.create(name="a fifth")
        self.assertEqual(self.client.get("/items/").status_code, 200)

    def test_pair(self):
        for _ in range(3):
            self.assertEqual(self.client.get("/pair/").status_code, 200)

    def test_about(self):
        self.assertEqual(self.client.get("/about/").content, b"4")
        self.assertFalse(os.environ.get("FIXTURE_FAIL"))
