"""Milestone 10: agents see demand only through faulty meters."""
import math
import unittest

from aquagrid import run_simulation
from aquagrid.agents import DistrictAgent, MINIMUM_SHARE
from aquagrid.model import Node
from aquagrid.policies import POLICIES
from aquagrid.state import CityState
from aquagrid.scenarios import SCENARIOS

NOISY = dict(hours=24, demand_noise=0.1, failure_rate=0.02)


def districts(run):
    return [d for h in run['history'] for d in h['districts']]


class SensorTests(unittest.TestCase):
    def test_zero_error_reads_the_truth(self):
        run = run_simulation('combined', seed=3, sensor_error=0.0, **NOISY)
        for d in districts(run):
            self.assertEqual(d['observed'], d['demand'])
            self.assertEqual(d['oversupplied'], 0)

    def test_truth_and_failures_do_not_depend_on_the_meters(self):
        for seed in range(5):
            exact = run_simulation('combined', seed=seed, sensor_error=0.0, **NOISY)['history']
            faulty = run_simulation('combined', seed=seed, sensor_error=0.2, **NOISY)['history']
            for a, b in zip(exact, faulty):
                self.assertEqual([d['demand'] for d in a['districts']],
                                 [d['demand'] for d in b['districts']])
                self.assertEqual([p['active'] for p in a['pipes']], [p['active'] for p in b['pipes']])

    def test_readings_stay_within_the_error(self):
        ds = districts(run_simulation('normal', seed=1, sensor_error=0.2, **NOISY))
        for d in ds:
            self.assertLessEqual(abs(d['observed'] - d['demand']), 0.2 * d['demand'] + 0.5)
        self.assertTrue(any(d['observed'] != d['demand'] for d in ds))

    def test_district_agent_reads_the_meter(self):
        node = Node('D', 'D', 'district', 0, 0, demand=100)
        state = CityState(None, {}, {'D': 100}, {'D': 30}, observed={'D': 60})
        agent = DistrictAgent(node, state)
        self.assertEqual(agent.request().amount, 60)
        self.assertEqual(agent.minimum(), math.ceil(MINIMUM_SHARE * 60))
        self.assertEqual(agent.announce().amount, 20)  # need 60 - 30, one chunk

    def test_every_policy_sends_at_most_the_reading_and_serves_at_most_the_truth(self):
        for policy in POLICIES:
            for d in districts(run_simulation('normal', seed=2, policy=policy,
                                              sensor_error=0.2, **NOISY)):
                self.assertLessEqual(d['delivered'] + d['oversupplied'], d['observed'], policy)
                self.assertLessEqual(d['delivered'], d['demand'], policy)
                self.assertEqual(d['oversupplied'],
                                 max(0, d['delivered'] + d['oversupplied'] - d['demand']), policy)

    def test_over_reads_waste_water(self):
        run = run_simulation('normal', seed=2, sensor_error=0.2, **NOISY)
        self.assertGreater(sum(h['metrics']['oversupplied'] for h in run['history']), 0)
        for h in run['history']:
            m = h['metrics']
            released = sum(r['released'] for r in h['reservoirs'])
            self.assertEqual(released, m['delivered'] + m['oversupplied'])

    def test_below_minimum_is_judged_against_true_demand(self):
        for key in SCENARIOS:
            for h in run_simulation(key, seed=4, policy='lifeline', sensor_error=0.2,
                                    **NOISY)['history']:
                below = sum(1 for d in h['districts'] if not d['critical']
                            and d['delivered'] < math.ceil(MINIMUM_SHARE * d['demand']))
                self.assertEqual(h['metrics']['districts_below_minimum'], below)

    def test_sensor_error_out_of_range_is_rejected(self):
        for bad in (-0.1, 0.6):
            with self.assertRaises(ValueError):
                run_simulation('normal', sensor_error=bad)


if __name__ == '__main__':
    unittest.main()
