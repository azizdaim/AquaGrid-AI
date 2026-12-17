"""Tests for the offline page (Milestone 9): its data comes from the engine, it makes no
network requests, its evidence is the experiment's, and its colours meet WCAG AA."""
import json
import re
import unittest
from pathlib import Path

import export_demo
from aquagrid import run_simulation

ROOT = Path(__file__).resolve().parent.parent


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = export_demo.build_data()
        cls.html = export_demo.render(cls.data)

    def test_has_every_scenario_policy_and_rationing_run(self):
        self.assertEqual(len(self.data['runs']), 5 * 5 * 2)
        self.assertTrue(all(len(hours) == 24 for hours in self.data['runs'].values()))

    def test_embedded_runs_equal_fresh_engine_output(self):
        for key, policy, ration in [('pipe_failure', 'static', None),
                                    ('combined', 'decentralized', 12), ('drought', 'lifeline', None)]:
            fresh = run_simulation(key, 24, policy=policy, ration_horizon=ration)['history']
            embedded = self.data['runs'][f'{key}|{policy}|{ration or 0}']
            for h, e in zip(fresh, embedded):
                self.assertEqual(e['d'], [[d['delivered'], d['demand']] for d in h['districts']])
                self.assertEqual(e['m'][:2], [h['metrics']['delivered'], h['metrics']['total_demand']])
                self.assertEqual([abs(f) if f is not None else None for f in e['p']],
                                 [p['used'] if p['active'] else None for p in h['pipes']])

    def test_page_makes_no_network_requests(self):
        external = re.findall(r'(?:src=|url\(|@import)\s*["\']?https?:|<link[^>]+href=["\']https?:',
                              self.html)
        self.assertEqual(external, [])

    def test_evidence_is_the_experiments_summary(self):
        committed = json.loads((ROOT / 'results' / 'main_experiment.json').read_text())
        self.assertEqual(self.data['evidence'], committed)
        sensor = json.loads((ROOT / 'results' / 'sensor_experiment.json').read_text())
        self.assertEqual(self.data['sensor'], sensor)
        margin = json.loads((ROOT / 'results' / 'margin_experiment.json').read_text())
        self.assertEqual(self.data['margin'], margin)

    def test_text_colours_meet_wcag_aa(self):
        css = (ROOT / 'demo_template.html').read_text()
        colour = dict(re.findall(r'--([\w-]+):\s*(#[0-9a-fA-F]{6})', css))

        def luminance(hex_colour):
            channels = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
            return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]

        def contrast(a, b):
            hi, lo = sorted((luminance(colour[a]), luminance(colour[b])), reverse=True)
            return (hi + 0.05) / (lo + 0.05)

        for text, ground in [('ink', 'paper'), ('ink-2', 'paper'), ('rust', 'paper'),
                             ('blue', 'paper'), ('on-print', 'print'), ('on-print-2', 'print'),
                             ('on-print', 'print-deep'), ('ink', 'paper-2'), ('ink-2', 'paper-2')]:
            with self.subTest(text=text, ground=ground):
                self.assertGreaterEqual(contrast(text, ground), 4.5)


if __name__ == '__main__':
    unittest.main()
