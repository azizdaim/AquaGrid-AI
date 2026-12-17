"""Build the self-contained offline page (AquaGrid_Demo.html) from real engine output.

Runs every scenario x policy x rationing setting for one scripted day (seed 0, no noise),
reads the experiment summary, runs the test suite, embeds the fonts, and injects it all
into demo_template.html. The page makes no network requests.

    python3 export_demo.py
"""
import base64
import io
import json
import unittest
from datetime import date
from pathlib import Path

from aquagrid import SCENARIOS, run_simulation
from aquagrid.model import make_city
from aquagrid.experiment import MAIN_POLICIES as POLICIES  # playback: meters exact

ROOT = Path(__file__).resolve().parent
RATIONS = [None, 12]
LOG_LINES = 8  # decision-log lines kept per hour; the page states the total


def run_tests() -> dict:
    suite = unittest.defaultTestLoader.discover(str(ROOT / 'tests'))
    result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
    failed = len(result.failures) + len(result.errors)
    # Expected failures document known limitations; they are neither passes nor failures.
    run = result.testsRun - len(result.expectedFailures)
    return {'run': run, 'failed': failed, 'passed': run - failed}


def compact_hour(h: dict) -> dict:
    """One hour, as the page needs it. Pipe flow is signed: + means a->b, - means b->a."""
    direction = {}
    for t in h['transfers']:
        for a, b in zip(t['path'], t['path'][1:]):
            direction[(a, b)] = direction.get((a, b), 0) + t['units']
    pipes = []
    for p in h['pipes']:
        if not p['active']:
            pipes.append(None)
        else:
            forward = direction.get((p['a'], p['b']), 0) >= direction.get((p['b'], p['a']), 0)
            pipes.append(p['used'] if forward else -p['used'])
    m = h['metrics']
    return {
        'm': [m['delivered'], m['total_demand'], m['satisfaction_pct'],
              m['hospital_satisfaction_pct'], m['districts_below_minimum'],
              m['rationed_reservoirs'], h['spilled']],
        'd': [[d['delivered'], d['demand']] for d in h['districts']],
        'r': [[r['initial'], r['allowance'], r['remaining']] for r in h['reservoirs']],
        'p': pipes,
        'log': h['decision_log'][:LOG_LINES],
        'n': len(h['decision_log']),
    }


def build_data() -> dict:
    city = make_city()
    runs = {}
    for key in SCENARIOS:
        for policy in POLICIES:
            for ration in RATIONS:
                history = run_simulation(key, 24, policy=policy, ration_horizon=ration)['history']
                runs[f'{key}|{policy}|{ration or 0}'] = [compact_hour(h) for h in history]
    return {
        'nodes': [{'id': n.id, 'label': n.label, 'kind': n.kind, 'x': n.x, 'y': n.y,
                   'critical': n.critical} for n in city.nodes.values()],
        'pipes': [[p.a, p.b, p.capacity] for p in city.pipes],
        'scenarios': {k: {'label': v['label'], 'description': v['description'],
                          'failures': [list(f) for f in v['failures']],
                          'storage': {n.id: round(n.storage * v['supply_multiplier'])
                                      for n in city.nodes.values() if n.kind == 'reservoir'}}
                      for k, v in SCENARIOS.items()},
        'policies': list(POLICIES),
        'runs': runs,
        'evidence': json.loads((ROOT / 'results' / 'main_experiment.json').read_text()),
        'sensor': json.loads((ROOT / 'results' / 'sensor_experiment.json').read_text()),
        'margin': json.loads((ROOT / 'results' / 'margin_experiment.json').read_text()),
    }


def font_faces() -> str:
    faces = [('Archivo Narrow', 'ArchivoNarrow-Variable.woff2', 'normal', '400 700'),
             ('Source Serif 4', 'SourceSerif4-Variable.woff2', 'normal', '200 900'),
             ('Source Serif 4', 'SourceSerif4-Italic-Variable.woff2', 'italic', '200 900')]
    css = []
    for family, file, style, weight in faces:
        data = base64.b64encode((ROOT / 'assets' / 'fonts' / file).read_bytes()).decode()
        css.append(f"@font-face{{font-family:'{family}';font-style:{style};font-weight:{weight};"
                   f"font-display:swap;src:url(data:font/woff2;base64,{data}) format('woff2')}}")
    return '\n'.join(css)


def render(data: dict) -> str:
    payload = json.dumps(data, separators=(',', ':')).replace('</', '<\\/')  # never close <script>
    template = (ROOT / 'demo_template.html').read_text(encoding='utf-8')
    return template.replace('/*__FONTS__*/', font_faces()).replace('__DATA__', payload)


def main() -> None:
    data = build_data()
    data['meta'] = {'tests': run_tests(), 'generated': date.today().isoformat()}
    html = render(data)
    (ROOT / 'AquaGrid_Demo.html').write_text(html, encoding='utf-8')
    tests = data['meta']['tests']
    print(f"Exported AquaGrid_Demo.html ({len(html) // 1024} KB, {len(data['runs'])} runs; "
          f"tests: {tests['passed']}/{tests['run']} passing)")


if __name__ == '__main__':
    main()
