"""Milestone 14: safe_lifeline across believed meter ratings, with the true error fixed."""
import unittest

from aquagrid import run_simulation
from aquagrid.experiment import ALL, break_even, evaluate, run_one, summary


class SweepTests(unittest.TestCase):
    def test_believing_no_error_is_plain_lifeline(self):
        args = dict(hours=24, demand_noise=0.1, failure_rate=0.02, seed=3, sensor_error=0.2)
        strip = lambda run: [{k: v for k, v in h.items() if k != 'decision_log'} for h in run['history']]
        self.assertEqual(strip(run_simulation('combined', policy='lifeline', **args)),  # logs differ only in the name
                         strip(run_simulation('combined', policy='safe_lifeline', rated_error=0.0, **args)))

    def test_arms_and_hypotheses_match_the_plan(self):
        from aquagrid.experiment import SWEEP_ARMS, SWEEP_HYPOTHESES, SWEEP_RATINGS
        self.assertEqual(SWEEP_RATINGS, [0.0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3])
        self.assertEqual(SWEEP_ARMS, [('coordinated', None)] + [('safe_lifeline', r) for r in SWEEP_RATINGS])
        rows = [run_one(sc, p, s, None, 0.2, rated=r) for sc in ALL for p, r in SWEEP_ARMS for s in (0, 1)]
        result = evaluate(rows, SWEEP_HYPOTHESES)
        self.assertEqual([(h['id'], len(h['checks'])) for h in result], [('W1', 2), ('W2', 5), ('W3', 2)])
        first = summary(rows, SWEEP_HYPOTHESES)['hypotheses'][0]['checks'][0]
        self.assertEqual((first['a'], first['b']),
                         ('safe_lifeline at meter error 0.2 believing 0.15', 'coordinated at meter error 0.2'))

    def test_break_even_is_the_smallest_rating_clear_of_zero_everywhere(self):
        curve = {0.1: {'drought': (0.5, 0.2, 0.8), 'combined': (1.0, 0.5, 1.5)},
                 0.15: {'drought': (-0.2, -0.4, 0.1), 'combined': (-0.5, -0.8, -0.2)},  # drought crosses 0
                 0.2: {'drought': (-0.3, -0.5, -0.1), 'combined': (-1.0, -1.3, -0.7)},
                 0.25: {'drought': (-0.4, -0.6, -0.2), 'combined': (-1.2, -1.5, -0.9)}}
        self.assertEqual(break_even(curve), 0.2)
        self.assertIsNone(break_even({0.1: curve[0.1]}))


if __name__ == '__main__':
    unittest.main()
