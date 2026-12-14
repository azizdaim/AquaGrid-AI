"""Scenario definitions are artificial teaching inputs."""

# Hourly demand multipliers for non-critical districts (index = hour of day).
# Synthetic shape: low overnight, morning peak, evening peak. Averages exactly 1.0,
# so Node.demand keeps meaning "average hourly demand".
DEMAND_PATTERN = [
    0.6, 0.6, 0.6, 0.6, 0.7, 0.9, 1.2, 1.4, 1.4, 1.2, 1.1, 1.1,   # 00:00-11:00
    1.1, 1.0, 1.0, 1.0, 1.1, 1.2, 1.3, 1.3, 1.1, 0.9, 0.8, 0.8,   # 12:00-23:00
]

# failures: (pipe end a, pipe end b, fails at hour, repaired at hour or None = never).
# The single-step snapshot (run_scenario) treats every listed failure as broken.
SCENARIOS = {
    'normal': {
        'label': 'Normal Operations',
        'description': 'All pipes operational; reservoirs have normal supply.',
        'failures': [], 'supply_multiplier': 1, 'demand_multiplier': 1,
    },
    'pipe_failure': {
        'label': 'Hospital Main Pipe Failure',
        'description': 'The main hospital pipe is disabled. Agents seek an alternative route.',
        'failures': [('J_C', 'D_H', 6, 14)],
        'supply_multiplier': 1, 'demand_multiplier': 1,
    },
    'drought': {
        'label': 'Severe Water Shortage',
        'description': 'Reservoir supply falls to 65%; coordinator prioritizes the hospital.',
        'failures': [], 'supply_multiplier': .65, 'demand_multiplier': 1,
    },
    'demand_spike': {
        'label': 'Citywide Demand Surge',
        'description': 'Demand increases 40% across districts.',
        'failures': [], 'supply_multiplier': 1, 'demand_multiplier': 1.4,
    },
    'combined': {
        'label': 'Combined Crisis',
        'description': 'Supply shortage, rising demand, and a hospital pipeline failure.',
        'failures': [('J_C', 'D_H', 6, None)],
        'supply_multiplier': .65, 'demand_multiplier': 1.4,
    },
}
