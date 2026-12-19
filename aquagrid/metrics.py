"""Evaluation metrics computed from simulation outputs.

Every function here is pure: it takes plain values in and returns a number,
so the same metric can score any allocation policy we add later.
"""
import random
import re
from typing import Dict, List, Optional, Sequence, Tuple


def jain_index(values: Sequence[float]) -> float:
    """Jain's fairness index: 1.0 = perfectly equal, 1/n = one gets everything.

    Pass satisfaction ratios (delivered / demand), not raw units, so large and
    small districts are compared on equal terms. Report it alongside total
    satisfaction: a city delivering nothing to anyone is "perfectly fair".
    """
    if not values:
        raise ValueError('Fairness is undefined for zero districts')
    if any(v < 0 for v in values):
        raise ValueError('Fairness values must be non-negative')
    sum_of_squares = sum(v * v for v in values)
    if sum_of_squares == 0:
        return 1.0  # nobody served: nobody favoured
    return sum(values) ** 2 / (len(values) * sum_of_squares)


def critical_satisfaction_pct(districts: List[Dict]) -> Optional[float]:
    """Share of total critical demand delivered, in percent.

    Sums before dividing, so a large hospital weighs more than a small clinic.
    Returns None when the city has no critical districts (nothing to measure).
    """
    critical = [d for d in districts if d['critical']]
    demand = sum(d['demand'] for d in critical)
    if demand == 0:
        return None
    return round(100 * sum(d['delivered'] for d in critical) / demand, 1)


def unmet_critical_units(districts: List[Dict]) -> int:
    """Total critical demand *not* delivered, in water units.

    Returns 0 when no district is critical: with no critical demand, nothing is
    unmet (unlike a percentage, which would be 0/0 and is therefore None).
    """
    return sum(max(0, d['demand'] - d['delivered']) for d in districts if d['critical'])


def longest_shortfall_hours(hourly_pct: Sequence[float], threshold: float = 95) -> int:
    """Longest run of consecutive hours with served % strictly below `threshold`."""
    best = run = 0
    for pct in hourly_pct:
        run = run + 1 if pct < threshold else 0
        best = max(best, run)
    return best


_ROUND = re.compile(r'^CNP round \d+: (\d+) announcements, (\d+) bids, (\d+) awards, '
                    r'(\d+) contracts? failed')


def negotiation_stats(decision_log: Sequence[str]) -> Dict[str, int]:
    """Contract Net totals from the round summary lines of one decision log."""
    stats = {'rounds': 0, 'announcements': 0, 'bids': 0, 'awards': 0, 'failed': 0}
    for line in decision_log:
        match = _ROUND.match(line)
        if match:
            stats['rounds'] += 1
            for key, value in zip(('announcements', 'bids', 'awards', 'failed'), match.groups()):
                stats[key] += int(value)
    return stats


def constraint_violations(record: Dict) -> int:
    """Broken hard constraints in one hourly record (target: 0).

    Counts pipes over capacity, flow in a failed pipe, a reservoir below zero, and a district
    sent more than the demand it reported (its meter reading).
    """
    pipes = record['pipes']
    return (sum(p['used'] > p['capacity'] for p in pipes)
            + sum(p['used'] > 0 and not p['active'] for p in pipes)
            + sum(r['remaining'] < 0 for r in record['reservoirs'])
            + sum(d['delivered'] + d['oversupplied'] > d['observed'] for d in record['districts']))


def bootstrap_ci(values: Sequence[float], resamples: int = 10_000, seed: int = 12345,
                 level: float = 0.95) -> Tuple[float, float]:
    """Percentile bootstrap interval for the mean: resample with replacement, keep the middle.

    Makes no bell-curve assumption, which suits skewed data (mostly zeros, a few large).
    Seeded, so the same data always gives the same interval.
    """
    if not values:
        raise ValueError('Need at least one value')
    rng, n = random.Random(seed), len(values)
    means = sorted(sum(rng.choices(values, k=n)) / n for _ in range(resamples))
    tail = int(resamples * (1 - level) / 2)
    return means[tail], means[resamples - 1 - tail]
