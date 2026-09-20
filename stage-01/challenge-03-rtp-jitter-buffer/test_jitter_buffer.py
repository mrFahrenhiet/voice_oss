import sys
import unittest
from pathlib import Path

# Add current challenge directory to path for imports
sys.path.insert(0, str(Path(__file__).resolve().parent))

from rtp_packet import RTPPacket
from jitter_buffer import AdaptiveJitterBuffer, calculate_jitter


class TestRTPJitterBuffer(unittest.TestCase):
    def test_rtp_pack_unpack_roundtrip(self):
        original = RTPPacket(
            version=2,
            padding=False,
            extension=False,
            csrc_count=0,
            marker=True,
            payload_type=111,
            sequence_number=1042,
            timestamp=960000,
            ssrc=3735928559,
            payload=b"\xf8\xff\xfe\x01\x02\x03\x04"
        )
        wire_bytes = original.pack()
        self.assertEqual(len(wire_bytes), 12 + len(original.payload))

        unpacked = RTPPacket.unpack(wire_bytes)
        self.assertEqual(unpacked.version, original.version)
        self.assertEqual(unpacked.marker, original.marker)
        self.assertEqual(unpacked.payload_type, original.payload_type)
        self.assertEqual(unpacked.sequence_number, original.sequence_number)
        self.assertEqual(unpacked.timestamp, original.timestamp)
        self.assertEqual(unpacked.ssrc, original.ssrc)
        self.assertEqual(unpacked.payload, original.payload)

    def test_jitter_calculation_rfc3550(self):
        # Initial jitter = 0, D = 16
        # J = 0 + (16 - 0)/16 = 1.0
        j1 = calculate_jitter(prev_jitter=0.0, prev_transit=100, curr_transit=116)
        self.assertAlmostEqual(j1, 1.0, places=3)

        # Second transit with D = 32
        # J = 1.0 + (32 - 1.0)/16 = 1.0 + 31/16 = 2.9375
        j2 = calculate_jitter(prev_jitter=j1, prev_transit=116, curr_transit=148)
        self.assertAlmostEqual(j2, 2.9375, places=3)

    def test_jitter_buffer_reordering(self):
        jb = AdaptiveJitterBuffer(target_delay_packets=2)

        def make_pkt(seq: int, ts: int) -> RTPPacket:
            return RTPPacket(
                version=2, padding=False, extension=False, csrc_count=0,
                marker=False, payload_type=111, sequence_number=seq,
                timestamp=ts, ssrc=1001, payload=b"audio"
            )

        # Push packet 102 first (out of order arrival)
        jb.push(make_pkt(102, 1920), arrival_timestamp=2000)
        # Push packet 100
        jb.push(make_pkt(100, 960), arrival_timestamp=1020)
        # Push packet 101
        jb.push(make_pkt(101, 1440), arrival_timestamp=1500)

        # Pop should yield in sequence: 100, 101, 102
        p1 = jb.pop()
        self.assertIsNotNone(p1)
        self.assertEqual(p1.sequence_number, 100)

        p2 = jb.pop()
        self.assertIsNotNone(p2)
        self.assertEqual(p2.sequence_number, 101)

        p3 = jb.pop()
        self.assertIsNotNone(p3)
        self.assertEqual(p3.sequence_number, 102)

    def test_jitter_buffer_duplicate_drop(self):
        jb = AdaptiveJitterBuffer(target_delay_packets=1)

        pkt = RTPPacket(
            version=2, padding=False, extension=False, csrc_count=0,
            marker=False, payload_type=111, sequence_number=50,
            timestamp=480, ssrc=1001, payload=b"audio"
        )

        accepted_first = jb.push(pkt, arrival_timestamp=500)
        accepted_duplicate = jb.push(pkt, arrival_timestamp=510)

        self.assertTrue(accepted_first)
        self.assertFalse(accepted_duplicate, "Duplicate sequence packet must be dropped")


if __name__ == "__main__":
    unittest.main()
