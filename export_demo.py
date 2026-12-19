"""Build the self-contained offline page (AquaGrid_Demo.html) from real engine output.

Runs every scenario x policy x rationing setting for one scripted day (seed 0, no noise),
reads the experiment summary, runs the test suite, embeds the fonts, and injects it all
into demo_template.html. The page makes no network requests.

    python3 export_demo.py
"""
import base64
import io
import json
import math
import unittest
from datetime import date
from pathlib import Path

from aquagrid import SCENARIOS, run_simulation
from aquagrid.agents import MINIMUM_SHARE
from aquagrid.model import make_city
from aquagrid.experiment import MAIN_POLICIES

POLICIES = MAIN_POLICIES + ['csp', 'fixed_share']  # playback: meters exact

ROOT = Path(__file__).resolve().parent
RATIONS = [None, 12]
LOG_LINES = 8  # decision-log lines kept per hour; the page states the total
NAMES = {'static': 'Fixed shares', 'greedy': 'First come, first served',
         'coordinated': 'Central control room', 'decentralized': 'Neighbourhoods bargain',
         'lifeline': 'Everyone gets a minimum first',
         'safe_lifeline': 'Minimum first, allowing for bad meters',
         'csp': 'Puzzle solver', 'fixed_share': 'Shares by size'}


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


def listing(names: list) -> str:
    return names[0] if len(names) == 1 else ', '.join(names[:-1]) + ' and ' + names[-1]


def story(prev, cur: dict, city) -> list:
    """Plain sentences on what changed since the previous hour: at most two, the most important
    first. Hour 0 is compared with a calm city, so the tour always opens on how the day starts."""
    districts = [n for n in city.nodes.values() if n.kind == 'district']
    reservoirs = [n for n in city.nodes.values() if n.kind == 'reservoir']
    start = prev is None
    if start:
        prev = {'p': [0] * len(cur['p']), 'd': [[w, w] for _, w in cur['d']],
                'r': [[s, s, s] for s, _, _ in cur['r']]}
    label = lambda i: city.nodes[i].label
    events = [f'The {label(p.a)}–{label(p.b)} pipe breaks.'
              for p, was, now in zip(city.pipes, prev['p'], cur['p']) if was is not None and now is None]
    events += [f'The {label(p.a)}–{label(p.b)} pipe is repaired.'
               for p, was, now in zip(city.pipes, prev['p'], cur['p']) if was is None and now is not None]
    for n, (g0, w0), (got, want) in zip(districts, prev['d'], cur['d']):
        if n.critical and got < want and g0 >= w0:
            events.append(f'The hospital gets only {round(100 * got / want)}% of what it needs.')
        elif n.critical and got >= want and g0 < w0:
            events.append('The hospital is fully supplied again.')
    events += [f'{n.label} runs dry.' for n, was, now in zip(reservoirs, prev['r'], cur['r'])
               if was[2] > 0 and now[2] == 0]
    short = lambda d: [n.label for n, (got, want) in zip(districts, d)
                       if not n.critical and got < math.ceil(MINIMUM_SHARE * want)]
    before, after = short(prev['d']), short(cur['d'])
    new = [n for n in after if n not in before]
    back = [n for n in before if n not in after]
    if new:
        events.append(f'{listing(new)} {"gets" if len(new) == 1 else "get"} less than half of what '
                      f'{"it needs" if len(new) == 1 else "they need"}.')
    if back:
        events.append(f'{listing(back)} {"is" if len(back) == 1 else "are"} back above half.')
    for n, was, now in zip(reservoirs, prev['r'], cur['r']):
        if now[1] < now[0] and was[1] >= was[0]:
            events.append(f'{n.label} starts holding water back for later hours.')
    if start:
        return ['The day begins.', events[0] if events else
                f'The city gets {cur["m"][2]:.0f}% of the water it needs.']
    if not events:
        return [f'A quiet hour: the city gets {cur["m"][2]:.0f}% of the water it needs.']
    return events[:2]


def one(x: float) -> str:
    """One decimal, halves rounded up like the page's JavaScript toFixed (Python rounds 3.25 to 3.2)."""
    return f'{math.floor(abs(x) * 10 + 0.5) / 10:.1f}'


def headlines(evidence: dict, sensor: dict, margin: dict, misrated: dict, sweep: dict) -> list:
    """The three findings a non-specialist should leave with, in plain words, from the results."""
    hyp = {h['id']: h for d in (evidence, sensor, margin, misrated, sweep) for h in d['hypotheses']}
    # The wording below states these verdicts: refuse to export rather than mislabel the page.
    if not (all(hyp[i]['supported'] for i in ('H1', 'H2', 'M1', 'M2', 'M3', 'R1', 'R3'))
            and not hyp['S3']['supported'] and not hyp['R2']['supported']
            and not hyp['W1']['supported'] and not hyp['W3']['supported']
            and sweep['break_even'] == sensor['sensor_error']):
        raise ValueError('results changed: rewrite the headline cards before exporting')
    mean = lambda i, s: next(c['mean'] for c in hyp[i]['checks'] if c['scenario'] == s)
    gap = max(abs(c['mean']) for c in hyp['H1']['checks'])
    first, safe = f'“{NAMES["lifeline"]}”', round(100 * sensor['sensor_error'])
    return [
        {'ids': ['H1'], 'title': 'Bargaining works as well as a control room',
         'text': f'Neighbourhoods bargaining with the reservoirs among themselves got as much water '
                 f'to people as one central control room that sees the whole city: on every measure, '
                 f'at most {one(gap)} percentage points apart on average.'},
        {'ids': ['H2'], 'title': 'In a crisis, a minimum for everyone comes first',
         'text': f'Giving every neighbourhood half of what it needs before anyone gets more ({first}) '
                 f'cut the hours of shortage by about {one(mean("H2", "drought"))} a day in a drought '
                 f'and {one(mean("H2", "combined"))} a day in the combined crisis, compared with '
                 f'the control room.'},
        {'ids': ['S3', 'M1', 'M2', 'M3', 'R2', 'W1', 'W3'], 'title': 'Faulty meters broke it; a safety margin fixed it, if the meters are as good as claimed',
         'text': f'When water meters read up to {safe}% wrong, {first} did worse than the control room: '
                 f'{one(mean("S3", "combined"))} more hours of shortage a day in the combined crisis. '
                 f'Aiming each minimum a little higher to allow for the error fixed it: '
                 f'{one(mean("M1", "combined"))} fewer hours than the control room, while serving '
                 f'the same total water (within {one(max(abs(c["mean"]) for c in hyp["M3"]["checks"]))} points). '
                 f'But only if the agents know how wrong the meters are. Told {round(100 * misrated["rated_error"])}% '
                 f'instead of {safe}%, it lost to the control room by {one(mean("R2", "combined"))} hours a day in '
                 f'the combined crisis. Across every belief from 0% to 30%, only the true '
                 f'{round(100 * sweep["break_even"])}% and above won, and the true figure won by most.'},
    ]


def build_data() -> dict:
    city = make_city()
    runs = {}
    for key in SCENARIOS:
        for policy in POLICIES:
            for ration in RATIONS:
                history = run_simulation(key, 24, policy=policy, ration_horizon=ration)['history']
                hours = [compact_hour(h) for h in history]
                for i, hour in enumerate(hours):
                    hour['s'] = story(hours[i - 1] if i else None, hour, city)
                    hour['k'] = not hour['s'][0].startswith('A quiet hour')
                runs[f'{key}|{policy}|{ration or 0}'] = hours
    evidence, sensor, margin, misrated, sweep = (
        json.loads((ROOT / 'results' / f'{name}_experiment.json').read_text())
        for name in ('main', 'sensor', 'margin', 'misrated', 'sweep'))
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
        'main_policies': len(MAIN_POLICIES),  # the pre-registered experiment's arms
        'names': NAMES,
        'runs': runs,
        'evidence': evidence, 'sensor': sensor, 'margin': margin, 'misrated': misrated, 'sweep': sweep,
        'headlines': headlines(evidence, sensor, margin, misrated, sweep),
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
