"""Evaluation metrics computed from simulation outputs.

Every function here is pure: it takes plain values in and returns a number,
so the same metric can score any allocation policy we add later.
"""
from typing import Dict, List, Optional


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
