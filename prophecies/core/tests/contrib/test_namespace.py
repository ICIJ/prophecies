from django.test import TestCase
from prophecies.core.contrib.namespace import get_path


class TestNamespace(TestCase):

    def test_it_gets_path_on_list(self):
        obj = [0, 1, 2]
        self.assertEqual(get_path(obj, 1), 1)
        self.assertEqual(get_path(obj, 2), 2)

    def test_it_gets_default_on_list(self):
        obj = [0, 1, 2]
        self.assertEqual(get_path(obj, 10, 10), 10)

    def test_it_gets_path_on_dict(self):
        obj = {'a': 0, 'b': 1, 'c': 2}
        self.assertEqual(get_path(obj, 'a'), 0)
        self.assertEqual(get_path(obj, 'b'), 1)

    def test_it_gets_default_on_dict(self):
        obj = {'a': 0, 'b': 1, 'c': 2}
        self.assertEqual(get_path(obj, 'd', 3), 3)

    def test_it_gets_path_on_nested_list(self):
        obj = {'a': {'b': {'c': [0, 1, 2]}}}
        self.assertEqual(get_path(obj, 'a.b.c.2'), 2)

    def test_it_gets_path_on_nested_dict(self):
        obj = {'a': {'b': {'c': 2}}}
        self.assertEqual(get_path(obj, 'a.b.c'), 2)

    def test_it_gets_default_on_nested_list(self):
        obj = {'a': {'b': {'c': [0, 1, 2]}}}
        self.assertEqual(get_path(obj, 'a.b.c.10', 10), 10)

    def test_it_gets_default_on_nested_dict(self):
        obj = {'a': {'b': {'c': 2}}}
        self.assertEqual(get_path(obj, 'a.b.c.d', 3), 3)

    def test_it_gets_default_on_int(self):
        obj = 10
        self.assertEqual(get_path(obj, 'a.b.c.d', 3), 3)

    def test_it_gets_default_on_string(self):
        obj = 'foo'
        self.assertEqual(get_path(obj, 'a.b.c.d', 3), 3)
