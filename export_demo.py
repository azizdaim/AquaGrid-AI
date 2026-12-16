"""Build the self-contained offline viewer (AquaGrid_Demo.html) from real engine output.

Runs every scenario through the Python engine, runs the unit-test suite, and injects
both into demo_template.html. The HTML replays these precomputed results; for a live
engine use `python3 demo.py`.

    python3 export_demo.py
"""
import io
import json
import unittest
from datetime import date
from pathlib import Path

from aquagrid import SCENARIOS, run_simulation

ROOT = Path(__file__).parent


def run_tests() -> dict:
    suite = unittest.defaultTestLoader.discover(str(ROOT / 'tests'))
    result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
    failed = len(result.failures) + len(result.errors)
    # Expected failures document known limitations; they are neither passes nor failures.
    run = result.testsRun - len(result.expectedFailures)
    return {'run': run, 'failed': failed, 'passed': run - failed}


def main() -> None:
    # shortcut: the old page shows one hour (08:00, morning peak) until M9's new page replaces it.
    snapshots = {k: run_simulation(k)['history'][8] for k in SCENARIOS}

    tests = run_tests()
    meta = {
        'tests': tests,
        'generated': date.today().isoformat(),
        'specs': {k: {'broken_pipes': [(a, b) for a, b, *_ in v['failures']],
                      'supply_multiplier': v['supply_multiplier'],
                      'demand_multiplier': v['demand_multiplier']}
                  for k, v in SCENARIOS.items()},
    }
    payload = json.dumps({'snapshots': snapshots, 'meta': meta}, separators=(',', ':'))
    payload = payload.replace('</', '<\\/')  # never close the <script> tag early
    template = (ROOT / 'demo_template.html').read_text(encoding='utf-8')
    (ROOT / 'AquaGrid_Demo.html').write_text(template.replace('__DATA__', payload), encoding='utf-8')
    print(f"Exported AquaGrid_Demo.html with {len(snapshots)} scenarios "
          f"(tests: {tests['passed']}/{tests['run']} passing)")


if __name__ == '__main__':
    main()
