import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "challenge-01-sdp-negotiator"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "challenge-03-rtp-jitter-buffer"))

from webrtc_echo_server import (
    WebRTCAudioEchoServer,
    create_stun_success_response,
    is_stun_packet,
    STUN_MAGIC_COOKIE,
    STUN_BINDING_REQUEST,
    STUN_BINDING_RESPONSE,
    ATTR_XOR_MAPPED_ADDRESS,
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
