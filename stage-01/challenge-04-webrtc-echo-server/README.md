# Challenge 04: Minimal WebRTC Audio Echo Server

## Learning Objective
Combine everything you built in Challenges 1, 2, and 3 into a functioning, minimal WebRTC audio echo server. You will integrate SDP negotiation, STUN connectivity response (ICE binding), and RTP audio packet de-jittering into an async server that you can test directly with a browser and microphone.

## Background & Architecture
```mermaid
sequenceDiagram
    participant Browser as Browser (Microphone)
    participant Signaling as Signaling HTTP API
    participant Server as UDP Media Echo Server

    Browser->>Signaling: POST /offer (SDP Offer)
    Signaling->>Browser: 200 OK (SDP Answer via Challenge 1)
    Browser->>Server: UDP: STUN Binding Request (ICE check via Challenge 2)
    Server->>Browser: UDP: STUN Binding Response (XOR-MAPPED-ADDRESS)
    Note over Browser,Server: ICE Succeeded! Media transport unlocked.
    loop Every 20ms
        Browser->>Server: UDP: RTP Packet (Opus audio)
        Note over Server: Jitter Buffer (Challenge 3)
        Server->>Browser: UDP: RTP Packet Echo
        Browser->>Browser: Plays audio back through headphones
    end
```

### Protocol Mechanics
1. **Signaling Handshake**:
   - The browser creates an offer (`createOffer()`) containing audio tracks and codecs.
   - The server negotiates using your `negotiate_sdp_answer` from Challenge 1, ensuring Opus is selected and assigning the server's local UDP audio port.
2. **STUN Binding (ICE Connectivity Check)**:
   - Before sending audio, the browser sends STUN Binding Requests (message type `0x0001`) over UDP to the server port.
   - The server must respond with a STUN Binding Success Response (`0x0101`), echoing the 12-byte Transaction ID and returning the browser's external IP/port via the `XOR-MAPPED-ADDRESS` attribute (`0x0020`).
3. **Audio Echo Loop**:
   - Browser streams 20ms Opus RTP packets.
   - Server depacketizes with `RTPPacket.unpack`, stabilizes arrival bursts with `AdaptiveJitterBuffer`, and transmits the packets back to the client.

## Task
Open [`webrtc_echo_server.py`](file:///Users/shreyanshgupta/learning/voice_oss/stage-01/challenge-04-webrtc-echo-server/webrtc_echo_server.py) and implement:
1. `handle_signaling_offer(offer_sdp: str) -> str`: Generate the SDP answer embedding the server's UDP media port.
2. `create_stun_success_response(transaction_id: bytes, client_ip: str, client_port: int) -> bytes`: Build the 20-byte STUN header + XOR-MAPPED-ADDRESS attribute per RFC 5389/8489.
3. `handle_rtp_frame(raw_packet: bytes, arrival_ts: int) -> Optional[bytes]`: Ingest incoming RTP frame into the jitter buffer and return the ready-to-play packet packed for echo.

## Files to Edit
- [`webrtc_echo_server.py`](file:///Users/shreyanshgupta/learning/voice_oss/stage-01/challenge-04-webrtc-echo-server/webrtc_echo_server.py)

## Validation Command
```bash
python3 stage-01/challenge-04-webrtc-echo-server/test_echo_server.py
```

## Interactive Browser Microphone Test
Once tests pass, you can run the live server and talk to it:
```bash
python3 stage-01/challenge-04-webrtc-echo-server/webrtc_echo_server.py
```
Then open [`echo_test.html`](file:///Users/shreyanshgupta/learning/voice_oss/stage-01/challenge-04-webrtc-echo-server/echo_test.html) in Chrome or Safari, click **Start Audio Echo**, speak into your microphone, and hear your voice echoed through your own WebRTC server!

## Hint Ladder
- **Hint 1 (STUN Magic Cookie & XOR)**:
  STUN magic cookie is `0x2112A442`. In `XOR-MAPPED-ADDRESS`, the port is XOR'd with `(0x2112A442 >> 16)` = `0x2112`, and an IPv4 address is XOR'd with `0x2112A442`.
- **Hint 2 (STUN Attribute Header)**:
  Attribute type `0x0020` (2 bytes), Attribute length `0x0008` (2 bytes for IPv4). Payload: family `0x01` (1 byte), reserved `0x00` (1 byte), XOR'd port (2 bytes), XOR'd IPv4 (4 bytes).
- **Hint 3 (Re-using Challenges 1 & 3)**:
  Import `negotiate_sdp_answer` from Challenge 1 and `RTPPacket`, `AdaptiveJitterBuffer` from Challenge 3!
