import sys
import unittest
from pathlib import Path

# Add current challenge directory to path for imports
sys.path.insert(0, str(Path(__file__).resolve().parent))

from ice_controller import (
    CandidateType,
    CheckState,
    ICECandidate,
    ICEAgent,
    calculate_candidate_priority,
    calculate_pair_priority,
    form_candidate_pairs,
)


class TestICEController(unittest.TestCase):
    def test_candidate_priority_ordering(self):
        host_prio = calculate_candidate_priority(CandidateType.HOST, component_id=1)
        srflx_prio = calculate_candidate_priority(CandidateType.SRFLX, component_id=1)
        relay_prio = calculate_candidate_priority(CandidateType.RELAY, component_id=1)

        # RFC 8445: Host priority must exceed STUN srflx, which exceeds TURN relay
        self.assertGreater(host_prio, srflx_prio)
        self.assertGreater(srflx_prio, relay_prio)
        self.assertEqual(relay_prio >> 24, 0)

    def test_pair_priority_calculation(self):
        # Let G = 2130706431 (controlling), D = 1694498815 (controlled)
        g = 2130706431
        d = 1694498815
        prio = calculate_pair_priority(g, d)
        
        # Min(G, D) = D, G > D so tie breaker adds 1
        expected = (1 << 32) * d + 2 * g + 1
        self.assertEqual(prio, expected)

    def test_form_and_sort_candidate_pairs(self):
        local_host = ICECandidate(
            foundation="1", component_id=1, transport="udp",
            priority=calculate_candidate_priority(CandidateType.HOST, 1),
            ip="192.168.1.10", port=50000, type=CandidateType.HOST
        )
        local_relay = ICECandidate(
            foundation="2", component_id=1, transport="udp",
            priority=calculate_candidate_priority(CandidateType.RELAY, 1),
            ip="34.100.0.5", port=3478, type=CandidateType.RELAY
        )
        remote_host = ICECandidate(
            foundation="3", component_id=1, transport="udp",
            priority=calculate_candidate_priority(CandidateType.HOST, 1),
            ip="10.0.0.2", port=50002, type=CandidateType.HOST
        )

        pairs = form_candidate_pairs(
            local_candidates=[local_relay, local_host],
            remote_candidates=[remote_host],
            is_controlling=True
        )

        self.assertEqual(len(pairs), 2)
        # Pair with Host + Host must have higher priority than Relay + Host
        self.assertGreater(pairs[0].priority, pairs[1].priority)
        self.assertEqual(pairs[0].local.type, CandidateType.HOST)

    def test_agent_state_machine_nomination(self):
        local = ICECandidate("1", 1, "udp", 2000, "10.0.0.1", 5000, CandidateType.HOST)
        remote = ICECandidate("2", 1, "udp", 2000, "10.0.0.2", 5000, CandidateType.HOST)
        pairs = form_candidate_pairs([local], [remote], is_controlling=True)

        agent = ICEAgent(is_controlling=True)
        agent.initialize_checklist(pairs)
        self.assertEqual(agent.pairs[0].state, CheckState.WAITING)

        agent.step_check(pair_id=agent.pairs[0].pair_id, success=True, nominated=True)
        self.assertEqual(agent.pairs[0].state, CheckState.SUCCEEDED)
        self.assertIsNotNone(agent.selected_pair)
        self.assertEqual(agent.selected_pair.pair_id, agent.pairs[0].pair_id)


if __name__ == "__main__":
    unittest.main()
