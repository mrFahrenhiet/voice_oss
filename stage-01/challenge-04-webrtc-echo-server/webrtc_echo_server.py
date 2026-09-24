from __future__ import annotations

import asyncio
import os
import socket
import struct
import sys
import threading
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
from signaling_gateway import SignalingGateway


# RFC 5389 / 8489 STUN Constants
STUN_MAGIC_COOKIE = 0x2112A442
STUN_BINDING_REQUEST = 0x0001
STUN_BINDING_RESPONSE = 0x0101
ATTR_XOR_MAPPED_ADDRESS = 0x0020


def get_local_ip() -> str:
    """Detect LAN IP address for multi-device / mobile phone connectivity."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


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
    def __init__(
        self,
        host: str = "0.0.0.0",
        port: int = 50000,
        advertised_ip: Optional[str] = None,
    ):
        self.host = host
        self.port = port
        self.advertised_ip = advertised_ip or os.environ.get("ADVERTISED_IP") or get_local_ip()
        self.jitter_buffer = AdaptiveJitterBuffer(target_delay_packets=2)
        self.client_addr: Optional[Tuple[str, int]] = None
        self.ssrc = 12345678
        self._running = False
        self._sock: Optional[socket.socket] = None

    def handle_signaling_offer(self, offer_sdp: str) -> str:
        """
        1. Use negotiate_sdp_answer from Challenge 1 to produce answer for 'opus'.
        2. Ensure the media section reflects this server's UDP port.
        3. Advertise the server's LAN/Public IP and candidate attributes so remote mobile clients can connect.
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

    def run_udp_media_loop(self):
        """Run the UDP socket event loop receiving STUN checks and RTP audio."""
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.bind((self.host, self.port))
        self._running = True
        print(f"[MediaServer] UDP Media Socket listening at {self.host}:{self.port} (Advertised IP: {self.advertised_ip})")

        arrival_counter = 0
        try:
            while self._running:
                data, addr = self._sock.recvfrom(2048)
                arrival_counter += 960  # 20ms at 48kHz
                response = self.handle_incoming_datagram(data, addr, arrival_ts=arrival_counter)
                if response:
                    self._sock.sendto(response, addr)
        except KeyboardInterrupt:
            print("[MediaServer] Stopping UDP Media Server...")
        finally:
            if self._sock:
                self._sock.close()


def run_full_server(
    signaling_port: int = 8000,
    media_port: int = 50000,
    advertised_ip: Optional[str] = None,
):
    """Start both HTTP Signaling Gateway and UDP Media Server on 0.0.0.0."""
    lan_ip = advertised_ip or get_local_ip()
    server = WebRTCAudioEchoServer(host="0.0.0.0", port=media_port, advertised_ip=lan_ip)
    gateway = SignalingGateway(server, host="0.0.0.0", port=signaling_port)
    gateway.start(block=False)

    print("=================================================================")
    print(f"🚀 WebRTC Audio Echo Server & Signaling Gateway Started!")
    print(f"   - Local:            http://localhost:{signaling_port}")
    print(f"   - Same Wi-Fi (LAN): http://{lan_ip}:{signaling_port}")
    print(f"   - UDP Media Port:   0.0.0.0:{media_port} (Advertised: {lan_ip})")
    print("")
    print("📱 Connecting from a Mobile Phone:")
    print("   1. Same Wi-Fi: Open http://" + lan_ip + f":{signaling_port} on phone.")
    print("   2. Different Network (5G): Run a free HTTPS tunnel:")
    print(f"      brew install cloudflared && cloudflared tunnel --url http://localhost:{signaling_port}")
    print("      Then open the resulting https://*.trycloudflare.com URL on your phone!")
    print("=================================================================")

    try:
        server.run_udp_media_loop()
    finally:
        gateway.stop()


if __name__ == "__main__":
    run_full_server()
