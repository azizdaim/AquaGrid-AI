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

`csp` solves the hour as a constraint satisfaction problem (backtracking search), and
`fixed_share` is its baseline: predetermined shares on the same supply and pipes.
"""
import math
from typing import Callable, Dict, List, Optional, Tuple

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


LEVELS = [round(1 - i / 10, 1) for i in range(11)]  # 1.0, 0.9, ..., 0.0


def csp_policy(state: CityState) -> Allocation:
    """Allocation as a CSP, solved by backtracking search; leftovers then go round-robin.

    Variables: one per district. Domain: how it is supplied (each reservoir's A* route, or an
    even split across them). Constraints: each reservoir releases at most what it has, each
    pipe (including pipes several routes share) carries at most what it has left, failed
    pipes carry nothing (A* never uses them), and no district gets more than its demand.
    Rules: IF a district is critical THEN it needs its full demand and is assigned first;
    IF that is impossible THEN it gets the most the pipes can deliver.
    Everyone else needs ceil(L x demand); the highest feasible level L wins (max-min).
    """
    districts, coordinator = _agents(state)
    network, nodes = coordinator.network_agent, state.network.nodes
    reservoirs = list(coordinator.reservoirs)
    routes = {(r, d): network.astar(r, d) for r in reservoirs for d in districts}
    pipes = {k: [state.network.get_pipe(a, b) for a, b in zip(v[0], v[0][1:])]
             for k, v in routes.items() if v}
    log = ['CSP rules: IF critical THEN full demand, assigned first; '
           'IF a pipe has failed THEN no route uses it.']

    def options(d: str) -> List[Tuple[str, ...]]:
        """Domain values, cheapest first: one reservoir's route, or a split across all of them."""
        single = sorted(((r,) for r in reservoirs if (r, d) in pipes), key=lambda v: (routes[(v[0], d)][1], v))
        return single + ([tuple(reservoirs)] if len(single) > 1 else [])

    def legs(value: Tuple[str, ...], volume: int) -> List[Tuple[str, int]]:
        k = len(value)  # an even split; the remainder goes to the first reservoirs
        return [(r, volume // k + (i < volume % k)) for i, r in enumerate(value) if volume // k + (i < volume % k)]

    def usage(d, value, volume, res_left, pipe_left) -> Optional[Tuple[Dict, Dict]]:
        """What this value would use, or None if it breaks a reservoir or pipe limit."""
        res, flow = {}, {}
        for r, units in legs(value, volume):
            res[r] = res.get(r, 0) + units
            for pipe in pipes[(r, d)]:
                flow[pipe] = flow.get(pipe, 0) + units
        if any(res_left[r] < u for r, u in res.items()) or any(pipe_left[p] < u for p, u in flow.items()):
            return None
        return res, flow

    stats = {'nodes': 0, 'backtracks': 0}

    def solve(targets: Dict[str, int]) -> Optional[Dict[str, Tuple[str, ...]]]:
        res_left = {r: state.available(r) for r in reservoirs}
        pipe_left = {p: state.remaining(p) for p in state.network.pipes}

        def domain(d):
            if targets[d] == 0:
                return [()]
            return [v for v in options(d) if usage(d, v, targets[d], res_left, pipe_left)]

        def backtrack(assigned):
            unassigned = [d for d in targets if d not in assigned]
            if not unassigned:
                return dict(assigned)
            critical = [d for d in unassigned if nodes[d].critical]
            d = critical[0] if critical else min(unassigned, key=lambda d: (len(domain(d)), d))  # MRV
            for value in domain(d):
                stats['nodes'] += 1
                res, flow = usage(d, value, targets[d], res_left, pipe_left) if value else ({}, {})
                for r, u in res.items():
                    res_left[r] -= u
                for p, u in flow.items():
                    pipe_left[p] -= u
                # forward checking: every unassigned district must keep a feasible value
                if all(domain(u) for u in unassigned if u != d):
                    found = backtrack({**assigned, d: value})
                    if found:
                        return found
                for r, u in res.items():
                    res_left[r] += u
                for p, u in flow.items():
                    pipe_left[p] += u
                stats['backtracks'] += 1
            return None
        return backtrack({})

    reachable = {d: bool(options(d)) for d in districts}  # IF no working route THEN target 0
    need = {d: state.observed[d] if reachable[d] else 0 for d in districts if nodes[d].critical}

    def best_level():
        for level in LEVELS:
            targets = {d: need[d] if d in need else
                       (math.ceil(level * state.observed[d]) if reachable[d] else 0) for d in districts}
            found = solve(targets)
            if found is not None:
                return level, targets, found
        return None

    result = best_level()
    if result is None:  # the hospital rule: relax each critical district to what can be delivered
        for d in need:
            low, high = 0, need[d]
            while low < high:  # largest volume that is still feasible with everyone else at 0
                mid = (low + high + 1) // 2
                if solve({**{x: 0 for x in districts}, **need, d: mid}) is not None:
                    low = mid
                else:
                    high = mid - 1
            log.append(f'CSP rule: {nodes[d].label} relaxed to {low} of {state.observed[d]} '
                       '(the most the pipes and reservoirs can deliver)')
            need[d] = low
        result = best_level()
    level, targets, assignment = result
    state.count('csp_nodes', stats['nodes'])
    state.count('csp_backtracks', stats['backtracks'])
    log.append(f"CSP: level {level}, {stats['nodes']} nodes, {stats['backtracks']} backtracks")

    transfers = []
    for d, value in assignment.items():  # commit: only now does `state` change
        for r, units in legs(value, targets[d]):
            path, cost = routes[(r, d)]
            state.release(r, units)
            state.move_water(path, units)
            state.received[d] += units
            transfers.append({'source': r, 'destination': d, 'units': units,
                              'path': list(path), 'path_cost': cost})
            log.append(f"CSP assigned {units} units to {d} via {r}: {' → '.join(path)}")
    coordinator.coordinate(districts)  # leftover water: the 20-unit round-robin
    return transfers + coordinator.transfers, log + coordinator.decision_log


def fixed_share_policy(state: CityState) -> Allocation:
    """Baseline: predetermined shares (base demand / total base demand) of the water available
    this hour, capped by demand, along each district's cheapest feasible A* route. One dispatch
    per district in city order; no priority, no search over allocations, no round-robin."""
    nodes = state.network.nodes.values()
    base = {n.id: n.demand for n in nodes if n.kind == 'district'}
    reservoirs = [ReservoirAgent(n, state) for n in nodes if n.kind == 'reservoir']
    supply, total = sum(r.offer().available for r in reservoirs), sum(base.values())
    network = NetworkAgent(state)
    transfers, log = [], [f'Fixed share: each district gets its share of {supply} units, capped by demand.']
    for d in base:
        target = min(state.observed[d], supply * base[d] // total)
        # feasible shortest path: the cheapest route that carries the whole share, else the one carrying most
        options = [(min(r.offer().available, state.path_capacity(found[0])), found[1], r.id, found[0])
                   for r in reservoirs if (found := network.astar(r.id, d))]
        best = min(options, key=lambda o: (o[0] < target, o[1] if o[0] >= target else -o[0], o[2]), default=None)
        units = min(target, best[0]) if best else 0
        if units <= 0:
            log.append(f'Fixed share: {d} gets 0 units (no feasible route or nothing to send)')
            continue
        _, cost, reservoir, path = best
        state.release(reservoir, units)
        state.move_water(path, units)
        state.received[d] += units
        transfers.append({'source': reservoir, 'destination': d, 'units': units,
                          'path': list(path), 'path_cost': cost})
        log.append(f"Fixed share: {units} of {target} units to {d} via {reservoir}: {' → '.join(path)}")
    return transfers, log


POLICIES: Dict[str, Callable[[CityState], Allocation]] = {
    'static': static_policy,
    'greedy': greedy_policy,
    'coordinated': coordinated_policy,
    'decentralized': decentralized_policy,
    'lifeline': lifeline_policy,
    'safe_lifeline': lambda state: lifeline_policy(state, safe=True),
    'csp': csp_policy,
    'fixed_share': fixed_share_policy,
}


def get_policy(name: str) -> Callable[[CityState], Allocation]:
    if name not in POLICIES:
        raise ValueError(f'Unknown policy {name}; choose from {list(POLICIES)}')
    return POLICIES[name]
