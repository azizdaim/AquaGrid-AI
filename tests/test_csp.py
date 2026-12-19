"""The CSP allocator, its fixed-share baseline, and the search and constraint metrics."""
import math
import unittest

from aquagrid import SCENARIOS, run_simulation
from aquagrid.agents import NetworkAgent
from aquagrid.experiment import astar_vs_dijkstra, hour_state, run_one
from aquagrid.metrics import constraint_violations
from aquagrid.model import make_city
from aquagrid.policies import POLICIES
from aquagrid.state import CityState

NOISY = dict(hours=24, demand_noise=0.1, failure_rate=0.02)


class ConstraintTests(unittest.TestCase):
    def test_no_violations_for_csp_or_fixed_share_anywhere(self):
        for policy in ('csp', 'fixed_share'):
            for key in SCENARIOS:
                for seed in (0, 1, 2):
                    for sensor in (0.0, 0.2):
                        with self.subTest(policy=policy, key=key, seed=seed, sensor=sensor):
                            history = run_simulation(key, seed=seed, policy=policy,
                                                     sensor_error=sensor, **NOISY)['history']
                            self.assertEqual(sum(h['metrics']['constraint_violations'] for h in history), 0)

    def test_the_checker_counts_each_kind_of_violation(self):
        record = {'pipes': [{'used': 300, 'capacity': 240, 'active': True},   # over capacity
                            {'used': 10, 'capacity': 110, 'active': False},   # flow in a failed pipe
                            {'used': 50, 'capacity': 110, 'active': True}],
                  'reservoirs': [{'remaining': -5}, {'remaining': 40}],        # below zero
                  'districts': [{'delivered': 100, 'oversupplied': 5, 'observed': 100},  # sent too much
                                {'delivered': 80, 'oversupplied': 0, 'observed': 90}]}
        self.assertEqual(constraint_violations(record), 4)


class CspTests(unittest.TestCase):
    def test_hospital_fully_served_whenever_the_coordinator_can(self):
        # The coordinator serves critical districts first over any route; if it can fill the
        # hospital in a given hour, that hour is feasible, and the CSP must fill it too.
        checked = 0
        for key in SCENARIOS:
            for seed in (0, 1):
                for record in run_simulation(key, seed=seed, policy='static', **NOISY)['history']:
                    a, b = hour_state(record), hour_state(record)
                    POLICIES['coordinated'](a)
                    POLICIES['csp'](b)
                    if a.received['D_H'] >= a.observed['D_H']:
                        checked += 1
                        self.assertEqual(b.received['D_H'], b.observed['D_H'], (key, seed, record['hour']))
        self.assertGreater(checked, 100)

    def test_highest_feasible_level_with_scarce_water(self):
        # 660 units for 1,100 of demand: the hospital's 180 first, then the highest L with
        # sum(ceil(L x demand)) <= 480 for the other 920, which is L = 0.5.
        state = CityState.initial(make_city(), supply_multiplier=0.05)
        _, log = POLICIES['csp'](state)
        self.assertTrue(any(line.startswith('CSP: level 0.5,') for line in log), log[:3])
        self.assertEqual(state.received['D_H'], 180)
        for d, demand in state.demand.items():
            self.assertGreaterEqual(state.received[d], math.ceil(0.5 * demand), d)

    def test_same_seed_same_result(self):
        run = lambda: run_simulation('combined', seed=4, policy='csp', sensor_error=0.2, **NOISY)
        self.assertEqual(run(), run())

    def test_logs_its_search(self):
        log = run_simulation('combined', 24, policy='csp')['history'][10]['decision_log']
        self.assertTrue(any(line.startswith('CSP: level') and 'nodes' in line and 'backtracks' in line
                            for line in log))
        self.assertTrue(any('relaxed' in line for line in log))  # main pipe broken: the hospital rule

    def test_csp_serves_the_hospital_at_least_as_well_as_fixed_share_in_pipe_failure(self):
        for seed in range(10):
            with self.subTest(seed=seed):
                self.assertGreaterEqual(run_one('pipe_failure', 'csp', seed, None)['hospital_pct'],
                                        run_one('pipe_failure', 'fixed_share', seed, None)['hospital_pct'])


class FixedShareTests(unittest.TestCase):
    def test_shares_are_fixed_by_base_demand(self):
        state = CityState.initial(make_city(), supply_multiplier=0.05)
        supply = sum(state.reservoir_level.values())
        base = {n.id: n.demand for n in state.network.nodes.values() if n.kind == 'district'}
        share = {d: min(state.observed[d], supply * b // sum(base.values())) for d, b in base.items()}
        POLICIES['fixed_share'](state)
        first = next(iter(base))  # served first, before any reservoir has been drawn down
        self.assertEqual(state.received[first], share[first])
        for d in base:  # never more than the share; less only when its reservoir has run short
            self.assertLessEqual(state.received[d], share[d], d)


class SearchMetricTests(unittest.TestCase):
    def test_counts_are_recorded_per_hour(self):
        m = run_simulation('normal', 2, policy='csp')['history'][0]['metrics']
        self.assertGreater(m['astar_nodes'], 0)
        self.assertGreater(m['csp_nodes'], 0)
        self.assertEqual(run_simulation('normal', 2, policy='coordinated')['history'][0]['metrics']['csp_nodes'], 0)

    def test_runtime_only_when_asked(self):
        self.assertNotIn('runtime_ms', run_simulation('normal', 2))
        self.assertEqual(len(run_simulation('normal', 2, timed=True)['runtime_ms']), 2)

    def test_dijkstra_finds_the_same_costs_and_a_star_expands_fewer_nodes(self):
        result = astar_vs_dijkstra([0, 1], ['pipe_failure', 'combined'])
        for key, r in result.items():
            self.assertEqual(r['cost_mismatches'], 0, key)
            self.assertLess(r['astar_nodes'], r['dijkstra_nodes'], key)

    def test_dijkstra_mode_ignores_the_heuristic(self):
        state = CityState.initial(make_city())
        self.assertEqual(NetworkAgent(state, use_heuristic=False).h('R_N', 'D_I'), 0.0)
        self.assertGreater(NetworkAgent(state).h('R_N', 'D_I'), 0.0)


if __name__ == '__main__':
    unittest.main()
