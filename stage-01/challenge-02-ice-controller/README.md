# Challenge 02: ICE Candidate Gathering & Connectivity State Machine

## Learning Objective
Understand the mechanics of WebRTC NAT traversal and peer-to-peer connectivity establishment as defined in RFC 8445 (ICE). You will implement candidate priority scoring, pair formation, and the connectivity check state machine.

## Background & Context
In your notes on `01_webRTC_fundamentals.md` and your current reading of [03_connecting](https://webrtcforthecurious.com/docs/03-connecting/):
- Connecting requires peers to discover their own addresses (via STUN/TURN) and exchange them as **ICE Candidates**.
- Candidates come in 4 types: `host` (local IP), `srflx` (server-reflexive public IP via STUN), `prflx` (peer-reflexive), and `relay` (via TURN).
- RFC 8445 specifies deterministic formulas to score candidate priorities and pair priorities so both endpoints agree on which candidate pairs to test first.
- The state of each pair transitions:
  `Frozen` $\rightarrow$ `Waiting` $\rightarrow$ `In-Progress` $\rightarrow$ `Succeeded` (or `Failed`).
- The controlling agent nominates the selected active pair for media transmission.

## Task
Open [`ice_controller.py`](file:///Users/shreyanshgupta/learning/voice_oss/stage-01/challenge-02-ice-controller/ice_controller.py) and implement:
1. `calculate_candidate_priority(candidate_type: str, component_id: int, local_pref: int = 65535) -> int`: Implement the RFC 8445 priority formula.
2. `calculate_pair_priority(controlling_priority: int, controlled_priority: int) -> int`: Implement the RFC 8445 pair priority formula.
3. `form_candidate_pairs(local_candidates: list, remote_candidates: list, is_controlling: bool) -> list[CandidatePair]`: Pair matching components and sort descending by pair priority.
4. `ICEAgent.step_check(pair_id: str, success: bool, nominated: bool = False)`: Update pair check state and select nominated pair.

## Files to Edit
- [`ice_controller.py`](file:///Users/shreyanshgupta/learning/voice_oss/stage-01/challenge-02-ice-controller/ice_controller.py)

## Validation Command
```bash
python3 stage-01/challenge-02-ice-controller/test_ice_controller.py
```

## Passing Criteria
- All tests in `test_ice_controller.py` pass.
- Priority for `host` candidates is strictly higher than `srflx`, which is higher than `relay`.
- Candidate pairs are formed for matching components (e.g. RTP component 1 pairs with RTP component 1) and sorted highest priority first.
- Selected pair is set when a pair succeeds and nomination is confirmed.

## Hint Ladder
- **Hint 1 (Candidate Priority)**:
  `priority = (type_pref << 24) + ((65535 - component_id) << 8) + (local_pref & 0xFF)`.
  Use standard type preferences: `host` = 126, `prflx` = 110, `srflx` = 100, `relay` = 0.
- **Hint 2 (Pair Priority)**:
  Let $G$ be the priority of the controlling agent candidate, and $D$ be the controlled agent candidate:
  `pair_priority = (1 << 32) * min(G, D) + 2 * max(G, D) + (1 if G > D else 0)`.
- **Hint 3 (Check State Machine)**:
  Only transition pairs from `Frozen` or `Waiting` to `In-Progress`, and then to `Succeeded` or `Failed`.
