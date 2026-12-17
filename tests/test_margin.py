"""Milestone 11: safe_lifeline aims above half the reading by the meters' rated error."""
import math
import unittest

from aquagrid import SCENARIOS, run_simulation
from aquagrid.agents import DistrictAgent
from aquagrid.experiment import MAIN_POLICIES
from aquagrid.model import Node, make_city
from aquagrid.policies import POLICIES
from aquagrid.state import CityState

NOISY = dict(hours=24, demand_noise=0.1, failure_rate=0.02)


def agent(reading, error, critical=False):
    node = Node('D', 'D', 'district', 0, 0, demand=100, critical=critical)
    return DistrictAgent(node, CityState(None, {}, {'D': 100}, {'D': 0},
                                         observed={'D': reading}, meter_error=error))


def short_city(error, policy):
    """Every meter under-reads by the full rated error, and water is scarce."""
    state = CityState.initial(make_city(), supply_multiplier=0.05)
    state.observed = {d: math.ceil(v * (1 - error)) for d, v in state.demand.items()}
    state.meter_error = error
    POLICIES[policy](state)
    return [d for d in state.demand if not state.network.nodes[d].critical
            and state.received[d] < math.ceil(0.5 * state.demand[d])]


class SafeMinimumTests(unittest.TestCase):
    def test_formula(self):
        self.assertEqual(agent(80, 0.2).safe_minimum(), math.ceil(0.5 * 80 / 0.8))
        self.assertEqual(agent(80, 0.0).safe_minimum(), agent(80, 0.0).minimum())
        self.assertEqual(agent(80, 0.2, critical=True).safe_minimum(), 80)

    def test_never_above_the_reading(self):
        for reading in (1, 7, 80, 333):
            for error in (0, 0.1, 0.2, 0.37, 0.5):
                self.assertLessEqual(agent(reading, error).safe_minimum(), reading)

    def test_worst_case_reading_still_reaches_the_true_half(self):
        # True demand 100 read 20% low: the target still covers half of 100.
        self.assertGreaterEqual(agent(80, 0.2).safe_minimum(), 50)


class SafeLifelineTests(unittest.TestCase):
    def test_equals_lifeline_with_exact_meters(self):
        for key in SCENARIOS:
            for seed in range(3):
                a = run_simulation(key, seed=seed, policy='lifeline', **NOISY)['history']
                b = run_simulation(key, seed=seed, policy='safe_lifeline', **NOISY)['history']
                self.assertEqual([(h['metrics'], h['districts']) for h in a],
                                 [(h['metrics'], h['districts']) for h in b], key)

    def test_under_reading_meters_no_longer_leave_districts_below_half(self):
        self.assertTrue(short_city(0.2, 'lifeline'))  # the M10 failure, reproduced
        self.assertEqual(short_city(0.2, 'safe_lifeline'), [])

    def test_simulator_tells_agents_the_rated_error(self):
        run = run_simulation('drought', seed=1, policy='safe_lifeline', sensor_error=0.2, **NOISY)
        self.assertEqual(run['settings']['sensor_error'], 0.2)
        self.assertTrue(any('safe minimum' in line for h in run['history']
                            for line in h['decision_log']))

    def test_earlier_experiments_keep_their_five_policies(self):
        self.assertEqual(MAIN_POLICIES, ['static', 'greedy', 'coordinated', 'decentralized', 'lifeline'])
        self.assertIn('safe_lifeline', POLICIES)


if __name__ == '__main__':
    unittest.main()
