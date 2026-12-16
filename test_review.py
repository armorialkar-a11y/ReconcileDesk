import unittest
from review import groups, load, report


class Reviews(unittest.TestCase):
    def test_demo(self):
        self.assertEqual([len(g) for g in groups(load('demo.csv'), .8)], [3, 2, 1, 1, 1])

    def test_threshold(self):
        self.assertEqual(len(groups(load('demo.csv'), 1)), 6)

    def test_short(self):
        rows = [(1, 'A', 'Да!'), (2, 'B', 'да'), (3, 'B', 'Даа')]
        self.assertEqual(len(groups(rows, .1)), 2)

    def test_escaping(self):
        self.assertNotIn('<script>', report([(1, '<script>', '<script>')], .8))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            groups([], 0)
