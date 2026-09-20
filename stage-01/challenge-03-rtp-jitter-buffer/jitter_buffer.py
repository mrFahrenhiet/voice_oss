from __future__ import annotations

from typing import List, Optional
from rtp_packet import RTPPacket


def calculate_jitter(prev_jitter: float, prev_transit: int, curr_transit: int) -> float:
    """
    RFC 3550 Inter-arrival jitter estimator:
    D(i-1, i) = curr_transit - prev_transit
    J(i) = J(i-1) + (|D(i-1, i)| - J(i-1)) / 16.0
    """
    # TODO: Implement this function.
    raise NotImplementedError("Implement calculate_jitter")


class AdaptiveJitterBuffer:
    def __init__(self, target_delay_packets: int = 2):
        self.target_delay = target_delay_packets
        self.buffer: List[RTPPacket] = []
        self.last_popped_seq: Optional[int] = None
        self.jitter: float = 0.0
        self.last_transit: Optional[int] = None

    def push(self, packet: RTPPacket, arrival_timestamp: int) -> bool:
        """
        Push packet into buffer in sorted sequence order.
        - Calculate jitter using (arrival_timestamp - packet.timestamp).
        - Drop if duplicate of existing packet in buffer or already played.
        - Return True if packet was accepted, False if dropped.
        """
        # TODO: Implement this function.
        raise NotImplementedError("Implement AdaptiveJitterBuffer.push")

    def pop(self) -> Optional[RTPPacket]:
        """
        Pop the next in-order packet from the buffer.
        If buffer size < target_delay, returns None to allow initial prebuffering.
        """
        # TODO: Implement this function.
        raise NotImplementedError("Implement AdaptiveJitterBuffer.pop")
