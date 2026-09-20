# Challenge 03: Opus RTP Packetizer & Adaptive Jitter Buffer

## Learning Objective
Understand how real-time audio is transported over unreliable UDP networks using the Real-Time Transport Protocol (RTP, RFC 3550). You will implement an RTP packet parser, calculate inter-arrival jitter using the RFC 3550 filter, and build a playout jitter buffer that reorders out-of-order audio packets.

## Background & Context
In your notes on `01_webRTC_fundamentals.md`:
- *"RTP gives flexibility to the developer, allowing them to handle latency, packet loss, and congestion as they please."*
- WebRTC transmits Opus audio in 20ms frames at a 48kHz clock rate.
- Because UDP does not guarantee packet ordering or delivery, packets arrive with varying delay (jitter), out-of-order, or duplicated.
- A voice agent requires a **jitter buffer** to smooth out network bursts before passing audio frames to speech recognition (STT) or playback.
- If the buffer is too small, audio stutters; if too large, voice interaction feels sluggish.

## Task
1. In [`rtp_packet.py`](file:///Users/shreyanshgupta/learning/voice_oss/stage-01/challenge-03-rtp-jitter-buffer/rtp_packet.py):
   - Implement `RTPPacket.unpack(raw_bytes: bytes) -> RTPPacket`: Parse the 12-byte RFC 3550 header (version, marker, payload type, sequence number, timestamp, ssrc, and payload).
   - Implement `RTPPacket.pack() -> bytes`: Serialize the packet to wire format.
2. In [`jitter_buffer.py`](file:///Users/shreyanshgupta/learning/voice_oss/stage-01/challenge-03-rtp-jitter-buffer/jitter_buffer.py):
   - Implement `calculate_jitter(prev_jitter: float, prev_transit: int, curr_transit: int) -> float`: Implement the RFC 3550 1st-order estimator ($J = J + \frac{|D| - J}{16}$).
   - Implement `AdaptiveJitterBuffer.push(packet: RTPPacket, arrival_time: int)`: Insert packet into ordered queue, discarding duplicates.
   - Implement `AdaptiveJitterBuffer.pop() -> Optional[RTPPacket]`: Emit the next expected packet in sequence.

## Files to Edit
- [`rtp_packet.py`](file:///Users/shreyanshgupta/learning/voice_oss/stage-01/challenge-03-rtp-jitter-buffer/rtp_packet.py)
- [`jitter_buffer.py`](file:///Users/shreyanshgupta/learning/voice_oss/stage-01/challenge-03-rtp-jitter-buffer/jitter_buffer.py)

## Validation Command
```bash
python3 stage-01/challenge-03-rtp-jitter-buffer/test_jitter_buffer.py
```

## Passing Criteria
- All tests in `test_jitter_buffer.py` pass.
- RTP pack and unpack round-trip preserves all header fields and payload bytes.
- Jitter calculation matches RFC 3550 reference values.
- Jitter buffer successfully reorders packets that arrive out-of-order (e.g. sequence 101 arrives before 100).
- Duplicate sequence numbers are ignored.

## Hint Ladder
- **Hint 1 (RTP Header Struct)**:
  The first 12 bytes can be unpacked using Python's `struct.unpack("!BBHII", raw_bytes[:12])`.
  - Byte 0: `(version << 6) | (padding << 5) | (extension << 4) | csrc_count`
  - Byte 1: `(marker << 7) | payload_type`
  - Next 2 bytes: Sequence number (unsigned short, big-endian `!H`)
  - Next 4 bytes: Timestamp (unsigned int, big-endian `!I`)
  - Next 4 bytes: SSRC (unsigned int, big-endian `!I`)
- **Hint 2 (Transit Difference)**:
  $D = \text{curr\_transit} - \text{prev\_transit}$.
  The updated jitter is:
  $J_{new} = J_{prev} + \frac{|D| - J_{prev}}{16.0}$.
- **Hint 3 (Playout Queue)**:
  Maintain packets in a min-heap or sorted list keyed by sequence number. Remember to handle sequence number rollover ($65535 \rightarrow 0$) when building production buffers.
