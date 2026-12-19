"""Explicit message exchange between four deliberative/reactive agent roles."""
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple
import heapq
import math
from .model import Node
from .state import CityState


MINIMUM_SHARE = 0.5  # essential share of demand every non-critical district is owed


@dataclass(frozen=True)
class WaterRequest:
    district: str
    amount: int
    priority: int
    critical: bool


@dataclass(frozen=True)
class WaterOffer:
    reservoir: str
    available: int


@dataclass(frozen=True)
class RouteProposal:
    reservoir: str
    district: str
    path: Tuple[str, ...]
    cost: float
    capacity: int


class DistrictAgent:
    """Reads its district's meter (state.observed, not the true demand) and decides what to request."""
    def __init__(self, district: Node, state: CityState):
        self.district = district
        self.state = state

    def request(self) -> WaterRequest:
        return WaterRequest(self.district.id, self.state.observed[self.district.id],
                            self.district.priority, self.district.critical)

    def minimum(self) -> int:
        """Essential water this hour: all of it if critical, else half, rounded up."""
        demand = self.state.observed[self.district.id]
        return demand if self.district.critical else math.ceil(MINIMUM_SHARE * demand)

    def safe_minimum(self) -> int:
        """Minimum with a margin for meter error: half the reading / (1 - rated error).

        A reading can be as low as (1 - error) x true demand, so this still reaches half
        the truth. It never exceeds the reading, because the rated error is at most 0.5.
        """
        reading = self.state.observed[self.district.id]
        if self.district.critical:
            return reading
        return min(reading, math.ceil(MINIMUM_SHARE * reading / (1 - self.state.meter_error)))

    def announce(self, chunk: int = 20) -> Optional[WaterRequest]:
        """Contract Net call for bids: full need if critical, else at most one chunk."""
        need = self.state.observed[self.district.id] - self.state.received[self.district.id]
        if need <= 0:
            return None
        amount = need if self.district.critical else min(chunk, need)
        return WaterRequest(self.district.id, amount, self.district.priority, self.district.critical)

    def award(self, bids: List['RouteProposal'], amount: int) -> List[Tuple['RouteProposal', int]]:
        """Accept the cheapest bids first, never more than `amount` in total."""
        awards = []
        for bid in sorted(bids, key=lambda b: (b.cost, b.reservoir)):
            if amount <= 0:
                break
            units = min(bid.capacity, amount)
            awards.append((bid, units))
            amount -= units
        return awards


class ReservoirAgent:
    """Offers its reservoir's current level; changes it only by releasing water."""
    def __init__(self, reservoir: Node, state: CityState):
        self.id = reservoir.id
        self.state = state

    def offer(self) -> WaterOffer:
        return WaterOffer(self.id, self.state.available(self.id))

    def release(self, amount: int) -> None:
        self.state.release(self.id, amount)

    def ration(self, forecast: Sequence[float], inflow: int, horizon: int) -> int:
        """This hour's allowance: my supply over the horizon x this hour's forecast share.

        forecast = expected city demand for this hour and the next horizon-1.
        Uses only my level, my inflow and the public forecast; when supply is
        ample the allowance is above what I would release anyway.
        """
        level = self.state.reservoir_level[self.id]
        total = sum(forecast)
        if total <= 0:
            return level
        supply = level + (horizon - 1) * inflow  # refill arrives at the end of each hour
        return min(level, math.ceil(supply * forecast[0] / total))

    def bid(self, announcements: List[WaterRequest],
            network_agent: 'NetworkAgent') -> List[RouteProposal]:
        """Bid on announcements, critical first; promises never exceed the level.

        Each bid sees the pipes as they are now, ignoring this reservoir's other
        bids and every other reservoir's: that is what can make contracts fail.
        """
        unpromised = self.state.available(self.id)
        bids = []
        for a in sorted(announcements, key=lambda a: (not a.critical, -a.priority, a.district)):
            if unpromised <= 0:
                break
            found = network_agent.astar(self.id, a.district)
            if not found:
                continue
            path, cost = found
            amount = min(a.amount, unpromised, self.state.path_capacity(path))
            if amount > 0:
                bids.append(RouteProposal(self.id, a.district, tuple(path), cost, amount))
                unpromised -= amount
        return bids


class NetworkAgent:
    def __init__(self, state: CityState, use_heuristic: bool = True):
        self.state = state
        self.network = state.network
        self.use_heuristic = use_heuristic  # False = Dijkstra (heuristic 0), for comparison

    def h(self, node: str, goal: str) -> float:
        return self.network.heuristic(node, goal) if self.use_heuristic else 0.0

    def astar(self, start: str, goal: str) -> Optional[Tuple[List[str], float]]:
        """A* shortest available path with an admissible geometric heuristic.

        A pipe with zero remaining capacity, or an inactive pipe, is impassable.
        Water may only pass *through* junctions; districts and reservoirs can be
        route endpoints but never intermediate stops.
        """
        queue = [(self.h(start, goal), 0.0, start)]
        best_cost = {start: 0.0}
        previous = {}
        while queue:
            _, cost, current = heapq.heappop(queue)
            if cost > best_cost[current] + 1e-9:
                continue
            self.state.count('astar_nodes')  # nodes expanded: pops that are not stale
            if current == goal:
                path = [current]
                while path[-1] != start:
                    path.append(previous[path[-1]])
                return list(reversed(path)), cost
            for neighbor, pipe in self.network.neighbors[current]:
                if self.state.remaining(pipe) <= 0:
                    continue
                if neighbor != goal and self.network.nodes[neighbor].kind != 'junction':
                    continue
                new_cost = cost + pipe.cost
                if new_cost < best_cost.get(neighbor, float('inf')) - 1e-9:
                    best_cost[neighbor] = new_cost
                    previous[neighbor] = current
                    heapq.heappush(queue, (
                        new_cost + self.h(neighbor, goal),
                        new_cost, neighbor,
                    ))
        return None

    def propose(self, district: str, offers: List[WaterOffer]) -> Optional[RouteProposal]:
        best: Optional[RouteProposal] = None
        for offer in offers:
            if offer.available <= 0:
                continue
            found = self.astar(offer.reservoir, district)
            if not found:
                continue
            path, cost = found
            cap = min(offer.available, self.state.path_capacity(path))
            if cap <= 0:
                continue
            proposed = RouteProposal(offer.reservoir, district, tuple(path), cost, cap)
            if best is None or (proposed.cost, -proposed.capacity, proposed.reservoir) < (best.cost, -best.capacity, best.reservoir):
                best = proposed
        return best

    def dispatch(self, path: Tuple[str, ...], amount: int):
        self.state.move_water(list(path), amount)


class CrisisCoordinatorAgent:
    """Critical-first, then fair-share round-robin; not globally optimal."""
    def __init__(self, state: CityState, network_agent: NetworkAgent,
                 reservoirs: Dict[str, ReservoirAgent], chunk_size: int = 20):
        self.state = state
        self.network_agent = network_agent
        self.reservoirs = reservoirs
        self.chunk_size = chunk_size
        self.transfers: List[dict] = []
        self.decision_log: List[str] = []

    def allocate(self, request: WaterRequest, up_to: Optional[int] = None) -> bool:
        """Dispatch one chunk towards the district's demand, or towards `up_to` if lower."""
        target = self.state.observed[request.district]
        if up_to is not None:
            target = min(target, up_to)
        remaining = target - self.state.received[request.district]
        if remaining <= 0:
            return False
        offers = [r.offer() for r in self.reservoirs.values()]
        proposal = self.network_agent.propose(request.district, offers)
        if not proposal:
            return False
        volume = min(self.chunk_size, remaining, proposal.capacity)
        if volume <= 0:
            return False
        self.reservoirs[proposal.reservoir].release(volume)
        self.network_agent.dispatch(proposal.path, volume)
        self.state.received[request.district] += volume
        self.transfers.append({
            'source': proposal.reservoir,
            'destination': request.district,
            'units': volume,
            'path': list(proposal.path),
            'path_cost': proposal.cost,
        })
        self.decision_log.append(
            f"Coordinator assigned {volume} units to {request.district} via "
            f"{proposal.reservoir}: {' → '.join(proposal.path)}"
        )
        return True

    def coordinate(self, districts: Dict[str, DistrictAgent]) -> None:
        requests = [d.request() for d in districts.values()]
        critical = sorted((r for r in requests if r.critical),
                          key=lambda r: (-r.priority, r.district))
        others = sorted((r for r in requests if not r.critical),
                        key=lambda r: (-r.priority, r.district))
        self.decision_log.append(
            'District agents broadcast demands; reservoir agents broadcast supply offers.'
        )
        # Critical districts go first; each request receives several small transfers.
        for request in critical:
            while self.state.received[request.district] < request.amount:
                if not self.allocate(request):
                    break
        # Round-robin iterations reduce starvation under supply shortages.
        while True:
            made_progress = False
            for request in others:
                made_progress = self.allocate(request) or made_progress
            if not made_progress:
                break
        self.decision_log.append('No more feasible requests; allocation cycle complete.')
