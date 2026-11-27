# Mobile Phone & Cross-Network WebRTC Setup Guide

This guide explains how to connect to your WebRTC Audio Echo Server from a **mobile phone (iOS/Android)**, both on the **same Wi-Fi** and across **different networks (5G/LTE or remote Wi-Fi)**.

---

## The 3 Technical Challenges of Mobile WebRTC

| Challenge | Why it happens | The Solution |
| :--- | :--- | :--- |
| **1. HTTPS Requirement** | Mobile Safari and Chrome **strictly block microphone access** (`getUserMedia`) on plain `http://` unless the origin is `localhost`. | Expose signaling over HTTPS via a free Cloudflare Tunnel (`cloudflared`) or SSL. |
| **2. Signaling Reachability** | A phone on 5G cannot route packets to private LAN IPs like `192.168.x.x`. | Public HTTPS signaling URL via Cloudflare Tunnel or Fly.io. |
| **3. Symmetric NAT (CGNAT)** | Cellular mobile carriers use **Symmetric NAT**. The external port opened for STUN is different from the media port, so incoming direct UDP packets from your home server are blocked. | Media must be relayed through a public **TURN Server** (RFC 8656). |

---

## Quickstart: Phone ↔ Tablet WebSocket SDP Exchange (via Mac Server)

To watch live **WebSocket SDP Offer/Answer + Trickle ICE** between your **Phone** and **Tablet**:

1. **Start the WebSocket Signaling Server on your Mac**:
   ```bash
   python3 stage-01/challenge-04-webrtc-echo-server/signaling_gateway.py
   ```
   *(If running inside Docker, port `8000` is already forwarded to `localhost:8000` on your Mac.)*

2. **Expose HTTPS + WSS (`cloudflared`)** *(recommended so iPhone/iPad/Android grant mic permissions cleanly)*:
   ```bash
   brew install cloudflared   # if not installed
   cloudflared tunnel --url http://localhost:8000
   ```
   Copy the generated `https://xxxx.trycloudflare.com` URL.

3. **Connect Both Devices**:
   - Open `https://xxxx.trycloudflare.com` on your **Phone** (on Wi-Fi or 5G) and on your **Tablet** (on Wi-Fi).
   - Notice the WebSocket URL auto-fills as `wss://xxxx.trycloudflare.com/ws`.
   - If Phone is on **5G/Cellular** and Tablet is on **Wi-Fi**, click **"Preset: 5G / Diff Networks (Free OpenRelay TURN)"** on both devices.
   - Tap **Connect & Join Room** on both devices (keep Room Name = `voice-room-1`).
   - Tap **📞 Call Peer** on one device! Watch **Section 3 (Live SDP Inspector)** and **Section 4 (Wire Log)** as the `offer`, `answer`, and `ice-candidate` frames flow over WebSockets through your Mac, and verify `HOST` (same Wi-Fi) vs `SRFLX` (STUN) vs `RELAY` (TURN) in **Selected Candidate**.

---

## Scenario A: Mobile Phone on the SAME Wi-Fi

If both your Mac and your phone are connected to the same home/office Wi-Fi router:

1. **Start the WebRTC Echo Server on your Mac**:
   ```bash
   python3 stage-01/challenge-04-webrtc-echo-server/webrtc_echo_server.py
   ```
   The server automatically detects and displays your LAN IP (e.g. `192.168.49.70`):
   ```text
   🚀 WebRTC Audio Echo Server & Signaling Gateway Started!
      - Local:            http://localhost:8000
      - Same Wi-Fi (LAN): http://192.168.49.70:8000
      - UDP Media Port:   0.0.0.0:50000 (Advertised: 192.168.49.70)
   ```

2. **Handle the Mobile Browser HTTPS Restriction**:
   Because mobile browsers block mic access on `http://192.168.x.x`, the quickest way is to launch a free Cloudflare tunnel (Scenario B) **OR** in Chrome on Android go to `chrome://flags/#unsafely-treat-insecure-origin-as-secure` and add `http://192.168.49.70:8000`.

---

## Scenario B: Mobile Phone on a DIFFERENT Network (5G / Cellular / Remote) — *Recommended*

This setup allows you to test from anywhere in the world with **zero deployment costs** and **no cloud accounts needed**.

### Step 1: Expose Signaling via Free Cloudflare Tunnel
Cloudflare provides free, instant public HTTPS tunnels without requiring an account or credit card:

```bash
# 1. Install cloudflared (if not already installed)
brew install cloudflared

# 2. Start the tunnel pointing to your signaling gateway
cloudflared tunnel --url http://localhost:8000
```

Cloudflare will output a public URL such as:
```text
https://brave-panda-xxxx.trycloudflare.com
```
Because this URL is valid HTTPS with a trusted public SSL certificate, **mobile Safari (iOS) and Chrome (Android) will permit microphone access immediately**.

### Step 2: Configure Free Public TURN Relay for 5G Audio
On 5G/LTE, direct UDP is blocked by cellular carrier firewalls. You need a public TURN server with a public IPv4 address to relay media between the phone and your Mac.

You can use the free public TURN tier from **Metered.ca / OpenRelay** (50GB free per month):
1. Open the tunnel URL on your phone: `https://brave-panda-xxxx.trycloudflare.com`
2. In Section 1 of the page, configure the TURN server:
   - **STUN URL**: `stun:openrelay.metered.ca:80`
   - **TURN URL**: `turn:openrelay.metered.ca:80` (or port `443` to bypass strict firewalls)
   - **Username**: `openrelayproject`
   - **Password**: `openrelayproject`
   - Check **"Force TURN Relay Only (`iceTransportPolicy: relay`)"**.
3. Tap **Start Audio Echo**, grant microphone access, and speak.
4. Your voice travels:
   $$\text{Phone (5G)} \xrightarrow{\text{UDP/Opus}} \text{Public TURN Relay} \xrightarrow{\text{UDP}} \text{Your Mac Echo Server} \xrightarrow{\text{Echo}} \text{Phone}$$

---

## Scenario C: Full Public Cloud Deployment on Fly.io (Free Tier)

If you prefer to deploy the entire server (Signaling + UDP Media) to a public cloud rather than running it locally on your Mac:

Fly.io is one of the few platforms that provides **native raw UDP routing** and **free public IPv4/IPv6** on their free tier.

We have included a pre-configured [`fly.toml`](file:///Users/shreyanshgupta/learning/voice_oss/stage-01/challenge-04-webrtc-echo-server/fly.toml):

1. **Install Flyctl**:
   ```bash
   brew install flyctl
   ```
2. **Authenticate & Launch**:
   ```bash
   cd stage-01/challenge-04-webrtc-echo-server
   fly launch --no-deploy
   ```
3. **Allocate Public IP & Deploy**:
   ```bash
   fly ips allocate-v4
   fly deploy
   ```

Your server will be globally accessible at:
- Signaling & Web UI: `https://voice-webrtc-echo-server.fly.dev` (with auto-managed SSL).
- WebRTC Media: UDP port `50000` routed directly to your container.

---

## Summary Checklist

| What you want to test | Signaling Endpoint | Media Route | Requirements |
| :--- | :--- | :--- | :--- |
| **Local Mac only** | `http://localhost:8000` | Direct local UDP (`127.0.0.1:50000`) | None |
| **Phone on same Wi-Fi** | Cloudflare tunnel or LAN IP | Direct LAN UDP (`192.168.49.70:50000`) | None |
| **Phone on 5G / Remote** | Cloudflare tunnel URL | Public TURN relay (`openrelay.metered.ca`) | Free TURN credentials |
| **Permanent Cloud Server** | `https://*.fly.dev` | Direct public UDP (`*.fly.dev:50000`) | Fly.io Free Tier |
