"""Tests for aquagrid.metrics.jain_index.

Run: python3 -m unittest tests.test_metrics -v
"""
import unittest
from aquagrid.metrics import jain_index


class JainIndexTests(unittest.TestCase):
    def test_perfect_equality_is_one(self):
        self.assertAlmostEqual(jain_index([0.5, 0.5, 0.5]), 1.0)

    def test_one_district_gets_everything_is_one_over_n(self):
        self.assertAlmostEqual(jain_index([1.0, 0.0, 0.0, 0.0]), 0.25)

    def test_partial_inequality(self):
        self.assertAlmostEqual(jain_index([1.0, 0.5]), 0.9)

    def test_scale_does_not_matter(self):
        self.assertAlmostEqual(jain_index([2, 4, 6]), jain_index([20, 40, 60]))

    def test_nobody_served_counts_as_equal(self):
        self.assertAlmostEqual(jain_index([0, 0, 0]), 1.0)

    def test_empty_input_is_an_error(self):
        with self.assertRaises(ValueError):
            jain_index([])

    def test_negative_values_are_an_error(self):
        with self.assertRaises(ValueError):
            jain_index([1.0, -1.0])


if __name__ == '__main__':
    unittest.main()
