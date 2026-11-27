# Challenge 04: Minimal WebRTC Audio Echo Server & NAT Traversal (STUN & TURN)

## Learning Objective
Combine everything you built in Challenges 1, 2, and 3 into a complete, functioning WebRTC audio echo server with a dedicated **Signaling Gateway** and **STUN/TURN NAT Traversal**.

---

## 1. System Architecture (WebSocket P2P + Python Echo Mode)

### Mode A: Real-World WebSocket Signaling (Phone ↔ Tablet via Mac Server)
Most real WebRTC apps (Zoom, Google Meet, LiveKit) use **WebSockets (`ws://` / `wss://`)** for signaling so two peers can push SDP offers, answers, and Trickle ICE candidates in real time:

```mermaid
sequenceDiagram
    participant Phone as 📱 Phone Browser
    participant WS as ⚡ Mac Signaling Gateway (WS /ws :8000)
    participant Tablet as 📱 Tablet Browser

    Phone->>WS: WS Connect + {"type": "join", "room": "voice-room-1", "peerId": "iphone-..."}
    Tablet->>WS: WS Connect + {"type": "join", "room": "voice-room-1", "peerId": "ipad-..."}
    WS-->>Phone: {"type": "peer-joined", "peerId": "ipad-..."}

    Phone->>WS: {"type": "offer", "target": "ipad-...", "sdp": "v=0..."}
    WS-->>Tablet: Relays Offer SDP
    Tablet->>WS: {"type": "answer", "target": "iphone-...", "sdp": "v=0..."}
    WS-->>Phone: Relays Answer SDP

    Phone<<-->>Tablet: Trickle ICE candidates relayed over WS -> Direct UDP / TURN Media!
```

**Try Phone ↔ Tablet SDP Exchange right now** (even before completing Challenges 2–4):
```bash
python3 stage-01/challenge-04-webrtc-echo-server/signaling_gateway.py
```

### Mode B: Python WebRTC Audio Echo Server (HTTP `POST /offer`)

```mermaid
sequenceDiagram
    participant Browser as 🌐 Browser (Mic / Speakers)
    participant Signaling as ⚡ Signaling Gateway (HTTP/WS :8000)
    participant TURN as 🔄 Coturn Relay (:3478)
    participant Server as 🎧 WebRTC Media Echo Server (UDP :50000)

    Browser->>Signaling: GET / (Loads echo_test.html)
    Browser->>Signaling: POST /offer (Sends SDP Offer)
    Signaling->>Server: Invokes handle_signaling_offer() [Challenge 1]
    Server-->>Signaling: Returns SDP Answer with audio port :50000
    Signaling-->>Browser: 200 OK (SDP Answer)

    alt Direct P2P (STUN / Full-Cone NAT)
        Browser->>Server: UDP: STUN Binding Request (:50000)
        Server->>Browser: UDP: STUN Binding Response (XOR-MAPPED-ADDRESS)
        Note over Browser,Server: Direct ICE Candidate Succeeded!
    else Strict / Symmetric NAT (STUN Fails -> TURN Relay Used)
        Browser->>TURN: STUN: TURN Allocate Request (RFC 8656)
        TURN-->>Browser: 401 Unauthorized (Realm + Nonce)
        Browser->>TURN: Authenticated Allocate (HMAC MESSAGE-INTEGRITY)
        TURN-->>Browser: 200 OK (Relayed Address: 127.0.0.1:49152)
        Browser->>TURN: Sends Media via Relay
        TURN->>Server: Relays UDP RTP packets (:50000)
        Server->>TURN: Echoes RTP back to Relay
        TURN->>Browser: Relays RTP back to Browser
    end

    loop Continuous Audio Echo (Every 20ms)
        Browser->>Server: UDP: RTP Opus Audio Packet
        Note over Server: Jitter Buffer Reorders & Smooths (Challenge 3)
        Server->>Browser: UDP: Echoed RTP Packet
        Browser->>Browser: Audio plays through headphones
    end
```

---

## 2. Why STUN Fails: The Need for TURN (RFC 8656)

### NAT Types Breakdown
1. **Full-Cone NAT (1-to-1)**:
   Once an internal port sends a packet out, *any* external host can send packets back to that mapped public port. **STUN works perfectly here.**
2. **Address-Restricted & Port-Restricted Cone NAT**:
   Inbound packets are only accepted if the internal host previously sent a packet to that remote IP/port. Direct STUN hole punching still works because both peers send packets to each other simultaneously.
3. **Symmetric NAT (Common on 4G/5G mobile networks, corporate Wi-Fi, CGNAT)**:
   - The NAT maps a **different external port** for every distinct remote destination.
   - The port mapped when contacting the STUN server ($P_{stun}$) is completely different from the port assigned when sending to the Media Server ($P_{media}$).
   - Inbound packets from the Media Server to $P_{stun}$ are dropped by the firewall.
   - **STUN hole punching fails 100% of the time.**

### How TURN Solves It
TURN (Traversal Using Relays around NAT, RFC 8656) allocates an address on a public relay server with open ports:
1. **Allocate Request** (`0x0003`): Client asks TURN server for a relayed port.
2. **401 Challenge**: Server replies with `NONCE` and `REALM`.
3. **Authenticated Request**: Client hashes `MD5(username:realm:password)` and attaches a `MESSAGE-INTEGRITY` (HMAC-SHA1) attribute.
4. **Relayed Candidate**: Server returns `XOR-RELAYED-ADDRESS` (e.g. `relay_ip:49152`).
5. **Media Flow**: All packets are forwarded through the relay, bypassing local firewall restrictions.

---

## 3. Included Components

### A. The Signaling Gateway ([`signaling_gateway.py`](file:///Users/shreyanshgupta/learning/voice_oss/stage-01/challenge-04-webrtc-echo-server/signaling_gateway.py))
An async dual **HTTP + RFC 6455 WebSocket** signaling server on port `8000` (HTTP boilerplate provided; WebSocket protocol & room routing are skeleton TODOs for you to build):
- `GET /` — Serves [`echo_test.html`](file:///Users/shreyanshgupta/learning/voice_oss/stage-01/challenge-04-webrtc-echo-server/echo_test.html) (Phone ↔ Tablet WebSocket P2P mode + Echo mode).
- `GET /ws` — WebSocket upgrade endpoint for live room-based `join`, `offer`, `answer`, and `ice-candidate` signaling between Phone and Tablet.
- `POST /offer` — Receives browser SDP offer JSON, negotiates through your `WebRTCAudioEchoServer`, and returns the SDP answer.
- Full CORS support enabled for external client connections.

### B. TURN Client & Protocol Reference ([`turn_client_example.py`](file:///Users/shreyanshgupta/learning/voice_oss/stage-01/challenge-04-webrtc-echo-server/turn_client_example.py))
A complete Python implementation of RFC 8656:
- Demonstrates STUN binary packing, HMAC `MESSAGE-INTEGRITY`, and `XOR-RELAYED-ADDRESS` decoding.
- Can connect to your local Coturn server and perform a live allocation handshake:
  ```bash
  python3 stage-01/challenge-04-webrtc-echo-server/turn_client_example.py
  ```

### C. Local Coturn TURN Server in Docker ([`compose.yml`](file:///Users/shreyanshgupta/learning/voice_oss/compose.yml))
We added Coturn to your Docker Compose setup:
```bash
docker compose up -d coturn
```
- Listening port: `3478` (STUN & TURN)
- Username: `voice_user`
- Password: `voice_password`
- Realm: `voice.local`

### D. Interactive Browser Test UI ([`echo_test.html`](file:///Users/shreyanshgupta/learning/voice_oss/stage-01/challenge-04-webrtc-echo-server/echo_test.html))
- Configure STUN and TURN URLs and credentials.
- **Force TURN Relay Only (`iceTransportPolicy: "relay"`)**: A checkbox that forces the browser to bypass STUN and test the TURN relay path directly.

---

## 4. Task

### Part A: WebSocket Signaling Gateway ([`signaling_gateway.py`](file:///Users/shreyanshgupta/learning/voice_oss/stage-01/challenge-04-webrtc-echo-server/signaling_gateway.py))
Implement the core RFC 6455 WebSocket handshake, framing, and room signaling relay:
1. `compute_ws_accept_key(sec_websocket_key: str) -> str`: Compute SHA-1 + Base64 `Sec-WebSocket-Accept` key.
2. `encode_ws_frame(payload: bytes, opcode: int = OP_TEXT) -> bytes`: Pack server-to-client WebSocket frames (including 16-bit/64-bit extended lengths for large SDPs).
3. `_read_single_ws_frame(reader)`: Read and XOR-unmask incoming masked WebSocket frames from browsers.
4. `SignalingGateway._register_peer(...)`: Add a peer to a room, return existing peers (`joined`), and notify others (`peer-joined`).
5. `SignalingGateway._relay_signal(...)`: Route `offer`, `answer`, `ice-candidate`, and `bye` messages between peers in the same room.

### Part B: WebRTC Echo Media Server ([`webrtc_echo_server.py`](file:///Users/shreyanshgupta/learning/voice_oss/stage-01/challenge-04-webrtc-echo-server/webrtc_echo_server.py))
1. `handle_signaling_offer(offer_sdp: str) -> str`: Use `negotiate_sdp_answer` to produce the answer with the server's UDP port.
2. `create_stun_success_response(transaction_id: bytes, client_ip: str, client_port: int) -> bytes`: Build the 20-byte STUN header + `XOR-MAPPED-ADDRESS` attribute.
3. `handle_rtp_frame(raw_packet: bytes, arrival_ts: int) -> Optional[bytes]`: Ingest incoming RTP into `AdaptiveJitterBuffer` and return the ready-to-play packet packed for echo.

---

## 5. Validation Commands

Run all tests:
```bash
python3 stage-01/challenge-04-webrtc-echo-server/test_echo_server.py
```

Run the live server:
```bash
python3 stage-01/challenge-04-webrtc-echo-server/webrtc_echo_server.py
```
Then open `http://localhost:8000` in your browser!
