from __future__ import annotations

import asyncio
import socket
import struct
import sys
from pathlib import Path
from typing import Optional, Tuple

# Path resolution to reuse components from challenges 1, 2, and 3
CHALLENGE_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CHALLENGE_ROOT / "challenge-01-sdp-negotiator"))
sys.path.insert(0, str(CHALLENGE_ROOT / "challenge-02-ice-controller"))
sys.path.insert(0, str(CHALLENGE_ROOT / "challenge-03-rtp-jitter-buffer"))

from sdp_negotiator import negotiate_sdp_answer
from rtp_packet import RTPPacket
from jitter_buffer import AdaptiveJitterBuffer


# RFC 5389 / 8489 STUN Constants
STUN_MAGIC_COOKIE = 0x2112A442
STUN_BINDING_REQUEST = 0x0001
STUN_BINDING_RESPONSE = 0x0101
ATTR_XOR_MAPPED_ADDRESS = 0x0020


def is_stun_packet(data: bytes) -> bool:
    """Return True if UDP packet has STUN magic cookie at byte offset 4."""
    if len(data) < 20:
        return False
    cookie = struct.unpack("!I", data[4:8])[0]
    return cookie == STUN_MAGIC_COOKIE


def create_stun_success_response(
    transaction_id: bytes,
    client_ip: str,
    client_port: int,
) -> bytes:
    """
    Build RFC 5389 STUN Binding Success Response:
    - 20-byte Header: Type (0x0101), Msg Length (8 bytes attr header + payload), Magic Cookie, Transaction ID (12 bytes)
    - XOR-MAPPED-ADDRESS Attribute (Type 0x0020, Length 8)
      - Family 0x01 (IPv4), Port XOR'd with (0x2112A442 >> 16), IP XOR'd with 0x2112A442.
    """
    # TODO: Implement this function.
    raise NotImplementedError("Implement create_stun_success_response")


class WebRTCAudioEchoServer:
    def __init__(self, host: str = "127.0.0.1", port: int = 50000):
        self.host = host
        self.port = port
        self.jitter_buffer = AdaptiveJitterBuffer(target_delay_packets=2)
        self.client_addr: Optional[Tuple[str, int]] = None
        self.ssrc = 12345678

    def handle_signaling_offer(self, offer_sdp: str) -> str:
        """
        1. Use negotiate_sdp_answer from Challenge 1 to produce answer for 'opus'.
        2. Ensure the media section reflects this server's UDP port.
        """
        # TODO: Implement this function.
        raise NotImplementedError("Implement handle_signaling_offer")

    def handle_incoming_datagram(
        self,
        data: bytes,
        addr: Tuple[str, int],
        arrival_ts: int = 0,
    ) -> Optional[bytes]:
        """
        Dispatcher for UDP datagram:
        - If STUN packet: generate STUN binding success response.
        - If RTP packet: feed into jitter buffer, pop in-order frame, and pack echo frame.
        """
        self.client_addr = addr
        if is_stun_packet(data):
            msg_type = struct.unpack("!H", data[:2])[0]
            if msg_type == STUN_BINDING_REQUEST:
                tx_id = data[8:20]
                return create_stun_success_response(tx_id, addr[0], addr[1])
            return None

        # Otherwise treat as RTP audio packet
        return self.handle_rtp_frame(data, arrival_ts)

    def handle_rtp_frame(self, raw_packet: bytes, arrival_ts: int = 0) -> Optional[bytes]:
        """
        1. Unpack raw_packet into RTPPacket.
        2. Push into self.jitter_buffer.
        3. Pop next in-order packet from self.jitter_buffer.
        4. If packet popped: return packet.pack() for echo transmission; else return None.
        """
        # TODO: Implement this function.
        raise NotImplementedError("Implement handle_rtp_frame")


if __name__ == "__main__":
    print("Starting WebRTC Audio Echo Server...")
    # Runnable server entry point for manual testing
