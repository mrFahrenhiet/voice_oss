from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional


class CandidateType(str, Enum):
    HOST = "host"
    PRFLX = "prflx"
    SRFLX = "srflx"
    RELAY = "relay"


# Standard RFC 8445 type preferences (0 to 126)
TYPE_PREFERENCES = {
    CandidateType.HOST: 126,
    CandidateType.PRFLX: 110,
    CandidateType.SRFLX: 100,
    CandidateType.RELAY: 0,
}


class CheckState(str, Enum):
    FROZEN = "Frozen"
    WAITING = "Waiting"
    IN_PROGRESS = "In-Progress"
    SUCCEEDED = "Succeeded"
    FAILED = "Failed"


@dataclass
class ICECandidate:
    foundation: str
    component_id: int          # 1 = RTP, 2 = RTCP
    transport: str             # "udp" or "tcp"
    priority: int
    ip: str
    port: int
    type: CandidateType
    related_address: Optional[str] = None
    related_port: Optional[int] = None


@dataclass
class CandidatePair:
    pair_id: str
    local: ICECandidate
    remote: ICECandidate
    priority: int
    state: CheckState = CheckState.FROZEN
    nominated: bool = False


def calculate_candidate_priority(
    candidate_type: CandidateType,
    component_id: int,
    local_pref: int = 65535,
) -> int:
    """
    Calculate RFC 8445 candidate priority:
    priority = (2^24 * type_pref) + (2^8 * (65535 - component_id)) + (local_pref & 0xFF)
    """
    # TODO: Implement this function.
    raise NotImplementedError("Implement calculate_candidate_priority")


def calculate_pair_priority(
    controlling_priority: int,
    controlled_priority: int,
) -> int:
    """
    Calculate RFC 8445 candidate pair priority:
    pair_priority = (2^32 * min(G, D)) + (2 * max(G, D)) + (1 if G > D else 0)
    where G is controlling_priority, D is controlled_priority.
    """
    # TODO: Implement this function.
    raise NotImplementedError("Implement calculate_pair_priority")


def form_candidate_pairs(
    local_candidates: List[ICECandidate],
    remote_candidates: List[ICECandidate],
    is_controlling: bool,
) -> List[CandidatePair]:
    """
    Form candidate pairs where component IDs match.
    Calculate pair priority depending on who is controlling.
    Sort pairs in descending order of pair priority.
    """
    # TODO: Implement this function.
    raise NotImplementedError("Implement form_candidate_pairs")


class ICEAgent:
    def __init__(self, is_controlling: bool):
        self.is_controlling = is_controlling
        self.pairs: List[CandidatePair] = []
        self.selected_pair: Optional[CandidatePair] = None

    def initialize_checklist(self, pairs: List[CandidatePair]) -> None:
        """Initialize checklist: unfreeze highest priority pair to Waiting."""
        self.pairs = pairs
        if self.pairs:
            self.pairs[0].state = CheckState.WAITING

    def step_check(self, pair_id: str, success: bool, nominated: bool = False) -> None:
        """
        Record result of a connectivity check.
        - Transition pair state to SUCCEEDED or FAILED.
        - If success and nominated, set selected_pair.
        - If success, unfreeze the next waiting/frozen pair in the checklist.
        """
        # TODO: Implement this function.
        raise NotImplementedError("Implement step_check")
