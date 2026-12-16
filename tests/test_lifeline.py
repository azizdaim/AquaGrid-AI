"""Tests for the lifeline policy and district minimums (Milestone 7).

They check the rule (critical in full, then everyone to their minimum in
turns, then extras by priority), never whether lifeline is better.
"""
import unittest

from aquagrid.agents import DistrictAgent
from aquagrid.model import Node, Pipe, WaterNetwork
from aquagrid.policies import POLICIES
from aquagrid.scenarios import SCENARIOS
from aquagrid.simulator import run_simulation
from aquagrid.state import CityState


def city(supply, critical_demand=0):
    """R pipes straight to A (priority 5) and B (priority 1), both demand 100."""
    nodes = [Node('R', 'R', 'reservoir', 0, 0, storage=supply),
             Node('A', 'A', 'district', 10, 10, demand=100, priority=5),
             Node('B', 'B', 'district', 10, -10, demand=100, priority=1)]
    pipes = [Pipe('R', 'A', 1000, 1), Pipe('R', 'B', 1000, 1)]
    if critical_demand:
        nodes.append(Node('C', 'C', 'district', -10, 0, demand=critical_demand,
                          priority=10, critical=True))
        pipes.append(Pipe('R', 'C', 1000, 1))
    return CityState.initial(WaterNetwork(nodes, pipes))


class MinimumTests(unittest.TestCase):
    def minimum(self, demand, critical=False):
        node = Node('D', 'D', 'district', 0, 0, demand=demand, critical=critical)
        return DistrictAgent(node, CityState(None, {}, {'D': demand}, {'D': 0})).minimum()

    def test_rounds_up_to_at_least_half(self):
        self.assertEqual(self.minimum(221), 111)
        self.assertEqual(self.minimum(220), 110)

    def test_critical_minimum_is_full_demand(self):
        self.assertEqual(self.minimum(180, critical=True), 180)


class LifelinePolicyTests(unittest.TestCase):
    def test_minimums_first_then_extras_by_priority(self):
        state = city(supply=140)
        POLICIES['lifeline'](state)
        self.assertEqual(state.received, {'A': 90, 'B': 50})

    def test_minimums_that_cannot_all_be_met_are_filled_in_turns(self):
        state = city(supply=80)  # priority order inside tier 1 would give A 50, B 30
        POLICIES['lifeline'](state)
        self.assertEqual(state.received, {'A': 40, 'B': 40})

    def test_critical_district_is_served_in_full_before_any_minimum(self):
        state = city(supply=80, critical_demand=50)
        POLICIES['lifeline'](state)
        self.assertEqual(state.received['C'], 50)
        self.assertEqual(state.received['A'] + state.received['B'], 30)


class BelowMinimumMetricTests(unittest.TestCase):
    def test_recorded_for_every_policy_in_hourly_runs(self):
        for policy in POLICIES:
            for record in run_simulation('combined', 24, policy=policy)['history']:
                below = sum(1 for d in record['districts'] if not d['critical']
                            and d['delivered'] < -(-d['demand'] // 2))
                self.assertEqual(record['metrics']['districts_below_minimum'], below)

    def test_every_scenario_runs_with_rationing(self):
        for key in SCENARIOS:
            with self.subTest(scenario=key):
                run_simulation(key, 24, policy='lifeline', ration_horizon=12)


if __name__ == '__main__':
    unittest.main()
