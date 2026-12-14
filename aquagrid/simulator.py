"""One-timestep allocation engine with transparent outputs and conservation checks."""
from .agents import CrisisCoordinatorAgent, DistrictAgent, NetworkAgent, ReservoirAgent
from .metrics import critical_satisfaction_pct, jain_index, unmet_critical_units
from .model import make_city
from .scenarios import SCENARIOS
from .state import CityState


def run_scenario(key: str = 'normal') -> dict:
    if key not in SCENARIOS:
        raise ValueError(f'Unknown scenario {key}; choose from {list(SCENARIOS)}')
    spec = SCENARIOS[key]
    network = make_city()
    state = CityState.initial(network, spec['supply_multiplier'], spec['demand_multiplier'])
    for a, b in spec['broken_pipes']:
        try:
            state.failed.add(network.get_pipe(a, b))
        except KeyError:
            raise ValueError(f'Scenario {key}: failed pipe {a}-{b} does not exist') from None
    initial_level = dict(state.reservoir_level)
    nodes = network.nodes.values()
    districts = {n.id: DistrictAgent(n, state) for n in nodes if n.kind == 'district'}
    reservoirs = {n.id: ReservoirAgent(n, state) for n in nodes if n.kind == 'reservoir'}
    coordinator = CrisisCoordinatorAgent(state, NetworkAgent(state), reservoirs)
    coordinator.coordinate(districts)

    total_demand = sum(state.demand.values())
    delivered = sum(state.received.values())
    available = sum(initial_level.values())
    # Internal invariants: if one fails, the engine has a bug (not bad input).
    assert available - sum(state.reservoir_level.values()) == delivered
    assert all(state.flow.get(p, 0) <= p.capacity for p in network.pipes)
    assert all(state.flow.get(p, 0) == 0 for p in state.failed)
    assert all(state.received[d] <= state.demand[d] for d in state.demand)

    district_data = []
    for name, d in districts.items():
        demand, got = state.demand[name], state.received[name]
        district_data.append({
            'id': name, 'label': d.district.label,
            'demand': demand, 'delivered': got,
            'satisfaction_pct': round(100 * got / demand, 1),
            'unmet': demand - got,
            'critical': d.district.critical,
            'priority': d.district.priority,
        })
    all_ratios = [d['delivered'] / d['demand'] for d in district_data]
    return {
        'key': key, 'scenario': spec['label'], 'description': spec['description'],
        'metrics': {
            'total_supply': available, 'total_demand': total_demand,
            'delivered': delivered, 'unmet': total_demand - delivered,
            'satisfaction_pct': round(100 * delivered / total_demand, 1),
            'min_district_satisfaction_pct': round(100 * min(all_ratios), 1),
            'fairness_jain': round(jain_index(all_ratios), 3),
            # Key kept for app/demo/HTML compatibility; covers ALL critical districts.
            'hospital_satisfaction_pct': critical_satisfaction_pct(district_data),
            'unmet_critical_units': unmet_critical_units(district_data),
            'unused_supply': available - delivered,
            'transfers': len(coordinator.transfers),
            'failed_pipes': len(spec['broken_pipes']),
        },
        'districts': district_data,
        'reservoirs': [
            {'id': r, 'label': network.nodes[r].label,
             'initial': initial_level[r], 'remaining': state.reservoir_level[r],
             'released': initial_level[r] - state.reservoir_level[r]}
            for r in reservoirs
        ],
        'nodes': [
            {'id': n.id, 'label': n.label, 'kind': n.kind,
             'x': n.x, 'y': n.y} for n in network.nodes.values()
        ],
        'pipes': [
            {'a': p.a, 'b': p.b, 'capacity': p.capacity,
             'used': state.flow.get(p, 0), 'active': p not in state.failed, 'cost': p.cost}
            for p in network.pipes
        ],
        'transfers': coordinator.transfers,
        'decision_log': coordinator.decision_log,
        'limitations': [
            'One allocation timestep only; no pressure, time-delay or fluid dynamics.',
            'Synthetic graph and water units, not real city infrastructure data.',
            'Priority-first round-robin is a heuristic, not an optimal policy.',
            'No probabilistic sensor model or rigorous baseline comparison yet.',
        ],
    }
