"""The pre-registered experiments (see EXPERIMENT.md): runs, metrics, paired differences.

One row per run. Comparisons are paired by seed, because at a given seed every
policy faces the same demand noise and the same pipe failures.
"""
from typing import Dict, List, Optional, Sequence

from .agents import NetworkAgent
from .metrics import bootstrap_ci, longest_shortfall_hours, negotiation_stats
from .model import make_city
from .simulator import run_simulation
from .state import CityState

SETTINGS = {'hours': 24, 'demand_noise': 0.1, 'failure_rate': 0.02, 'repair_hours': 8}
METRICS = ['served_pct', 'hospital_pct', 'worst_hour_pct', 'worst_district_pct',
           'below_min_hours', 'longest_shortfall', 'mean_jain']
# (policy, ration_horizon, sensor_error[, rated_error]); no rated_error = agents believe the truth
Condition = tuple


def run_one(scenario: str, policy: str, seed: int, ration: Optional[int],
            sensor: float = 0.0, rated: Optional[float] = None) -> dict:
    result = run_simulation(scenario, seed=seed, policy=policy, ration_horizon=ration,
                            sensor_error=sensor, rated_error=rated, timed=True, **SETTINGS)
    history = result['history']
    hours = len(history)
    hourly = [h['metrics'] for h in history]
    critical = [d for h in history for d in h['districts'] if d['critical']]
    stats = [negotiation_stats(h['decision_log']) for h in history]
    negotiates = policy == 'decentralized'
    return {
        'scenario': scenario, 'policy': policy, 'ration': ration, 'sensor': sensor, 'rated': rated, 'seed': seed,
        'served_pct': 100 * sum(m['delivered'] for m in hourly) / sum(m['total_demand'] for m in hourly),
        'hospital_pct': 100 * sum(d['delivered'] for d in critical) / sum(d['demand'] for d in critical),
        'worst_hour_pct': min(m['satisfaction_pct'] for m in hourly),
        'worst_district_pct': min(m['min_district_satisfaction_pct'] for m in hourly),
        'below_min_hours': sum(m['districts_below_minimum'] for m in hourly),
        'longest_shortfall': longest_shortfall_hours([m['satisfaction_pct'] for m in hourly]),
        'mean_jain': sum(m['fairness_jain'] for m in hourly) / hours,
        'messages_per_hour': (sum(s['announcements'] + s['bids'] + s['awards'] for s in stats)
                              / hours if negotiates else None),
        'failed_per_hour': sum(s['failed'] for s in stats) / hours if negotiates else None,
        'wasted': sum(m['oversupplied'] for m in hourly),
        # search work and cost per hour; runtime varies run to run (timing, not a result)
        'runtime_ms': sum(result['runtime_ms']) / hours,
        'astar_nodes': sum(m['astar_nodes'] for m in hourly) / hours,
        'csp_nodes': sum(m['csp_nodes'] for m in hourly) / hours,
        'csp_backtracks': sum(m['csp_backtracks'] for m in hourly) / hours,
        'violations': sum(m['constraint_violations'] for m in hourly),
    }


def run_all(seeds: Sequence[int], scenarios: Sequence[str], policies: Sequence[str],
            rations: Sequence[Optional[int]], sensors: Sequence[float] = (0.0,),
            rateds: Sequence[Optional[float]] = (None,)) -> List[dict]:
    return [run_one(sc, p, seed, r, e, q) for sc in scenarios for p in policies
            for r in rations for e in sensors for q in rateds for seed in seeds]


def paired(rows: List[dict], metric: str, scenario: str, a: Condition, b: Condition) -> List[float]:
    """Per-seed differences a - b for one metric in one scenario, in seed order."""
    index: Dict[tuple, float] = {(r['scenario'], r['policy'], r['ration'], r['sensor'], r.get('rated'),
                                  r['seed']): r[metric] for r in rows}
    seeds = sorted({r['seed'] for r in rows})
    full = lambda c: (*c, None)[:4]
    return [index[(scenario, *full(a), s)] - index[(scenario, *full(b), s)] for s in seeds]


ALL = ['normal', 'pipe_failure', 'drought', 'demand_spike', 'combined']
MAIN_POLICIES = ['static', 'greedy', 'coordinated', 'decentralized', 'lifeline']  # as pre-registered
COORD, DECENT, LIFE, STATIC = [(p, None, 0.0) for p in ('coordinated', 'decentralized', 'lifeline', 'static')]
# (id, claim, [(scenario, metric, a, b, rule)]); rules exactly as in EXPERIMENT.md
HYPOTHESES = [
    ('H1', 'decentralized matches coordinated within 1 point',
     [(s, m, DECENT, COORD, 'within_1') for s in ALL
      for m in ('served_pct', 'hospital_pct', 'worst_hour_pct')]),
    ('H2', 'lifeline has fewer below-min hours than coordinated',
     [(s, 'below_min_hours', LIFE, COORD, 'below_0') for s in ('drought', 'combined')]),
    ('H3', 'rationing improves the worst hour and costs served',
     [(s, m, ('coordinated', 12, 0.0), COORD, rule) for s in ('drought', 'combined')
      for m, rule in (('worst_hour_pct', 'above_0'), ('served_pct', 'below_0'))]),
    ('H4', 'coordinated gives the hospital more than static',
     [(s, 'hospital_pct', COORD, STATIC, 'above_0') for s in ('pipe_failure', 'combined')]),
]
SENSOR = 0.2
SENSOR_POLICIES = ['static', 'coordinated', 'decentralized', 'lifeline']
C2, D2, L2, S2 = [(p, None, SENSOR) for p in ('coordinated', 'decentralized', 'lifeline', 'static')]
SENSOR_HYPOTHESES = [
    ('S1', 'faulty meters cost coordinated water served',
     [(s, 'served_pct', C2, COORD, 'below_0') for s in ALL]),
    ('S2', 'with faulty meters, decentralized still matches coordinated within 1 point',
     [(s, m, D2, C2, 'within_1') for s in ALL
      for m in ('served_pct', 'hospital_pct', 'worst_hour_pct')]),
    ('S3', 'with faulty meters, lifeline still has fewer below-min hours than coordinated',
     [(s, 'below_min_hours', L2, C2, 'below_0') for s in ('drought', 'combined')]),
    ('S4', 'with faulty meters, coordinated still gives the hospital more than static',
     [(s, 'hospital_pct', C2, S2, 'above_0') for s in ('pipe_failure', 'combined')]),
]
MARGIN_POLICIES = ['coordinated', 'lifeline', 'safe_lifeline']
SAFE2 = ('safe_lifeline', None, SENSOR)
MARGIN_HYPOTHESES = [
    ('M1', 'with faulty meters, safe_lifeline has fewer below-min hours than coordinated',
     [(s, 'below_min_hours', SAFE2, C2, 'below_0') for s in ('drought', 'combined')]),
    ('M2', 'with faulty meters, safe_lifeline has fewer below-min hours than lifeline',
     [(s, 'below_min_hours', SAFE2, L2, 'below_0') for s in ('drought', 'combined')]),
    ('M3', 'the margin is nearly free: safe_lifeline serves within 1 point of lifeline',
     [(s, 'served_pct', SAFE2, L2, 'within_1') for s in ALL]),
]
MISRATED = 0.1
MISRATED_ARMS = [('coordinated', None), ('lifeline', None), ('safe_lifeline', None),
                 ('safe_lifeline', MISRATED)]  # (policy, rated_error), all at sensor error SENSOR
MIS = ('safe_lifeline', None, SENSOR, MISRATED)
MISRATED_HYPOTHESES = [
    ('R1', 'with meters worse than rated, safe_lifeline has fewer below-min hours than lifeline',
     [(s, 'below_min_hours', MIS, L2, 'below_0') for s in ('drought', 'combined')]),
    ('R2', 'with meters worse than rated, safe_lifeline has fewer below-min hours than coordinated',
     [(s, 'below_min_hours', MIS, C2, 'below_0') for s in ('drought', 'combined')]),
    ('R3', 'a wrong rating costs: more below-min hours than correctly rated safe_lifeline',
     [(s, 'below_min_hours', MIS, SAFE2, 'above_0') for s in ('drought', 'combined')]),
]
SWEEP_RATINGS = [0.0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3]
SWEEP_ARMS = [('coordinated', None)] + [('safe_lifeline', r) for r in SWEEP_RATINGS]
believing = lambda r: ('safe_lifeline', None, SENSOR, r)
SWEEP_HYPOTHESES = [
    ('W1', 'believing 0.15, safe_lifeline still has fewer below-min hours than coordinated',
     [(s, 'below_min_hours', believing(0.15), C2, 'below_0') for s in ('drought', 'combined')]),
    ('W2', 'too big a margin is nearly free: believing 0.3 serves within 1 point of believing 0.2',
     [(s, 'served_pct', believing(0.3), believing(0.2), 'within_1') for s in ALL]),
    ('W3', 'too big a margin adds no shortage: believing 0.3 has fewer below-min hours than 0.2',
     [(s, 'below_min_hours', believing(0.3), believing(0.2), 'below_0') for s in ('drought', 'combined')]),
]


FINAL_POLICIES = ['csp', 'fixed_share', 'coordinated', 'static']  # csp vs its baseline, then context
FINAL_CASES = [(sc, 0.0) for sc in ALL] + [('combined', SENSOR)]  # + the difficult case: faulty meters
FINAL_METRICS = ['served_pct', 'hospital_pct', 'worst_hour_pct', 'mean_jain', 'runtime_ms',
                 'astar_nodes', 'csp_nodes', 'violations']


def hour_state(record: dict) -> CityState:
    """The city as one recorded hour began: its failed pipes, reservoir levels and demand."""
    state = CityState.initial(make_city())
    state.failed = {p for p in state.network.pipes
                    for q in record['pipes'] if (p.a, p.b) == (q['a'], q['b']) and not q['active']}
    state.reservoir_level = {r['id']: r['initial'] for r in record['reservoirs']}
    state.demand = {d['id']: d['demand'] for d in record['districts']}
    state.observed = {d['id']: d['observed'] for d in record['districts']}
    return state


def astar_vs_dijkstra(seeds: Sequence[int], scenarios: Sequence[str] = ALL) -> dict:
    """Route every reservoir to every district, in every hour's real pipe failures, with A*
    and with Dijkstra (heuristic 0). Returns mean nodes expanded, mean cost, and mismatches."""
    out = {}
    for sc in scenarios:
        nodes = {True: [], False: []}
        costs = {True: [], False: []}
        mismatches = 0
        for seed in seeds:
            for record in run_simulation(sc, seed=seed, policy='static', **SETTINGS)['history']:
                state = hour_state(record)
                ends = [(r, d) for r in state.reservoir_level for d in state.demand]
                for r, d in ends:
                    found = {}
                    for heuristic in (True, False):
                        state.counters = {}
                        found[heuristic] = NetworkAgent(state, use_heuristic=heuristic).astar(r, d)
                        nodes[heuristic].append(state.counters.get('astar_nodes', 0))
                        if found[heuristic]:
                            costs[heuristic].append(found[heuristic][1])
                    a, b = found[True], found[False]
                    mismatches += (a is None) != (b is None) or bool(a and b and abs(a[1] - b[1]) > 1e-9)
        mean = lambda xs: sum(xs) / len(xs)
        out[sc] = {'astar_nodes': mean(nodes[True]), 'dijkstra_nodes': mean(nodes[False]),
                   'astar_cost': mean(costs[True]), 'dijkstra_cost': mean(costs[False]),
                   'queries': len(nodes[True]), 'cost_mismatches': mismatches}
    return out


def break_even(curve: Dict[float, Dict[str, tuple]]) -> Optional[float]:
    """Smallest rating whose (mean, low, high) interval is entirely below 0 in every scenario."""
    return next((r for r in sorted(curve) if all(high < 0 for _, _, high in curve[r].values())), None)


RULES = {'within_1': lambda lo, hi: -1 <= lo and hi <= 1,
         'below_0': lambda lo, hi: hi < 0,
         'above_0': lambda lo, hi: lo > 0}


def evaluate(rows: List[dict], hypotheses=HYPOTHESES) -> List[dict]:
    """Each hypothesis with every check's mean difference, interval and pass/fail."""
    results = []
    for hid, claim, checks in hypotheses:
        out = []
        for scenario, metric, a, b, rule in checks:
            diffs = paired(rows, metric, scenario, a, b)
            low, high = bootstrap_ci(diffs)
            out.append({'scenario': scenario, 'metric': metric, 'a': a, 'b': b, 'rule': rule,
                        'mean': sum(diffs) / len(diffs), 'low': low, 'high': high,
                        'passed': RULES[rule](low, high)})
        results.append({'id': hid, 'claim': claim, 'checks': out,
                        'supported': all(c['passed'] for c in out)})
    return results


def label(condition: Condition) -> str:
    policy, ration, sensor, rated = (*condition, None)[:4]
    return (policy + (f' + rationing {ration}' if ration else '')
            + (f' at meter error {sensor}' if sensor else '')
            + (f' believing {rated}' if rated is not None else ''))


def summary(rows: List[dict], hypotheses=HYPOTHESES) -> dict:
    """The evidence the dashboard shows: verdicts, intervals and the cost of decentralization."""

    mean = lambda xs: sum(xs) / len(xs)
    hypotheses = [{**h, 'checks': [{**c, 'a': label(c['a']), 'b': label(c['b']),
                                    **{k: round(c[k], 2) for k in ('mean', 'low', 'high')}}
                                   for c in h['checks']]}
                  for h in evaluate(rows, hypotheses)]
    cost = {}
    for sc in ALL:
        sel = [r for r in rows if (r['scenario'], r['policy'], r['ration'], r['sensor'], r.get('rated'))
               == (sc, *DECENT, None)]
        if sel:  # only experiments that ran decentralized with exact meters
            cost[sc] = {'messages_per_hour': round(mean([r['messages_per_hour'] for r in sel]), 1),
                        'failed_per_hour': round(mean([r['failed_per_hour'] for r in sel]), 2)}
    return {'seeds': len({r['seed'] for r in rows}), 'settings': SETTINGS,
            'hypotheses': hypotheses, 'decentralization_cost': cost}
