"""Milestone 13: the agents may believe their meters are better than they are."""
import math
import unittest

from aquagrid import run_simulation
from aquagrid.experiment import ALL, evaluate, label, paired, run_all, run_one, summary

NOISY = dict(hours=24, demand_noise=0.1, failure_rate=0.02, seed=3)


def below_min(**kwargs):
    return [h['metrics']['districts_below_minimum'] for h in run_simulation('combined', **NOISY, **kwargs)['history']]


class RatedErrorTests(unittest.TestCase):
    def test_left_out_the_agents_believe_the_truth(self):
        a = run_simulation('combined', policy='safe_lifeline', sensor_error=0.2, **NOISY)
        b = run_simulation('combined', policy='safe_lifeline', sensor_error=0.2, rated_error=0.2, **NOISY)
        self.assertEqual(a['history'], b['history'])

    def test_only_safe_lifeline_reads_the_rating(self):
        self.assertEqual(below_min(policy='coordinated', sensor_error=0.2),
                         below_min(policy='coordinated', sensor_error=0.2, rated_error=0.1))
        self.assertNotEqual(below_min(policy='safe_lifeline', sensor_error=0.2),
                            below_min(policy='safe_lifeline', sensor_error=0.2, rated_error=0.1))

    def test_a_lower_rating_gives_a_smaller_margin(self):
        from tests.test_margin import agent
        self.assertEqual(agent(80, 0.1).safe_minimum(), math.ceil(0.5 * 80 / 0.9))
        self.assertLess(agent(80, 0.1).safe_minimum(), agent(80, 0.2).safe_minimum())

    def test_rejects_impossible_ratings(self):
        for bad in (-0.1, 0.6):
            with self.assertRaises(ValueError):
                run_simulation('normal', rated_error=bad)


class MisratedExperimentTests(unittest.TestCase):
    def test_rows_carry_the_rating_and_pair_by_it(self):
        row = run_one('drought', 'safe_lifeline', 0, None, 0.2, rated=0.1)
        self.assertEqual(row['rated'], 0.1)
        rows = run_all([0, 1], ['drought'], ['safe_lifeline'], [None], sensors=[0.2], rateds=[None, 0.1])
        # a three-item condition means the agents believe the truth
        self.assertEqual(paired(rows, 'below_min_hours', 'drought', ('safe_lifeline', None, 0.2),
                                ('safe_lifeline', None, 0.2, None)), [0, 0])
        self.assertEqual(label(('safe_lifeline', None, 0.2, 0.1)),
                         'safe_lifeline at meter error 0.2 believing 0.1')
        self.assertEqual(label(('safe_lifeline', None, 0.2)), 'safe_lifeline at meter error 0.2')

    def test_misrated_hypotheses_match_the_plan(self):
        from aquagrid.experiment import MISRATED_ARMS, MISRATED_HYPOTHESES
        self.assertEqual(MISRATED_ARMS, [('coordinated', None), ('lifeline', None),
                                         ('safe_lifeline', None), ('safe_lifeline', 0.1)])
        rows = [run_one(sc, p, s, None, 0.2, rated=r) for sc in ALL for p, r in MISRATED_ARMS for s in (0, 1)]
        result = evaluate(rows, MISRATED_HYPOTHESES)
        self.assertEqual([(h['id'], len(h['checks'])) for h in result], [('R1', 2), ('R2', 2), ('R3', 2)])
        first = summary(rows, MISRATED_HYPOTHESES)['hypotheses'][0]['checks'][0]
        self.assertEqual((first['a'], first['b']),
                         ('safe_lifeline at meter error 0.2 believing 0.1', 'lifeline at meter error 0.2'))


if __name__ == '__main__':
    unittest.main()
