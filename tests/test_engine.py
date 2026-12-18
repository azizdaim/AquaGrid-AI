"""Run: python -m unittest discover -s tests -v"""
import unittest
from aquagrid.model import Node, Pipe, WaterNetwork, make_city
from aquagrid.agents import (CrisisCoordinatorAgent, DistrictAgent,
                             NetworkAgent, ReservoirAgent)
from aquagrid.metrics import critical_satisfaction_pct, unmet_critical_units
from aquagrid.simulator import run_simulation
from aquagrid.state import CityState
from aquagrid.scenarios import SCENARIOS


def run_policy(state):
    """Run the coordinator once on `state`, changing it in place."""
    nodes = state.network.nodes.values()
    districts = {n.id: DistrictAgent(n, state) for n in nodes if n.kind == 'district'}
    reservoirs = {n.id: ReservoirAgent(n, state) for n in nodes if n.kind == 'reservoir'}
    CrisisCoordinatorAgent(state, NetworkAgent(state), reservoirs).coordinate(districts)
    return state


class AquaGridEngineTests(unittest.TestCase):
    def test_astar_finds_main_hospital_path(self):
        graph = make_city()
        route, cost = NetworkAgent(CityState.initial(graph)).astar('R_N', 'D_H')
        self.assertEqual(route, ['R_N', 'J_C', 'D_H'])
        self.assertEqual(cost, 3)

    def test_astar_reroutes_after_pipe_failure(self):
        graph = make_city()
        state = CityState.initial(graph)
        state.failed.add(graph.get_pipe('J_C', 'D_H'))
        route, _ = NetworkAgent(state).astar('R_S', 'D_H')
        self.assertEqual(route, ['R_S', 'J_E', 'D_H'])

    def test_normal_demand_is_met(self):
        # Every district is fully served, except that West's single pipe (220) caps it
        # below its peak demand (238 at 07:00-08:00, 221 at 18:00-19:00).
        for h in run_simulation('normal')['history']:
            for d in h['districts']:
                cap = 220 if d['id'] == 'D_W' else d['demand']
                self.assertEqual(d['delivered'], min(d['demand'], cap), (h['hour'], d['id']))

    def test_failure_respects_backup_hospital_capacity(self):
        for h in run_simulation('pipe_failure')['history'][6:14]:  # J_C-D_H broken
            hospital = next(d for d in h['districts'] if d['critical'])
            self.assertLessEqual(hospital['delivered'], 110)
            self.assertGreater(hospital['delivered'], 0)
            self.assertTrue(any('J_E' in t['path'] and t['destination'] == 'D_H'
                                for t in h['transfers']))

    def test_drought_preserves_critical_supply(self):
        history = run_simulation('drought')['history']
        self.assertTrue(all(h['metrics']['hospital_satisfaction_pct'] == 100.0 for h in history))
        self.assertTrue(any(h['metrics']['unmet'] > 0 for h in history))

    def test_all_scenarios_conserve_water_and_capacity(self):
        for name in SCENARIOS:
            for s in run_simulation(name)['history']:
                with self.subTest(scenario=name, hour=s['hour']):
                    m = s['metrics']
                    self.assertEqual(m['delivered'] + m['unmet'], m['total_demand'])
                    self.assertEqual(m['delivered'], sum(x['released'] for x in s['reservoirs']))
                    self.assertTrue(all(p['used'] <= p['capacity'] for p in s['pipes']))
                    self.assertTrue(all(d['delivered'] <= d['demand'] for d in s['districts']))
                    self.assertTrue(all(p['used'] == 0 for p in s['pipes'] if not p['active']))

    def test_deterministic_results(self):
        self.assertEqual(run_simulation('combined'), run_simulation('combined'))


class StateSeparationTests(unittest.TestCase):
    def test_two_runs_on_one_network_are_independent(self):
        # Before M2, run 2 inherited run 1's pipe flow and delivered only 650.
        network = make_city()
        first = run_policy(CityState.initial(network))
        second = run_policy(CityState.initial(network))
        self.assertEqual(sum(first.received.values()), 1100)
        self.assertEqual(sum(second.received.values()), 1100)

    def test_copy_does_not_share_state(self):
        original = CityState.initial(make_city())
        clone = original.copy()
        run_policy(clone)
        self.assertEqual(sum(original.received.values()), 0)
        self.assertEqual(original.flow, {})

    def test_duplicate_pipe_is_rejected(self):
        nodes = [Node('R', 'R', 'reservoir', 0, 0), Node('J', 'J', 'junction', 1, 0)]
        with self.assertRaises(ValueError):
            WaterNetwork(nodes, [Pipe('R', 'J', 10, 1), Pipe('J', 'R', 20, 2)])

    def test_pipe_to_unknown_node_is_rejected(self):
        with self.assertRaises(ValueError):
            WaterNetwork([Node('R', 'R', 'reservoir', 0, 0)], [Pipe('R', 'X', 10, 1)])


def district(id, demand, critical=False):
    return {'id': id, 'demand': demand, 'critical': critical, 'delivered': 0}


class RoutingRegressionTests(unittest.TestCase):
    def test_water_never_flows_through_a_district(self):
        # R -- A(district) -- B(district): there is no junction, so no route to B.
        net = WaterNetwork(
            [Node('R', 'R', 'reservoir', 0, 0, storage=50),
             Node('A', 'A', 'district', 50, 0, demand=5),
             Node('B', 'B', 'district', 100, 0, demand=5)],
            [Pipe('R', 'A', 50, 1), Pipe('A', 'B', 50, 1)])
        agent = NetworkAgent(CityState.initial(net))
        self.assertIsNone(agent.astar('R', 'B'))
        self.assertEqual(agent.astar('R', 'A'), (['R', 'A'], 1))

    def test_no_route_found_in_any_scenario_passes_through_endpoints(self):
        for name in SCENARIOS:
            for h in run_simulation(name)['history']:
                for t in h['transfers']:
                    self.assertTrue(all(n.startswith('J_') for n in t['path'][1:-1]), t['path'])

    @unittest.expectedFailure  # Known limit: no policy here is an optimal (max-flow / LP) allocator.
    def test_greedy_can_miss_the_optimal_allocation(self):
        # The hospital's cheap route uses the only pipe District B can reach.
        nodes = [Node('R', 'R', 'reservoir', 0, 50, storage=100),
                 Node('J1', 'J1', 'junction', 50, 50), Node('J2', 'J2', 'junction', 50, 0),
                 Node('H', 'H', 'district', 100, 50, demand=10, priority=10, critical=True),
                 Node('B', 'B', 'district', 100, 100, demand=10, priority=1)]
        net = WaterNetwork(nodes, [Pipe('R', 'J1', 10, 1), Pipe('J1', 'H', 10, 1),
                                   Pipe('J1', 'B', 10, 1), Pipe('R', 'J2', 10, 5),
                                   Pipe('J2', 'H', 10, 5)])
        state = run_policy(CityState.initial(net))
        self.assertEqual(state.received, {'H': 10, 'B': 10})


class CriticalMetricTests(unittest.TestCase):
    def test_counts_every_critical_district_weighted_by_demand(self):
        hospital, clinic = district('H', 300, True), district('C', 100, True)
        hospital['delivered'], clinic['delivered'] = 300, 0
        self.assertEqual(critical_satisfaction_pct([hospital, clinic, district('X', 50)]), 75.0)

    def test_unmet_critical_units_ignores_non_critical_districts(self):
        hospital, clinic, other = district('H', 300, True), district('C', 100, True), district('X', 50)
        hospital['delivered'], clinic['delivered'] = 200, 100
        self.assertEqual(unmet_critical_units([hospital, clinic, other]), 100)
        self.assertEqual(unmet_critical_units([other]), 0)

    def test_no_critical_districts_returns_none(self):
        self.assertIsNone(critical_satisfaction_pct([district('X', 50)]))


if __name__ == '__main__':
    unittest.main()
