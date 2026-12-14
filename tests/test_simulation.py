"""Tests for the hour-by-hour simulation (Milestone 3)."""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from aquagrid.model import make_city
from aquagrid.scenarios import DEMAND_PATTERN, SCENARIOS
from aquagrid.simulator import run_simulation

ROOT = Path(__file__).resolve().parent.parent


def total(record, section, field):
    return sum(item[field] for item in record[section])


def hospital(record):
    return next(d for d in record['districts'] if d['critical'])


class ReproducibilityTests(unittest.TestCase):
    def test_same_seed_gives_identical_history(self):
        a = run_simulation('normal', 24, seed=3, demand_noise=0.1, failure_rate=0.05)
        b = run_simulation('normal', 24, seed=3, demand_noise=0.1, failure_rate=0.05)
        self.assertEqual(a, b)

    def test_different_seeds_differ_when_noise_is_on(self):
        a = run_simulation('normal', 24, seed=1, demand_noise=0.1)
        b = run_simulation('normal', 24, seed=2, demand_noise=0.1)
        self.assertNotEqual(a['history'], b['history'])

    def test_same_seed_matches_across_processes_with_different_hash_seeds(self):
        # Python varies str hashing per process; set iteration order must never leak into results.
        code = ("import json; from aquagrid.simulator import run_simulation; "
                "print(json.dumps(run_simulation('combined', 24, seed=7, "
                "demand_noise=0.1, failure_rate=0.05)))")
        outputs = [subprocess.run([sys.executable, '-c', code], cwd=ROOT, check=True,
                                  capture_output=True, text=True,
                                  env={**os.environ, 'PYTHONHASHSEED': hash_seed}).stdout
                   for hash_seed in ('1', '2')]
        self.assertEqual(outputs[0], outputs[1])
        self.assertTrue(json.loads(outputs[0])['history'])


class DemandTests(unittest.TestCase):
    def test_pattern_has_24_hours_and_averages_one(self):
        self.assertEqual(len(DEMAND_PATTERN), 24)
        self.assertAlmostEqual(sum(DEMAND_PATTERN) / 24, 1.0)

    def test_hospital_demand_is_constant_and_others_vary(self):
        history = run_simulation('normal', 24)['history']
        self.assertEqual({hospital(h)['demand'] for h in history}, {180})
        self.assertGreater(len({h['metrics']['total_demand'] for h in history}), 1)


class WaterConservationTests(unittest.TestCase):
    def test_reservoir_balance_holds_every_hour(self):
        for key in SCENARIOS:
            spec = SCENARIOS[key]
            reservoirs = [n for n in make_city().nodes.values() if n.kind == 'reservoir']
            inflow = sum(round(n.inflow * spec['supply_multiplier']) for n in reservoirs)
            storage = {n.id: round(n.storage * spec['supply_multiplier']) for n in reservoirs}
            history = run_simulation(key, 24, failure_rate=0.05, seed=4)['history']
            for now, nxt in zip(history, history[1:]):
                with self.subTest(scenario=key, hour=now['hour']):
                    self.assertEqual(total(now, 'reservoirs', 'remaining') + inflow
                                     - now['spilled'], total(nxt, 'reservoirs', 'initial'))
            for h in history:
                for r in h['reservoirs']:
                    self.assertTrue(0 <= r['remaining'] <= r['initial'] <= storage[r['id']])


class TimelineTests(unittest.TestCase):
    def test_scripted_failure_and_repair_restore_the_hospital(self):
        history = run_simulation('pipe_failure', 24)['history']
        broken = [h['hour'] for h in history
                  if not next(p for p in h['pipes'] if (p['a'], p['b']) == ('J_C', 'D_H'))['active']]
        self.assertEqual(broken, list(range(6, 14)))
        self.assertEqual(hospital(history[5])['satisfaction_pct'], 100.0)
        self.assertLess(hospital(history[6])['satisfaction_pct'], 100.0)
        self.assertTrue(all(hospital(h)['satisfaction_pct'] == 100.0 for h in history[14:]))

    def test_drought_depletes_reservoirs_over_the_day(self):
        history = run_simulation('drought', 24)['history']
        self.assertLess(total(history[-1], 'reservoirs', 'initial'),
                        total(history[0], 'reservoirs', 'initial'))
        self.assertLess(history[-1]['metrics']['delivered'], history[0]['metrics']['delivered'])

    def test_hours_outside_1_to_72_are_rejected(self):
        for hours in (0, 73):
            with self.assertRaises(ValueError):
                run_simulation('normal', hours)


if __name__ == '__main__':
    unittest.main()
