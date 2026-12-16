"""Tests for the decentralized Contract Net policy (Milestone 5).

Agent rules are tested with hand-written messages and no full city: each agent
decides from its own data plus the messages it is given. Like M4, nothing
here asserts which policy is better.
"""
import unittest

from aquagrid.agents import DistrictAgent, NetworkAgent, ReservoirAgent, RouteProposal, WaterRequest
from aquagrid.model import Node, Pipe, WaterNetwork
from aquagrid.policies import POLICIES
from aquagrid.simulator import run_simulation
from aquagrid.state import CityState
from tests.test_policies import two_district_city


def agents_for(network):
    state = CityState.initial(network)
    reservoir = ReservoirAgent(network.nodes['R'], state)
    return state, reservoir, NetworkAgent(state)


class AnnounceTests(unittest.TestCase):
    def district(self, demand, critical, received=0):
        node = Node('D', 'D', 'district', 0, 0, demand=demand, priority=3, critical=critical)
        state = CityState(None, {}, {'D': demand}, {'D': received})
        return DistrictAgent(node, state)

    def test_critical_district_announces_its_full_need(self):
        self.assertEqual(self.district(50, True).announce(), WaterRequest('D', 50, 3, True))

    def test_other_districts_announce_at_most_20(self):
        self.assertEqual(self.district(50, False).announce().amount, 20)
        self.assertEqual(self.district(50, False, received=43).announce().amount, 7)

    def test_a_satisfied_district_announces_nothing(self):
        self.assertIsNone(self.district(50, False, received=50).announce())


class BidTests(unittest.TestCase):
    A = WaterRequest('A', 30, 5, False)
    B = WaterRequest('B', 30, 1, False)

    def test_bids_never_add_up_to_more_than_the_level(self):
        state, reservoir, network = agents_for(two_district_city())
        state.reservoir_level['R'] = 40
        bids = reservoir.bid([self.A, self.B], network)
        self.assertEqual([(b.district, b.capacity) for b in bids], [('A', 30), ('B', 10)])

    def test_critical_is_ranked_ahead_of_higher_priority(self):
        state, reservoir, network = agents_for(two_district_city())
        state.reservoir_level['R'] = 30
        critical_b = WaterRequest('B', 30, 1, True)
        bids = reservoir.bid([self.A, critical_b], network)
        self.assertEqual([(b.district, b.capacity) for b in bids], [('B', 30)])

    def test_no_bid_exceeds_the_route_capacity(self):
        _, reservoir, network = agents_for(two_district_city(a_pipe_capacity=5))
        bids = reservoir.bid([self.A], network)
        self.assertEqual(bids[0].capacity, 5)
        self.assertEqual(bids[0].path, ('R', 'J', 'A'))


class AwardTests(unittest.TestCase):
    def test_accepts_cheapest_first_and_never_more_than_announced(self):
        bid = lambda r, cost, cap: RouteProposal(r, 'D', (r, 'D'), cost, cap)
        bids = [bid('R2', 5, 10), bid('R1', 1, 10), bid('R3', 3, 50)]
        district = DistrictAgent(Node('D', 'D', 'district', 0, 0, demand=25), None)
        awards = district.award(bids, 25)
        self.assertEqual([(b.reservoir, units) for b, units in awards], [('R1', 10), ('R3', 15)])


class HandCheckableCityTests(unittest.TestCase):
    def test_takes_the_cheap_small_reservoir_then_tops_up(self):
        nodes = [Node('CHEAP', 'C', 'reservoir', 0, 0, storage=10),
                 Node('BIG', 'B', 'reservoir', 0, 0, storage=100),
                 Node('D', 'D', 'district', 1, 0, demand=30, priority=10, critical=True)]
        network = WaterNetwork(nodes, [Pipe('CHEAP', 'D', 100, 1), Pipe('BIG', 'D', 100, 5)])
        state = CityState.initial(network)
        transfers, _ = POLICIES['decentralized'](state)
        self.assertEqual([(t['source'], t['units']) for t in transfers], [('CHEAP', 10), ('BIG', 20)])
        self.assertEqual(state.received, {'D': 30})


class ContractFailureTests(unittest.TestCase):
    def test_second_award_on_a_full_pipe_fails_and_is_logged(self):
        # R --(cap 20)-- J --> A, B. The reservoir bids 20 to each: both bids
        # see the same 20 free units, because no one has used them yet.
        nodes = [Node('R', 'R', 'reservoir', 0, 0, storage=100),
                 Node('J', 'J', 'junction', 10, 0),
                 Node('A', 'A', 'district', 20, 10, demand=20, priority=1),
                 Node('B', 'B', 'district', 20, -10, demand=20, priority=1)]
        network = WaterNetwork(nodes, [Pipe('R', 'J', 20, 1), Pipe('J', 'A', 100, 1),
                                       Pipe('J', 'B', 100, 1)])
        state = CityState.initial(network)
        transfers, log = POLICIES['decentralized'](state)
        self.assertEqual(state.received, {'A': 20, 'B': 0})
        self.assertTrue(any('contract failed: pipe full' in line for line in log), log)
        round_1 = next(line for line in log if line.startswith('CNP round 1'))
        self.assertIn('1 contract failed, 20 units delivered', round_1)
        self.assertEqual(sum(t['units'] for t in transfers), 100 - state.reservoir_level['R'])


class ReproducibilityTests(unittest.TestCase):
    def test_same_seed_gives_identical_24_hour_run(self):
        run = lambda: run_simulation('combined', 24, seed=3, demand_noise=0.2,
                                     failure_rate=0.05, policy='decentralized')
        self.assertEqual(run(), run())


if __name__ == '__main__':
    unittest.main()
