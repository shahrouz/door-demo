import unittest

from app.score import total


class TotalTests(unittest.TestCase):
    def test_adds_points(self):
        self.assertEqual(total([3, 4]), 7)
        self.assertEqual(total([10, 20, 30]), 60)

    def test_no_points_is_zero(self):
        self.assertEqual(total([]), 0)


if __name__ == "__main__":
    unittest.main()
