"""Tests for allocation policies (Milestone 4).

These check that every policy is *correct* and behaves as defined.
They never assert which policy is *better*: that is measured, not tested.
"""
import unittest

from aquagrid.model import Node, Pipe, WaterNetwork, make_city
from aquagrid.policies import POLICIES, fixed_routes
from aquagrid.scenarios import SCENARIOS
from aquagrid.simulator import run_scenario, run_simulation
from aquagrid.state import CityState


def two_district_city(a_pipe_capacity=100):
    """R --(cap 40)-- J --> A (priority 5), B (priority 1); both demand 30."""
    nodes = [Node('R', 'R', 'reservoir', 0, 0, supply=100),
             Node('J', 'J', 'junction', 10, 0),
             Node('A', 'A', 'district', 20, 10, demand=30, priority=5),
             Node('B', 'B', 'district', 20, -10, demand=30, priority=1)]
    pipes = [Pipe('R', 'J', 40, 1), Pipe('J', 'A', a_pipe_capacity, 1), Pipe('J', 'B', 100, 1)]
    return WaterNetwork(nodes, pipes)


def assert_correct(test, record):
    """Water conserved, pipes within capacity, failed pipes empty, no one over-served."""
    m = record['metrics']
    test.assertEqual(m['delivered'], sum(r['released'] for r in record['reservoirs']))
    test.assertTrue(all(p['used'] <= p['capacity'] for p in record['pipes']))
    test.assertTrue(all(p['used'] == 0 for p in record['pipes'] if not p['active']))
    test.assertTrue(all(d['delivered'] <= d['demand'] for d in record['districts']))


class EveryPolicyIsCorrectTests(unittest.TestCase):
    def check(self, record):
        assert_correct(self, record)

    def test_snapshot_and_24_hours_for_every_scenario(self):
        for policy in POLICIES:
            for key in SCENARIOS:
                with self.subTest(policy=policy, scenario=key):
                    self.check(run_scenario(key, policy=policy))
                    result = run_simulation(key, 24, policy=policy, failure_rate=0.05, seed=1)
                    self.assertEqual(result['policy'], policy)
                    for record in result['history']:
                        self.check(record)

    def test_unknown_policy_is_rejected(self):
        with self.assertRaises(ValueError):
            run_scenario('normal', policy='magic')
        with self.assertRaises(ValueError):
            run_simulation('normal', 24, policy='magic')


class StaticPolicyTests(unittest.TestCase):
    def test_hospital_gets_nothing_while_its_fixed_route_is_broken(self):
        history = run_simulation('pipe_failure', 24, policy='static')['history']
        for h in history:
            hospital = next(d for d in h['districts'] if d['critical'])
            if 6 <= h['hour'] < 14:
                self.assertEqual(hospital['delivered'], 0, h['hour'])
            else:
                self.assertGreater(hospital['delivered'], 0, h['hour'])

    def test_every_transfer_uses_the_districts_fixed_route(self):
        routes = fixed_routes(make_city())
        for key in SCENARIOS:
            for t in run_scenario(key, policy='static')['transfers']:
                source, path, _ = routes[t['destination']]
                self.assertEqual((t['source'], t['path']), (source, path))


class GreedyPolicyTests(unittest.TestCase):
    def test_fills_higher_priority_completely_first(self):
        state = CityState.initial(two_district_city())
        POLICIES['greedy'](state)
        self.assertEqual(state.received, {'A': 30, 'B': 10})

    def test_moves_on_when_higher_priority_is_blocked_by_capacity(self):
        state = CityState.initial(two_district_city(a_pipe_capacity=5))
        POLICIES['greedy'](state)
        self.assertEqual(state.received, {'A': 5, 'B': 30})

    def test_coordinated_shares_where_greedy_does_not(self):
        # Defining behaviour of the fairness rung, on the same hand-checkable city.
        state = CityState.initial(two_district_city())
        POLICIES['coordinated'](state)
        self.assertEqual(state.received, {'A': 20, 'B': 20})


if __name__ == '__main__':
    unittest.main()
