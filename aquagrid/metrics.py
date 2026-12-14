"""Evaluation metrics computed from simulation outputs.

Every function here is pure: it takes plain values in and returns a number,
so the same metric can score any allocation policy we add later.
"""
from typing import Dict, List, Optional, Sequence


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