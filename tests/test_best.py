import unittest

from app.score import best


class BestTests(unittest.TestCase):
    def test_best_is_highest(self):
        self.assertEqual(best([3, 9, 4]), 9)
