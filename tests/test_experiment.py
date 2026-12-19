"""Tests for the experiment framework (Milestone 8).

They use tiny runs only and check the machinery, never the results.
"""
import unittest

from aquagrid.experiment import ALL, SENSOR_HYPOTHESES, evaluate, paired, run_all, summary
from aquagrid.metrics import bootstrap_ci, longest_shortfall_hours, negotiation_stats
from aquagrid.model import Node, Pipe, WaterNetwork
from aquagrid.policies import POLICIES
from aquagrid.state import CityState


class BootstrapTests(unittest.TestCase):
    def test_constant_data_gives_a_point_interval(self):
        self.assertEqual(bootstrap_ci([3.0] * 20), (3.0, 3.0))

    def test_same_seed_same_interval_and_it_contains_the_mean(self):
        data = [0, 0, 0, 1, 0, 5, 0, 2, 0, 9, 0, 0, 3, 0, 1]
        low, high = bootstrap_ci(data, seed=7)
        self.assertEqual((low, high), bootstrap_ci(data, seed=7))
        self.assertLessEqual(low, sum(data) / len(data))
        self.assertGreaterEqual(high, sum(data) / len(data))
        self.assertLess(low, high)


class LongestShortfallTests(unittest.TestCase):
    def test_hand_worked_example(self):
        self.assertEqual(longest_shortfall_hours([100, 90, 94, 99, 80, 70, 60]), 3)

    def test_edges(self):
        self.assertEqual(longest_shortfall_hours([100, 95, 99]), 0)  # 95 is not below 95
        self.assertEqual(longest_shortfall_hours([10, 20]), 2)
        self.assertEqual(longest_shortfall_hours([]), 0)


class NegotiationStatsTests(unittest.TestCase):
    def test_counts_match_the_contract_failure_city(self):
        # Same city as the M5 contract-failure test: round 1 has 2 announcements,
        # 2 bids, 2 awards, 1 failed; round 2 has B's announcement and no route left.
        nodes = [Node('R', 'R', 'reservoir', 0, 0, storage=100),
                 Node('J', 'J', 'junction', 10, 0),
                 Node('A', 'A', 'district', 20, 10, demand=20, priority=1),
                 Node('B', 'B', 'district', 20, -10, demand=20, priority=1)]
        network = WaterNetwork(nodes, [Pipe('R', 'J', 20, 1), Pipe('J', 'A', 100, 1),
                                       Pipe('J', 'B', 100, 1)])
        _, log = POLICIES['decentralized'](CityState.initial(network))
        self.assertEqual(negotiation_stats(log),
                         {'rounds': 2, 'announcements': 3, 'bids': 2, 'awards': 2, 'failed': 1})

    def test_centralized_logs_have_no_negotiation(self):
        self.assertEqual(negotiation_stats(['Coordinator assigned 20 units'])['rounds'], 0)


class ExperimentTests(unittest.TestCase):
    def tiny(self):
        return run_all(seeds=[0, 1], scenarios=['combined'],
                       policies=['coordinated', 'lifeline'], rations=[None])

    def test_tiny_run_is_reproducible(self):
        untimed = lambda rows: [{k: v for k, v in r.items() if k != 'runtime_ms'} for r in rows]
        rows = self.tiny()
        self.assertEqual(len(rows), 4)
        self.assertEqual(untimed(rows), untimed(self.tiny()))  # timing is the one thing that varies

    def test_paired_differences_are_seed_by_seed(self):
        rows = self.tiny()
        by = {(r['policy'], r['seed']): r['below_min_hours'] for r in rows}
        diffs = paired(rows, 'below_min_hours', 'combined',
                       ('lifeline', None, 0.0), ('coordinated', None, 0.0))
        self.assertEqual(diffs, [by['lifeline', s] - by['coordinated', s] for s in (0, 1)])


class VerdictTests(unittest.TestCase):
    def rows(self, gap):
        """Synthetic: coordinated's hospital % is `gap` points above static's on every seed."""
        return [{'scenario': 'x', 'policy': p, 'ration': None, 'sensor': 0.0, 'seed': s,
                 'hospital_pct': 50 + s + (gap if p == 'coordinated' else 0)}
                for p in ('coordinated', 'static') for s in range(10)]

    def hypothesis(self, rule):
        return [('T', 'test', [('x', 'hospital_pct', ('coordinated', None, 0.0),
                                ('static', None, 0.0), rule)])]

    def test_rules(self):
        self.assertTrue(evaluate(self.rows(5), self.hypothesis('above_0'))[0]['supported'])
        self.assertFalse(evaluate(self.rows(0), self.hypothesis('above_0'))[0]['supported'])
        self.assertTrue(evaluate(self.rows(0.5), self.hypothesis('within_1'))[0]['supported'])
        self.assertFalse(evaluate(self.rows(1.5), self.hypothesis('within_1'))[0]['supported'])
        self.assertTrue(evaluate(self.rows(-2), self.hypothesis('below_0'))[0]['supported'])


class SummaryTests(unittest.TestCase):
    def test_summary_carries_exactly_the_evaluated_verdicts(self):
        rows = run_all([0, 1], ALL, list(POLICIES), [None, 12])
        result = summary(rows)
        self.assertEqual(result['seeds'], 2)
        self.assertEqual([(h['id'], h['supported']) for h in result['hypotheses']],
                         [(h['id'], h['supported']) for h in evaluate(rows)])
        self.assertEqual(set(result['decentralization_cost']), set(ALL))



class SensorExperimentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = run_all([0, 1], ALL, ['static', 'coordinated', 'decentralized', 'lifeline'],
                           [None], sensors=[0.0, 0.2])

    def test_rows_record_the_meter_error_and_waste(self):
        self.assertEqual({r['sensor'] for r in self.rows}, {0.0, 0.2})
        self.assertTrue(all(r['wasted'] == 0 for r in self.rows if r['sensor'] == 0.0))
        self.assertTrue(any(r['wasted'] > 0 for r in self.rows if r['sensor'] == 0.2))

    def test_pairs_by_meter_error(self):
        same = paired(self.rows, 'served_pct', 'normal', ('coordinated', None, 0.2),
                      ('coordinated', None, 0.2))
        self.assertEqual(same, [0, 0])
        self.assertNotEqual(paired(self.rows, 'served_pct', 'normal', ('coordinated', None, 0.2),
                                   ('coordinated', None, 0.0)), [0, 0])

    def test_sensor_hypotheses_match_the_plan(self):
        result = evaluate(self.rows, SENSOR_HYPOTHESES)
        self.assertEqual([(h['id'], len(h['checks'])) for h in result],
                         [('S1', 5), ('S2', 15), ('S3', 2), ('S4', 2)])

    def test_summary_labels_the_meter_error(self):
        result = summary(self.rows, SENSOR_HYPOTHESES)
        first = result['hypotheses'][0]['checks'][0]
        self.assertEqual((first['a'], first['b']), ('coordinated at meter error 0.2', 'coordinated'))



class MarginExperimentTests(unittest.TestCase):
    def test_margin_hypotheses_match_the_plan(self):
        from aquagrid.experiment import MARGIN_HYPOTHESES, MARGIN_POLICIES
        self.assertEqual(MARGIN_POLICIES, ['coordinated', 'lifeline', 'safe_lifeline'])
        rows = run_all([0, 1], ALL, MARGIN_POLICIES, [None], sensors=[0.2])
        result = evaluate(rows, MARGIN_HYPOTHESES)
        self.assertEqual([(h['id'], len(h['checks'])) for h in result],
                         [('M1', 2), ('M2', 2), ('M3', 5)])
        first = summary(rows, MARGIN_HYPOTHESES)['hypotheses'][0]['checks'][0]
        self.assertEqual((first['a'], first['b']),
                         ('safe_lifeline at meter error 0.2', 'coordinated at meter error 0.2'))


if __name__ == '__main__':
    unittest.main()
