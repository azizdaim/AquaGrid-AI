"""Tests for reservoir rationing (Milestone 6).

Rationing is a run setting for every policy. These tests check the rule and
its enforcement, never whether rationing is better: that is measured.
"""
import unittest

from aquagrid.agents import ReservoirAgent
from aquagrid.model import Node, make_city
from aquagrid.policies import POLICIES
from aquagrid.scenarios import SCENARIOS
from aquagrid.simulator import run_simulation
from aquagrid.state import CityState
from tests.test_policies import assert_correct


def reservoir_with(level):
    node = Node('R', 'R', 'reservoir', 0, 0)
    state = CityState(None, {'R': level}, {}, {})
    return ReservoirAgent(node, state), state


class RationRuleTests(unittest.TestCase):
    def test_hand_worked_example(self):
        # res = 100 + (3 - 1) * 10 = 120; this hour's share = 30 / 90; 120 / 3 = 40
        agent, _ = reservoir_with(100)
        self.assertEqual(agent.ration([30, 30, 30], inflow=10, horizon=3), 40)

    def test_allowance_never_exceeds_the_level(self):
        agent, _ = reservoir_with(100)  # res = 100 + 20 * 50 = 1100, share 1/2 -> 550
        self.assertEqual(agent.ration([60, 60], inflow=1000, horizon=2), 100)

    def test_rounds_up_so_a_reservoir_with_water_is_never_zero(self):
        agent, _ = reservoir_with(1)
        self.assertEqual(agent.ration([10] * 12, inflow=0, horizon=12), 1)


class EnforcementTests(unittest.TestCase):
    def test_release_above_the_allowance_is_rejected(self):
        _, state = reservoir_with(100)
        state.allowance = {'R': 40}
        self.assertEqual(state.available('R'), 40)
        with self.assertRaises(ValueError):
            state.release('R', 41)
        state.release('R', 30)
        self.assertEqual((state.reservoir_level['R'], state.available('R')), (70, 10))


class RationedRunTests(unittest.TestCase):
    def test_every_policy_respects_allowances(self):
        for policy in POLICIES:
            for key in SCENARIOS:
                with self.subTest(policy=policy, scenario=key):
                    result = run_simulation(key, 24, policy=policy, failure_rate=0.05,
                                            seed=1, ration_horizon=12)
                    self.assertEqual(result['settings']['ration_horizon'], 12)
                    for record in result['history']:
                        assert_correct(self, record)
                        for r in record['reservoirs']:
                            self.assertLessEqual(r['released'], r['allowance'])

    def test_off_by_default(self):
        self.assertEqual(run_simulation('drought', 24, ration_horizon=None),
                         run_simulation('drought', 24))

    def test_rationing_limits_releases_in_drought_but_not_normal(self):
        drought = run_simulation('drought', 24, ration_horizon=12)['history']
        normal = run_simulation('normal', 24, ration_horizon=12)['history']
        self.assertTrue(any(h['metrics']['rationed_reservoirs'] > 0 for h in drought))
        self.assertTrue(all(h['metrics']['rationed_reservoirs'] == 0 for h in normal))

    def test_invalid_horizon_is_rejected(self):
        for bad in (0, 73, 2.5, True):
            with self.subTest(horizon=bad), self.assertRaises(ValueError):
                run_simulation('normal', 24, ration_horizon=bad)


if __name__ == '__main__':
    unittest.main()
