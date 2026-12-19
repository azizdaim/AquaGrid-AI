"""Allocation engine: the hour-by-hour simulation, the one way to run the city."""
import math
import random
import time
from typing import Dict, List, Optional

from .agents import MINIMUM_SHARE, ReservoirAgent
from .metrics import (constraint_violations, critical_satisfaction_pct, jain_index,
                      unmet_critical_units)
from .model import Pipe, WaterNetwork, make_city
from .policies import Allocation, get_policy
from .scenarios import DEMAND_PATTERN, SCENARIOS
from .state import CityState


def get_spec(key: str) -> dict:
    if key not in SCENARIOS:
        raise ValueError(f'Unknown scenario {key}; choose from {list(SCENARIOS)}')
    return SCENARIOS[key]


def scenario_pipe(network: WaterNetwork, key: str, a: str, b: str) -> Pipe:
    try:
        return network.get_pipe(a, b)
    except KeyError:
        raise ValueError(f'Scenario {key}: failed pipe {a}-{b} does not exist') from None


def allocate_hour(state: CityState, policy: str) -> Allocation:
    """Run one allocation policy on `state` (changing it)."""
    return get_policy(policy)(state)


def expected_demand(node, hour: int, demand_multiplier: float) -> float:
    """A district's demand this hour before noise (critical districts run flat)."""
    shape = 1.0 if node.critical else DEMAND_PATTERN[hour % 24]
    return node.demand * shape * demand_multiplier


def summarize(key: str, state: CityState, initial_level: Dict[str, int],
              transfers: List[dict], decision_log: List[str]) -> dict:
    """Output for one allocation step. `initial_level` = reservoir levels before it."""
    spec, network = SCENARIOS[key], state.network
    total_demand = sum(state.demand.values())
    released = sum(state.received.values())
    available = sum(initial_level.values())
    # Internal invariants: if one fails, the engine has a bug (not bad input).
    assert available - sum(state.reservoir_level.values()) == released
    assert all(state.flow.get(p, 0) <= p.capacity for p in network.pipes)
    assert all(state.flow.get(p, 0) == 0 for p in state.failed)
    assert all(state.received[d] <= state.observed[d] for d in state.demand)

    district_data = []
    for name in state.demand:
        node = network.nodes[name]
        demand = state.demand[name]
        got = min(state.received[name], demand)  # served: water beyond true demand is wasted
        district_data.append({
            'id': name, 'label': node.label,
            'demand': demand, 'observed': state.observed[name], 'delivered': got,
            'oversupplied': state.received[name] - got,
            'satisfaction_pct': round(100 * got / demand, 1),
            'unmet': demand - got,
            'critical': node.critical,
            'priority': node.priority,
        })
    all_ratios = [d['delivered'] / d['demand'] for d in district_data]
    delivered = sum(d['delivered'] for d in district_data)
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
            # Water left in storage, not waste; hourly waste is reported as 'spilled'.
            'unused_supply': available - released,
            'oversupplied': released - delivered,  # sent on over-reading meters, wasted
            'transfers': len(transfers),
            'failed_pipes': len(state.failed),
        },
        'districts': district_data,
        'reservoirs': [
            {'id': r, 'label': network.nodes[r].label,
             'initial': initial_level[r], 'remaining': state.reservoir_level[r],
             'released': initial_level[r] - state.reservoir_level[r]}
            for r in initial_level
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
        'transfers': transfers,
        'decision_log': decision_log,
        'limitations': [
            'Hourly steps; no pressure, time-delay or fluid dynamics.',
            'Synthetic graph and water units, not real city infrastructure data.',
            'Priority-first round-robin is a heuristic, not an optimal policy.',
            'Meter error is unbiased noise only; no meter bias, drift or dropouts.',
        ],
    }


def run_simulation(key: str = 'normal', hours: int = 24, seed: int = 0,
                   demand_noise: float = 0.0, failure_rate: float = 0.0,
                   repair_hours: int = 8, policy: str = 'coordinated',
                   ration_horizon: Optional[int] = None, sensor_error: float = 0.0,
                   rated_error: Optional[float] = None, timed: bool = False) -> dict:
    """Hour-by-hour simulation. Same arguments always give the same result.

    demand_noise: each district's hourly demand varies by up to +/- this fraction.
    failure_rate: chance per working pipe per hour of a random failure, which
    lasts `repair_hours`. Both default to 0, so scenarios are fully scripted.
    ration_horizon: if set, each reservoir caps its hourly release so that its
    supply lasts this many hours of forecast demand. None (default) = no rationing.
    sensor_error: each district's meter reads its true demand off by up to +/- this
    fraction; agents act on the reading, metrics use the truth. 0 (default) = exact.
    rated_error: the meter error the agents believe; None (default) = the true sensor_error.
    timed: also return 'runtime_ms', each hour's allocation time. Off by default, because
    timings differ run to run and every other output is identical for the same seed.
    """
    spec = get_spec(key)
    get_policy(policy)  # fail fast on an unknown name
    if not 1 <= hours <= 72:
        raise ValueError('hours must be between 1 and 72')
    if not 0 <= demand_noise <= 0.5 or not 0 <= failure_rate <= 1 or repair_hours < 1:
        raise ValueError('need 0 <= demand_noise <= 0.5, 0 <= failure_rate <= 1, repair_hours >= 1')
    if ration_horizon is not None and (type(ration_horizon) is not int
                                       or not 1 <= ration_horizon <= 72):
        raise ValueError('ration_horizon must be None or a whole number from 1 to 72')
    if not 0 <= sensor_error <= 0.5:
        raise ValueError('sensor_error must be between 0 and 0.5')
    if rated_error is None:
        rated_error = sensor_error
    elif not 0 <= rated_error <= 0.5:
        raise ValueError('rated_error must be between 0 and 0.5')

    rng = random.Random(seed)  # one generator per run, never the global `random`
    meters = random.Random(f'sensor:{seed}')  # own stream: meters never shift demand or failures
    network = make_city()
    m = spec['supply_multiplier']
    reservoirs = [n for n in network.nodes.values() if n.kind == 'reservoir']
    storage = {n.id: round(n.storage * m) for n in reservoirs}
    inflow = {n.id: round(n.inflow * m) for n in reservoirs}
    state = CityState.initial(network, m, spec['demand_multiplier'])  # reservoirs start full
    state.meter_error = rated_error  # what the agents believe their meters' accuracy is
    scripted = [(scenario_pipe(network, key, a, b), start, end)
                for a, b, start, end in spec['failures']]
    repair_at = {}  # pipe -> hour it is repaired (None = never)
    history = []
    runtime_ms = []

    for hour in range(hours):
        # 1. Events: repairs that are due, scripted failures, then random failures.
        for pipe, due in list(repair_at.items()):
            if due is not None and hour >= due:
                state.failed.discard(pipe)
                del repair_at[pipe]
        for pipe, start, end in scripted:
            if hour == start:
                state.failed.add(pipe)
                repair_at[pipe] = end
        if failure_rate:
            for pipe in network.pipes:  # list order: a set's order changes per process
                if pipe not in state.failed and rng.random() < failure_rate:
                    state.failed.add(pipe)
                    repair_at[pipe] = hour + repair_hours
        # 2. Demand for this hour (critical districts run around the clock).
        districts = [n for n in network.nodes.values() if n.kind == 'district']
        for n in districts:
            noise = rng.uniform(-demand_noise, demand_noise) if demand_noise else 0.0
            state.demand[n.id] = round(expected_demand(n, hour, spec['demand_multiplier'])
                                       * (1 + noise))
        state.observed = {d: round(v * (1 + meters.uniform(-sensor_error, sensor_error)))
                          if sensor_error else v for d, v in state.demand.items()}
        # 3. Reset this hour's flows; stocks (levels, failures) carry over.
        state.flow = {}
        state.received = {d: 0 for d in state.demand}
        initial_level = dict(state.reservoir_level)
        # 4. Rationing: each reservoir sets its allowance from the forecast (no noise).
        state.allowance = {}
        if ration_horizon:
            forecast = [sum(expected_demand(n, t, spec['demand_multiplier']) for n in districts)
                        for t in range(hour, hour + ration_horizon)]
            state.allowance = {r.id: ReservoirAgent(r, state).ration(
                forecast, inflow[r.id], ration_horizon) for r in reservoirs}
        allowance = dict(state.allowance) or initial_level
        # 5. Allocate and record.
        state.counters = {}
        start = time.perf_counter()
        allocation = allocate_hour(state, policy)
        runtime_ms.append((time.perf_counter() - start) * 1000)
        record = summarize(key, state, initial_level, *allocation)
        record['metrics'].update({k: state.counters.get(k, 0)
                                  for k in ('astar_nodes', 'csp_nodes', 'csp_backtracks')})
        record['metrics']['constraint_violations'] = constraint_violations(record)
        record['hour'] = hour
        rationed = 0
        for r in record['reservoirs']:
            r['allowance'] = allowance[r['id']]
            rationed += r['allowance'] < r['initial'] and r['released'] == r['allowance']
        record['metrics']['rationed_reservoirs'] = rationed  # releases rationing limited
        record['metrics']['districts_below_minimum'] = sum(  # non-critical, true 50% line
            1 for d in record['districts'] if not d['critical']
            and d['delivered'] < math.ceil(MINIMUM_SHARE * d['demand']))
        # 6. Refill; water above storage spills and is wasted.
        spilled = 0
        for r in state.reservoir_level:
            filled = state.reservoir_level[r] + inflow[r]
            state.reservoir_level[r] = min(filled, storage[r])
            spilled += filled - state.reservoir_level[r]
        record['spilled'] = spilled
        history.append(record)

    return {
        'key': key, 'scenario': spec['label'], 'policy': policy, 'hours': hours, 'seed': seed,
        'settings': {'demand_noise': demand_noise, 'failure_rate': failure_rate,
                     'repair_hours': repair_hours, 'ration_horizon': ration_horizon,
                     'sensor_error': sensor_error, 'rated_error': rated_error},
        'history': history,
        **({'runtime_ms': runtime_ms} if timed else {}),
    }
