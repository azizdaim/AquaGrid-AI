"""Simulation state: everything about the city that changes during a run.

The static layout lives in model.WaterNetwork and is shared read-only.
Agents perceive and act on a CityState; each run owns its own instance.
"""
from dataclasses import dataclass, field
from typing import Dict, List, Set

from .model import Pipe, WaterNetwork


@dataclass
class CityState:
    network: WaterNetwork
    reservoir_level: Dict[str, int]  # water left in each reservoir
    demand: Dict[str, int]           # true demand of each district
    received: Dict[str, int]         # water delivered to each district so far
    flow: Dict[Pipe, int] = field(default_factory=dict)  # units in each pipe this step
    failed: Set[Pipe] = field(default_factory=set)
    allowance: Dict[str, int] = field(default_factory=dict)  # rationing; absent = no limit
    observed: Dict[str, int] = field(default_factory=dict)   # meter readings agents act on
    meter_error: float = 0.0  # the meters' rated accuracy (+/- fraction), known to agents
    counters: Dict[str, int] = field(default_factory=dict)  # search work this hour (A*, CSP)

    def __post_init__(self):
        if not self.observed:  # no meters given: perfect meters
            self.observed = dict(self.demand)

    @classmethod
    def initial(cls, network: WaterNetwork, supply_multiplier: float = 1,
                demand_multiplier: float = 1) -> 'CityState':
        """Fresh state: reservoirs full (storage), base demand, both optionally scaled."""
        nodes = network.nodes.values()
        return cls(
            network=network,
            reservoir_level={n.id: round(n.storage * supply_multiplier)
                             for n in nodes if n.kind == 'reservoir'},
            demand={n.id: round(n.demand * demand_multiplier)
                    for n in nodes if n.kind == 'district'},
            received={n.id: 0 for n in nodes if n.kind == 'district'},
        )

    def copy(self) -> 'CityState':
        """Independent copy; the static network is shared, never copied."""
        return CityState(self.network, dict(self.reservoir_level), dict(self.demand),
                         dict(self.received), dict(self.flow), set(self.failed),
                         dict(self.allowance), dict(self.observed), self.meter_error)

    def count(self, name: str, n: int = 1) -> None:
        self.counters[name] = self.counters.get(name, 0) + n

    def remaining(self, pipe: Pipe) -> int:
        return 0 if pipe in self.failed else pipe.capacity - self.flow.get(pipe, 0)

    def path_capacity(self, path: List[str]) -> int:
        return min((self.remaining(self.network.get_pipe(a, b))
                    for a, b in zip(path, path[1:])), default=0)

    def move_water(self, path: List[str], volume: int) -> None:
        if volume <= 0 or len(path) < 2 or volume > self.path_capacity(path):
            raise ValueError('Invalid volume or insufficient pipeline capacity')
        for a, b in zip(path, path[1:]):
            pipe = self.network.get_pipe(a, b)
            self.flow[pipe] = self.flow.get(pipe, 0) + volume

    def available(self, reservoir: str) -> int:
        """Water this reservoir may release now: its level, capped by any allowance."""
        level = self.reservoir_level[reservoir]
        return min(level, self.allowance.get(reservoir, level))

    def release(self, reservoir: str, amount: int) -> None:
        if amount <= 0 or amount > self.available(reservoir):
            raise ValueError('Cannot release more than current supply or allowance')
        self.reservoir_level[reservoir] -= amount
        if reservoir in self.allowance:
            self.allowance[reservoir] -= amount
