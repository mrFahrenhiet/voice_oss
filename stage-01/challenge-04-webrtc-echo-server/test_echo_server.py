import base64
import hashlib
import json
import os
import socket
import struct
import sys
import unittest
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "challenge-01-sdp-negotiator"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "challenge-03-rtp-jitter-buffer"))

from webrtc_echo_server import (
    WebRTCAudioEchoServer,
    create_stun_success_response,
    is_stun_packet,
    STUN_MAGIC_COOKIE,
    STUN_BINDING_RESPONSE,
    ATTR_XOR_MAPPED_ADDRESS,
)
from signaling_gateway import SignalingGateway, WS_MAGIC_GUID, encode_ws_frame
from turn_client_example import (
    TURNRelayClient,
    compute_turn_key,
    parse_attributes,
    ATTR_REQUESTED_TRANSPORT,
    ATTR_LIFETIME,
    ATTR_MESSAGE_INTEGRITY,
)
from rtp_packet import RTPPacket

SAMPLE_OFFER = """v=0
o=- 9999999 2 IN IP4 127.0.0.1
s=-
t=0 0
m=audio 9 UDP/TLS/RTP/SAVPF 111 0
a=mid:0
a=rtpmap:111 opus/48000/2
a=rtpmap:0 PCMU/8000
a=sendrecv
"""


class TestWebRTCEchoServer(unittest.TestCase):
    def test_signaling_offer_answer(self):
        server = WebRTCAudioEchoServer(host="127.0.0.1", port=50000)
        answer = server.handle_signaling_offer(SAMPLE_OFFER)
        
        self.assertIn("111 opus/48000/2", answer)
        self.assertNotIn("PCMU/8000", answer)
        self.assertIn("50000", answer, "SDP Answer should bind to the server's UDP audio port")

    def test_signaling_gateway_http_endpoint(self):
        class MockServer:
            def handle_signaling_offer(self, sdp: str) -> str:
                return "v=0\r\nm=audio 50000 UDP/TLS/RTP/SAVPF 111\r\na=rtpmap:111 opus/48000/2\r\n"

        gateway = SignalingGateway(MockServer(), host="127.0.0.1", port=8001)
        gateway.start(block=False)

        try:
            req = urllib.request.Request(
                "http://127.0.0.1:8001/offer",
                data=json.dumps({"sdp": SAMPLE_OFFER}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=2.0) as resp:
                self.assertEqual(resp.status, 200)
                body = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(body.get("type"), "answer")
                self.assertIn("m=audio 50000", body.get("sdp", ""))
        finally:
            gateway.stop()

    def test_websocket_p2p_sdp_and_ice_exchange(self):
        """Simulate Phone and Tablet joining a WebSocket room and exchanging >2KB SDP & ICE."""
        def ws_connect(port: int):
            sock = socket.create_connection(("127.0.0.1", port), timeout=2.0)
            try:
                key = base64.b64encode(os.urandom(16)).decode("ascii")
                req = (
                    f"GET /ws HTTP/1.1\r\n"
                    f"Host: 127.0.0.1:{port}\r\n"
                    "Upgrade: websocket\r\n"
                    "Connection: Upgrade\r\n"
                    f"Sec-WebSocket-Key: {key}\r\n"
                    "Sec-WebSocket-Version: 13\r\n\r\n"
                ).encode("ascii")
                sock.sendall(req)
                buf = b""
                while b"\r\n\r\n" not in buf:
                    chunk = sock.recv(4096)
                    if not chunk:
                        break
                    buf += chunk
                expected_accept = base64.b64encode(
                    hashlib.sha1((key + WS_MAGIC_GUID).encode("ascii")).digest()
                ).decode("ascii")
                self.assertIn("101 Switching Protocols", buf.decode("ascii"))
                self.assertIn(expected_accept, buf.decode("ascii"))
                return sock
            except Exception:
                sock.close()
                raise

        def ws_send_json(sock: socket.socket, obj: dict):
            payload = json.dumps(obj).encode("utf-8")
            mask = os.urandom(4)
            header = bytearray([0x81])
            n = len(payload)
            if n < 126:
                header.append(0x80 | n)
            else:
                header.append(0x80 | 126)
                header.extend(struct.pack("!H", n))
            header.extend(mask)
            masked = bytes(b ^ mask[i & 3] for i, b in enumerate(payload))
            sock.sendall(bytes(header) + masked)

        def ws_recv_json(sock: socket.socket) -> dict:
            def recv_exact(count: int) -> bytes:
                out = bytearray()
                while len(out) < count:
                    chunk = sock.recv(count - len(out))
                    if not chunk:
                        raise EOFError("Socket closed")
                    out.extend(chunk)
                return bytes(out)

            b1, b2 = recv_exact(2)
            length = b2 & 0x7F
            if length == 126:
                (length,) = struct.unpack("!H", recv_exact(2))
            elif length == 127:
                (length,) = struct.unpack("!Q", recv_exact(8))
            data = recv_exact(length)
            return json.loads(data.decode("utf-8"))

        gateway = SignalingGateway(echo_server=None, host="127.0.0.1", port=8002)
        gateway.start(block=False)
        phone = tablet = None
        try:
            phone = ws_connect(8002)
            tablet = ws_connect(8002)

            ws_send_json(phone, {"type": "join", "room": "demo", "peerId": "iphone-1", "device": "iPhone"})
            self.assertEqual(ws_recv_json(phone)["type"], "joined")

            ws_send_json(tablet, {"type": "join", "room": "demo", "peerId": "ipad-1", "device": "iPad"})
            tablet_joined = ws_recv_json(tablet)
            self.assertEqual(tablet_joined["peers"][0]["peerId"], "iphone-1")
            self.assertEqual(ws_recv_json(phone)["type"], "peer-joined")

            # Send realistic >2KB SDP (verifies RFC 6455 extended 16-bit framing)
            large_sdp = SAMPLE_OFFER + ("a=candidate:1 1 UDP 2122260223 192.168.49.70 50000 typ host\r\n" * 40)
            ws_send_json(phone, {"type": "offer", "target": "ipad-1", "sdp": large_sdp})
            relayed_offer = ws_recv_json(tablet)
            self.assertEqual(relayed_offer["type"], "offer")
            self.assertEqual(relayed_offer["from"], "iphone-1")
            self.assertEqual(relayed_offer["sdp"], large_sdp)

            ws_send_json(tablet, {"type": "answer", "target": "iphone-1", "sdp": "v=0\r\nm=audio 9 UDP/TLS/RTP/SAVPF 111\r\n"})
            relayed_answer = ws_recv_json(phone)
            self.assertEqual(relayed_answer["type"], "answer")
            self.assertEqual(relayed_answer["from"], "ipad-1")

            ws_send_json(phone, {"type": "ice-candidate", "target": "ipad-1", "candidate": {"candidate": "candidate:1 1 udp 123 1.2.3.4 9999 typ srflx"}})
            relayed_ice = ws_recv_json(tablet)
            self.assertEqual(relayed_ice["type"], "ice-candidate")
            self.assertIn("srflx", relayed_ice["candidate"]["candidate"])
        finally:
            if phone:
                phone.close()
            if tablet:
                tablet.close()
            gateway.stop()

    def test_stun_success_response(self):
        tx_id = b"\x01\x02\x03\x04\x05\x06\x07\x08\t\n\x0b\x0c"
        client_ip = "192.168.1.50"
        client_port = 54321

        response = create_stun_success_response(tx_id, client_ip, client_port)
        self.assertTrue(is_stun_packet(response))

        msg_type, msg_len, magic = struct.unpack("!HHI", response[:8])
        self.assertEqual(msg_type, STUN_BINDING_RESPONSE)
        self.assertEqual(magic, STUN_MAGIC_COOKIE)
        self.assertEqual(response[8:20], tx_id)

        # Attribute parsing
        attr_type, attr_len = struct.unpack("!HH", response[20:24])
        self.assertEqual(attr_type, ATTR_XOR_MAPPED_ADDRESS)
        self.assertEqual(attr_len, 8)

        # XOR port verify
        _, xor_port = struct.unpack("!HH", response[24:28])
        expected_xor_port = client_port ^ (STUN_MAGIC_COOKIE >> 16)
        self.assertEqual(xor_port, expected_xor_port)

    def test_turn_allocate_request_construction(self):
        client = TURNRelayClient(
            turn_host="127.0.0.1", turn_port=3478,
            username="voice_user", password="voice_password", realm="voice.local"
        )
        tx_id = b"\xaa" * 12
        # Authenticated allocate packet
        packet = client.build_allocate_request(tx_id, nonce=b"xyz123", realm="voice.local")
        
        attrs = parse_attributes(packet)
        self.assertIn(ATTR_REQUESTED_TRANSPORT, attrs)
        self.assertIn(ATTR_LIFETIME, attrs)
        self.assertIn(ATTR_MESSAGE_INTEGRITY, attrs, "Authenticated TURN Allocate must contain HMAC MESSAGE-INTEGRITY")
        self.assertEqual(len(attrs[ATTR_MESSAGE_INTEGRITY]), 20)

    def test_rtp_echo_flow(self):
        server = WebRTCAudioEchoServer(port=50000)
        
        def make_pkt(seq: int, ts: int) -> bytes:
            pkt = RTPPacket(
                version=2, padding=False, extension=False, csrc_count=0,
                marker=False, payload_type=111, sequence_number=seq,
                timestamp=ts, ssrc=999, payload=b"opus_frame_data"
            )
            return pkt.pack()

        # Send packet 100 (target delay = 2, so prebuffers)
        out1 = server.handle_rtp_frame(make_pkt(100, 960), arrival_ts=1000)
        
        # Send packet 101
        out2 = server.handle_rtp_frame(make_pkt(101, 1440), arrival_ts=1020)
        self.assertIsNotNone(out2, "Jitter buffer should pop in-order audio packet once target delay met")
        
        echoed_pkt = RTPPacket.unpack(out2)
        self.assertEqual(echoed_pkt.sequence_number, 100)
        self.assertEqual(echoed_pkt.payload, b"opus_frame_data")


if __name__ == "__main__":
    unittest.main()
