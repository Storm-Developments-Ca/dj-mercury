# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""A query's shape: the query with its values removed."""

from django.test import SimpleTestCase

from dj_mercury.shape import is_transaction_control, shape


class ShapeTests(SimpleTestCase):
    def test_queries_that_differ_only_in_values_share_a_shape(self):
        same = [
            ('SELECT * FROM "app_user" WHERE "id" = 1', 'SELECT * FROM "app_user" WHERE "id" = 999'),
            ("SELECT * FROM t WHERE name = 'ann'", "SELECT * FROM t WHERE name = 'o''brien'"),
            ("SELECT * FROM t WHERE price > 1.5", "SELECT * FROM t WHERE price > 20"),
            ("SELECT * FROM t WHERE id = %s", "SELECT * FROM t WHERE id = 7"),
            ("SELECT * FROM t WHERE id = %(pk)s", "SELECT * FROM t WHERE id = $1"),
            ("SELECT * FROM t WHERE id IN (1, 2, 3)", "SELECT * FROM t WHERE id IN (%s)"),
            ("INSERT INTO t (a, b) VALUES (%s, %s), (%s, %s)", "INSERT INTO t (a, b) VALUES (1, 'x')"),
            ("SELECT  *\n FROM t\tWHERE id = 1", "SELECT * FROM t WHERE id = 2"),
        ]
        for one, other in same:
            with self.subTest(one=one):
                self.assertEqual(shape(one), shape(other))

    def test_the_values_are_gone_and_the_structure_stays(self):
        self.assertEqual(
            shape('SELECT "a"."id" FROM "a" WHERE ("a"."n" = \'zebra\' AND "a"."k" IN (4, 5)) LIMIT 21'),
            'SELECT "a"."id" FROM "a" WHERE ("a"."n" = ? AND "a"."k" IN (?)) LIMIT ?',
        )

    def test_names_holding_digits_or_quotes_are_not_values(self):
        self.assertEqual(shape('SELECT t1.col2 FROM "table3" t1'), 'SELECT t1.col2 FROM "table3" t1')
        self.assertEqual(shape("SELECT `col'1` FROM [tab 2]"), "SELECT `col'1` FROM [tab 2]")
        self.assertEqual(shape('SELECT "it""s" FROM t'), 'SELECT "it""s" FROM t')

    def test_different_queries_keep_different_shapes(self):
        self.assertNotEqual(shape("SELECT a FROM t WHERE id = 1"), shape("SELECT b FROM t WHERE id = 1"))
        self.assertNotEqual(shape("SELECT a FROM t WHERE id = 1"), shape("SELECT a FROM t WHERE id > 1"))

    def test_savepoint_names_are_values(self):
        self.assertEqual(shape('SAVEPOINT "s140_x1"'), "SAVEPOINT ?")
        self.assertEqual(shape('RELEASE SAVEPOINT "s140_x2"'), "RELEASE SAVEPOINT ?")
        self.assertEqual(shape("ROLLBACK TO SAVEPOINT s140_x3"), "ROLLBACK TO SAVEPOINT ?")

    def test_transaction_control_is_told_apart_from_queries(self):
        for control in ["SAVEPOINT ?", "RELEASE SAVEPOINT ?", "ROLLBACK TO SAVEPOINT ?", "BEGIN", "commit"]:
            self.assertTrue(is_transaction_control(control), control)
        for query in ['SELECT "begin" FROM t', "UPDATE t SET a = ?", "DELETE FROM t"]:
            self.assertFalse(is_transaction_control(query), query)
