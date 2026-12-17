"""Allocation policies: interchangeable ways to share water for one hour.

Each policy is a plain function `policy(state) -> (transfers, decision_log)`
that changes `state` in place. Together they form an ablation ladder, where
each rung adds exactly one capability:

    static       fixed routes, fixed order          (no intelligence)
    greedy       + A* rerouting, priority order     (fill each district fully)
    coordinated  + round-robin fairness after critical districts

`lifeline` is not a rung either: a different fairness rule beside coordinated.
Everyone's essential minimum comes before anyone's extras.

`decentralized` is not a rung: it has coordinated's capabilities, but no one
sees the whole city. Districts and reservoirs negotiate (Contract Net).
"""
from typing import Callable, Dict, List, Tuple

from .agents import CrisisCoordinatorAgent, DistrictAgent, NetworkAgent, ReservoirAgent
from .model import WaterNetwork
from .state import CityState

Allocation = Tuple[List[dict], List[str]]


def _agents(state: CityState) -> Tuple[Dict[str, DistrictAgent], CrisisCoordinatorAgent]:
    nodes = state.network.nodes.values()
    districts = {n.id: DistrictAgent(n, state) for n in nodes if n.kind == 'district'}
    reservoirs = {n.id: ReservoirAgent(n, state) for n in nodes if n.kind == 'reservoir'}
    return districts, CrisisCoordinatorAgent(state, NetworkAgent(state), reservoirs)


def coordinated_policy(state: CityState) -> Allocation:
    """Critical districts first, then 20-unit round-robin turns for everyone else."""
    districts, coordinator = _agents(state)
    coordinator.coordinate(districts)
    return coordinator.transfers, coordinator.decision_log


def greedy_policy(state: CityState) -> Allocation:
    """Fill each district completely, highest priority first, rerouting with A*."""
    districts, coordinator = _agents(state)
    coordinator.decision_log.append('Greedy: fill each district fully, highest priority first.')
    requests = sorted((d.request() for d in districts.values()),
                      key=lambda r: (-r.priority, r.district))
    for request in requests:
        while coordinator.allocate(request):  # same 20-unit dispatch as coordinated
            pass
    return coordinator.transfers, coordinator.decision_log


def lifeline_policy(state: CityState, safe: bool = False) -> Allocation:
    """Critical in full, then everyone to their minimum in turns, then extras by priority."""
    districts, coordinator = _agents(state)
    coordinator.decision_log.append(
        ('Safe lifeline' if safe else 'Lifeline') + ': critical districts in full, then every '
        f"district to its {'safe minimum (margin for meter error)' if safe else 'minimum'} "
        'in 20-unit turns, then the rest by priority.')
    requests = sorted((d.request() for d in districts.values()),
                      key=lambda r: (-r.priority, r.district))
    others = [r for r in requests if not r.critical]
    for request in (r for r in requests if r.critical):
        while coordinator.allocate(request):
            pass
    # Tier 1 in turns: if minimums cannot all be met, everyone progresses equally.
    # any([...]) builds the whole list first, so every district gets its turn each round.
    minimum = {r.district: (districts[r.district].safe_minimum() if safe
                            else districts[r.district].minimum()) for r in others}
    while any([coordinator.allocate(r, up_to=minimum[r.district]) for r in others]):
        pass
    # Tier 2: extras by priority (requests are already in priority order).
    for request in others:
        while coordinator.allocate(request):
            pass
    return coordinator.transfers, coordinator.decision_log


def fixed_routes(network: WaterNetwork) -> Dict[str, Tuple[str, List[str], float]]:
    """Each district's cheapest (reservoir, path, cost) on the intact network."""
    agent = NetworkAgent(CityState.initial(network))  # no failures, no flow
    reservoirs = [n.id for n in network.nodes.values() if n.kind == 'reservoir']
    routes = {}
    for d in (n.id for n in network.nodes.values() if n.kind == 'district'):
        options = [(found[1], r, found[0]) for r in reservoirs
                   if (found := agent.astar(r, d))]
        if options:
            cost, reservoir, path = min(options)  # ties broken by reservoir id
            routes[d] = (reservoir, path, cost)
    return routes


def static_policy(state: CityState) -> Allocation:
    """A fixed schedule: one fixed route per district, city order, no rerouting."""
    transfers: List[dict] = []
    log = ['Static: fixed routes and fixed order; no rerouting, no priority.']
    routes = fixed_routes(state.network)
    for d in state.observed:  # city order: the schedule does not know who is critical
        label = state.network.nodes[d].label
        if d not in routes:
            log.append(f'Static: {label} has no route: 0 units')
            continue
        reservoir, path, cost = routes[d]
        volume = min(state.observed[d] - state.received[d],
                     state.available(reservoir), state.path_capacity(path))
        if volume <= 0:
            pipes = [state.network.get_pipe(a, b) for a, b in zip(path, path[1:])]
            reason = 'broken' if any(p in state.failed for p in pipes) else 'out of water or capacity'
            log.append(f"Static: {label} fixed route {'→'.join(path)} {reason}: 0 units")
            continue
        state.release(reservoir, volume)
        state.move_water(path, volume)
        state.received[d] += volume
        transfers.append({'source': reservoir, 'destination': d, 'units': volume,
                          'path': list(path), 'path_cost': cost})
        log.append(f"Static: {volume} units to {d} via {reservoir}: {' → '.join(path)}")
    return transfers, log


def decentralized_policy(state: CityState) -> Allocation:
    """Contract Net rounds: districts announce, reservoirs bid, districts award.

    This function is the message bus and the physical world: it passes messages
    and executes awards in city order. Every decision is made by an agent.
    """
    nodes = state.network.nodes.values()
    districts = [DistrictAgent(n, state) for n in nodes if n.kind == 'district']
    reservoirs = [ReservoirAgent(n, state) for n in nodes if n.kind == 'reservoir']
    network = NetworkAgent(state)
    transfers: List[dict] = []
    log = ['Decentralized: districts announce, reservoirs bid, districts award (Contract Net).']
    round_no = 0
    while True:  # ends: every round that continues delivers >= 1 unit of finite demand
        round_no += 1
        announced = [(d, a) for d in districts if (a := d.announce())]
        bids = [b for r in reservoirs for b in r.bid([a for _, a in announced], network)]
        awards = [award for d, a in announced
                  for award in d.award([b for b in bids if b.district == a.district], a.amount)]
        delivered = failed = 0
        for bid, awarded in awards:  # city order, like the announcements
            units = min(awarded, state.path_capacity(list(bid.path)))
            if units < awarded:
                failed += 1
                log.append(f"CNP: {bid.reservoir}→{bid.district} contract failed: pipe full "
                           f"({units} of {awarded} units)")
            if units <= 0:
                continue
            state.release(bid.reservoir, units)
            state.move_water(list(bid.path), units)
            state.received[bid.district] += units
            delivered += units
            transfers.append({'source': bid.reservoir, 'destination': bid.district,
                              'units': units, 'path': list(bid.path), 'path_cost': bid.cost})
        log.append(f"CNP round {round_no}: {len(announced)} announcements, {len(bids)} bids, "
                   f"{len(awards)} awards, {failed} contract{'' if failed == 1 else 's'} failed, "
                   f"{delivered} units delivered")
        if delivered == 0:
            return transfers, log


POLICIES: Dict[str, Callable[[CityState], Allocation]] = {
    'static': static_policy,
    'greedy': greedy_policy,
    'coordinated': coordinated_policy,
    'decentralized': decentralized_policy,
    'lifeline': lifeline_policy,
    'safe_lifeline': lambda state: lifeline_policy(state, safe=True),
}


def get_policy(name: str) -> Callable[[CityState], Allocation]:
    if name not in POLICIES:
        raise ValueError(f'Unknown policy {name}; choose from {list(POLICIES)}')
    return POLICIES[name]
