from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import socket
import struct
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.parse import parse_qs, urlparse

logger = logging.getLogger("SignalingGateway")

WS_MAGIC_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"

# RFC 6455 Opcodes
OP_CONTINUATION = 0x0
OP_TEXT = 0x1
OP_BINARY = 0x2
OP_CLOSE = 0x8
OP_PING = 0x9
OP_PONG = 0xA


def get_local_ip() -> str:
    """Detect Mac/host LAN IP address for same-Wi-Fi multi-device testing."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        sock.close()


def compute_ws_accept_key(sec_websocket_key: str) -> str:
    """
    TODO (WebSocket Handshake - RFC 6455 Section 4.2.2):
    Compute the `Sec-WebSocket-Accept` response header value:
    1. Strip whitespace from `sec_websocket_key` and concatenate `WS_MAGIC_GUID`.
    2. Compute the SHA-1 digest (bytes) of that UTF-8/ASCII string.
    3. Return the Base64-encoded ASCII string of the digest.
    """
    # TODO: Implement this function.
    raise NotImplementedError("Implement compute_ws_accept_key")


def encode_ws_frame(payload: bytes, opcode: int = OP_TEXT) -> bytes:
    """
    TODO (WebSocket Framing - RFC 6455 Section 5.2):
    Pack a server-to-client WebSocket frame (always unmasked, FIN=1):
    - Byte 0: `0x80 | (opcode & 0x0F)` (FIN bit + opcode)
    - Payload length encoding (server frames have MASK bit = 0):
      - If len(payload) < 126: 1 byte (`len(payload)`)
      - If 126 <= len(payload) <= 65535: byte `126` + 2-byte unsigned big-endian (`!H`)
      - Else: byte `127` + 8-byte unsigned big-endian (`!Q`)
    - Followed by `payload` bytes.
    """
    # TODO: Implement this function.
    raise NotImplementedError("Implement encode_ws_frame")


async def _read_single_ws_frame(reader: asyncio.StreamReader) -> Tuple[bool, int, bytes]:
    """
    TODO (WebSocket Frame Reader - RFC 6455 Section 5.2):
    Read and unmask one WebSocket frame from `reader`:
    1. Read 2 header bytes (`b1, b2 = await reader.readexactly(2)`).
       - `fin = bool(b1 & 0x80)`
       - `opcode = b1 & 0x0F`
       - `masked = bool(b2 & 0x80)`
       - `length = b2 & 0x7F`
    2. If `length == 126`: unpack 2-byte big-endian (`!H`) length via `await reader.readexactly(2)`.
       If `length == 127`: unpack 8-byte big-endian (`!Q`) length via `await reader.readexactly(8)`.
    3. If `masked`: read 4-byte `mask_key = await reader.readexactly(4)`.
    4. Read `payload = await reader.readexactly(length)` (or `b""` if length == 0).
    5. If `masked` and `payload`: unmask by XORing `payload[i] ^ mask_key[i & 3]`.
    6. Return `(fin, opcode, payload)`.
    """
    # TODO: Implement this function.
    raise NotImplementedError("Implement _read_single_ws_frame")


async def read_ws_message(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    write_lock: asyncio.Lock,
) -> Optional[Tuple[int, bytes]]:
    """
    Boilerplate: Assemble fragmented WebSocket frames and handle control frames (Ping/Pong/Close).
    Returns None when the connection closes.
    """
    fragments = bytearray()
    message_opcode: Optional[int] = None

    while True:
        try:
            fin, opcode, payload = await _read_single_ws_frame(reader)
        except (asyncio.IncompleteReadError, ConnectionResetError, BrokenPipeError, EOFError):
            return None

        if opcode == OP_CLOSE:
            async with write_lock:
                try:
                    writer.write(encode_ws_frame(payload[:2], opcode=OP_CLOSE))
                    await writer.drain()
                except Exception:
                    pass
            return None

        if opcode == OP_PING:
            async with write_lock:
                try:
                    writer.write(encode_ws_frame(payload, opcode=OP_PONG))
                    await writer.drain()
                except Exception:
                    return None
            continue

        if opcode == OP_PONG:
            continue

        if opcode in (OP_TEXT, OP_BINARY):
            message_opcode = opcode
            fragments.extend(payload)
        elif opcode == OP_CONTINUATION:
            fragments.extend(payload)

        if fin:
            return (message_opcode or OP_TEXT, bytes(fragments))


@dataclass
class RoomPeer:
    peer_id: str
    device: str
    room: str
    writer: asyncio.StreamWriter
    write_lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    async def send_json(self, payload: Dict[str, Any]) -> None:
        raw = json.dumps(payload).encode("utf-8")
        frame = encode_ws_frame(raw, opcode=OP_TEXT)
        async with self.write_lock:
            self.writer.write(frame)
            await self.writer.drain()


class SignalingGateway:
    """
    Dual HTTP + RFC 6455 WebSocket Signaling Gateway on a single port (default :8000).

    - HTTP (Boilerplate provided):
      - GET  /         -> Serves echo_test.html (supports P2P WebSocket Room mode & Echo Server mode)
      - GET  /health   -> JSON health & active room count
      - POST /offer    -> Client <-> Python WebRTCAudioEchoServer SDP negotiation
      - OPTIONS *      -> CORS preflight

    - WebSocket (GET /ws - Skeleton TODOs for you to implement):
      - Bi-directional JSON signaling relay for Phone <-> Tablet in a room:
        join -> joined / peer-joined -> offer -> answer -> ice-candidate (Trickle ICE) -> peer-left
    """

    def __init__(self, echo_server: Any = None, host: str = "0.0.0.0", port: int = 8000):
        self.echo_server = echo_server
        self.host = host
        self.port = port
        self._rooms: Dict[str, Dict[str, RoomPeer]] = {}
        self._rooms_lock: Optional[asyncio.Lock] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._server: Optional[asyncio.AbstractServer] = None
        self._thread: Optional[threading.Thread] = None
        self._ready_event = threading.Event()
        self._start_error: Optional[BaseException] = None

    async def _send_http_response(
        self,
        writer: asyncio.StreamWriter,
        status: int,
        reason: str,
        content_type: str,
        body: bytes,
    ) -> None:
        headers = (
            f"HTTP/1.1 {status} {reason}\r\n"
            f"Content-Type: {content_type}\r\n"
            f"Content-Length: {len(body)}\r\n"
            "Access-Control-Allow-Origin: *\r\n"
            "Access-Control-Allow-Methods: GET, POST, OPTIONS\r\n"
            "Access-Control-Allow-Headers: Content-Type\r\n"
            "Connection: close\r\n"
            "\r\n"
        ).encode("utf-8")
        writer.write(headers + body)
        await writer.drain()

    async def _handle_connection(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ) -> None:
        try:
            raw_head = await reader.readuntil(b"\r\n\r\n")
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError, ConnectionResetError, EOFError):
            writer.close()
            return

        head_text = raw_head.decode("iso-8859-1")
        lines = head_text.split("\r\n")
        if not lines or " " not in lines[0]:
            writer.close()
            return

        parts = lines[0].split(" ", 2)
        if len(parts) < 2:
            writer.close()
            return
        method, raw_target = parts[0].upper(), parts[1]

        headers: Dict[str, str] = {}
        for line in lines[1:]:
            if ":" in line:
                k, v = line.split(":", 1)
                headers[k.strip().lower()] = v.strip()

        parsed = urlparse(raw_target)
        path = parsed.path
        query = parse_qs(parsed.query)

        # WebSocket Upgrade check (GET /ws or any path with Upgrade: websocket)
        if method == "GET" and headers.get("upgrade", "").lower() == "websocket":
            ws_key = headers.get("sec-websocket-key")
            if not ws_key:
                await self._send_http_response(writer, 400, "Bad Request", "text/plain", b"Missing Sec-WebSocket-Key")
                writer.close()
                return

            try:
                accept_key = compute_ws_accept_key(ws_key)
            except NotImplementedError as exc:
                await self._send_http_response(writer, 501, "Not Implemented", "text/plain", str(exc).encode("utf-8"))
                writer.close()
                return

            handshake = (
                "HTTP/1.1 101 Switching Protocols\r\n"
                "Upgrade: websocket\r\n"
                "Connection: Upgrade\r\n"
                f"Sec-WebSocket-Accept: {accept_key}\r\n"
                "\r\n"
            ).encode("ascii")
            writer.write(handshake)
            await writer.drain()

            await self._handle_websocket_client(reader, writer, query)
            return

        # Standard HTTP routes
        try:
            if method == "OPTIONS":
                await self._send_http_response(writer, 204, "No Content", "text/plain", b"")
            elif method == "GET" and path in ("/", "/index.html"):
                html_path = Path(__file__).resolve().parent / "echo_test.html"
                if html_path.exists():
                    content = html_path.read_bytes()
                    await self._send_http_response(writer, 200, "OK", "text/html; charset=utf-8", content)
                else:
                    await self._send_http_response(writer, 404, "Not Found", "text/plain", b"echo_test.html not found")
            elif method == "GET" and path == "/health":
                room_counts = {r: len(peers) for r, peers in self._rooms.items()}
                payload = json.dumps(
                    {
                        "status": "ok",
                        "service": "webrtc-signaling",
                        "websocket": True,
                        "rooms": room_counts,
                    }
                ).encode("utf-8")
                await self._send_http_response(writer, 200, "OK", "application/json", payload)
            elif method == "POST" and path == "/offer":
                content_length = int(headers.get("content-length", "0"))
                body_bytes = await reader.readexactly(content_length) if content_length > 0 else b"{}"
                payload = json.loads(body_bytes.decode("utf-8"))
                offer_sdp = payload.get("sdp", "")

                if not offer_sdp:
                    err = json.dumps({"error": "Missing 'sdp' in offer payload"}).encode("utf-8")
                    await self._send_http_response(writer, 400, "Bad Request", "application/json", err)
                    return

                if not self.echo_server:
                    err = json.dumps({"error": "Echo server not bound (use /ws for P2P room signaling)"}).encode("utf-8")
                    await self._send_http_response(writer, 503, "Service Unavailable", "application/json", err)
                    return

                answer_sdp = self.echo_server.handle_signaling_offer(offer_sdp)
                resp = json.dumps({"type": "answer", "sdp": answer_sdp}).encode("utf-8")
                await self._send_http_response(writer, 200, "OK", "application/json", resp)
            else:
                err = json.dumps({"error": "Not Found"}).encode("utf-8")
                await self._send_http_response(writer, 404, "Not Found", "application/json", err)
        except Exception as exc:
            logger.exception("HTTP request error: %s", exc)
            err = json.dumps({"error": str(exc)}).encode("utf-8")
            try:
                await self._send_http_response(writer, 500, "Internal Server Error", "application/json", err)
            except Exception:
                pass
        finally:
            writer.close()

    async def _register_peer(
        self,
        room: str,
        peer_id: str,
        device: str,
        writer: asyncio.StreamWriter,
        write_lock: asyncio.Lock,
    ) -> RoomPeer:
        """
        TODO (WebRTC Room Join Protocol):
        Register a WebSocket peer into `self._rooms[room]` (guarded by `self._rooms_lock`):
        1. Create `peer = RoomPeer(peer_id=peer_id, device=device, room=room, writer=writer, write_lock=write_lock)`.
        2. Collect existing peers already in `self._rooms.setdefault(room, {})`:
           `existing = [{"peerId": p.peer_id, "device": p.device} for pid, p in room_peers.items() if pid != peer_id]`
        3. Store `room_peers[peer_id] = peer` and grab `others` (all other `RoomPeer` objects in the room).
        4. Send `joined` back to the joining `peer`:
           `await peer.send_json({"type": "joined", "room": room, "peerId": peer_id, "peers": existing})`
        5. Notify every existing peer in `others`:
           `await other.send_json({"type": "peer-joined", "room": room, "peerId": peer_id, "device": device})`
        6. Return `peer`.
        """
        # TODO: Implement this method.
        raise NotImplementedError("Implement SignalingGateway._register_peer")

    async def _unregister_peer(self, peer: Optional[RoomPeer]) -> None:
        if not peer or not self._rooms_lock:
            return

        others = []
        async with self._rooms_lock:
            room_peers = self._rooms.get(peer.room)
            if room_peers and room_peers.get(peer.peer_id) is peer:
                del room_peers[peer.peer_id]
                others = list(room_peers.values())
                if not room_peers:
                    del self._rooms[peer.room]

        for other in others:
            try:
                await other.send_json(
                    {
                        "type": "peer-left",
                        "room": peer.room,
                        "peerId": peer.peer_id,
                    }
                )
            except Exception:
                pass

    async def _relay_signal(self, sender: RoomPeer, message: Dict[str, Any]) -> None:
        """
        TODO (SDP Offer/Answer & Trickle ICE Relay):
        Route a signaling message (`offer`, `answer`, `ice-candidate`, or `bye`) from `sender`:
        1. Copy `outbound = dict(message)` and set:
           - `outbound["from"] = sender.peer_id`
           - `outbound["fromDevice"] = sender.device`
           - `outbound["room"] = sender.room`
        2. Under `self._rooms_lock`, inspect `self._rooms.get(sender.room, {})`:
           - If `target_id = message.get("target")` is provided, look up `[room_peers[target_id]]` (if present).
           - Otherwise, select all other peers in the room (`pid != sender.peer_id`).
        3. Call `await recipient.send_json(outbound)` for each selected recipient.
        """
        # TODO: Implement this method.
        raise NotImplementedError("Implement SignalingGateway._relay_signal")

    async def _handle_websocket_client(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        query: Dict[str, list[str]],
    ) -> None:
        write_lock = asyncio.Lock()
        peer: Optional[RoomPeer] = None

        if "room" in query and "peer" in query:
            room_name = query["room"][0] or "voice-room-1"
            peer_id = query["peer"][0]
            device = query.get("device", ["Browser"])[0]
            peer = await self._register_peer(room_name, peer_id, device, writer, write_lock)

        try:
            while True:
                msg = await read_ws_message(reader, writer, write_lock)
                if msg is None:
                    break

                opcode, payload = msg
                if opcode != OP_TEXT:
                    continue

                try:
                    data = json.loads(payload.decode("utf-8"))
                except Exception:
                    continue

                msg_type = data.get("type")

                if msg_type == "ping":
                    async with write_lock:
                        writer.write(encode_ws_frame(json.dumps({"type": "pong"}).encode("utf-8")))
                        await writer.drain()
                    continue

                if msg_type == "join":
                    if peer is not None:
                        await self._unregister_peer(peer)
                    room_name = str(data.get("room") or "voice-room-1").strip()
                    peer_id = str(data.get("peerId") or f"peer-{id(writer) % 10000}").strip()
                    device = str(data.get("device") or "Browser").strip()
                    peer = await self._register_peer(room_name, peer_id, device, writer, write_lock)
                    continue

                if msg_type == "echo-offer":
                    sdp = data.get("sdp", "")
                    if self.echo_server and sdp:
                        try:
                            answer_sdp = self.echo_server.handle_signaling_offer(sdp)
                            reply = {"type": "echo-answer", "sdp": answer_sdp}
                        except Exception as exc:
                            reply = {"type": "error", "message": f"Echo server error: {exc}"}
                    else:
                        reply = {"type": "error", "message": "Echo server not available"}
                    async with write_lock:
                        writer.write(encode_ws_frame(json.dumps(reply).encode("utf-8")))
                        await writer.drain()
                    continue

                if msg_type in ("offer", "answer", "ice-candidate", "bye") and peer is not None:
                    await self._relay_signal(peer, data)
        finally:
            await self._unregister_peer(peer)
            try:
                writer.close()
            except Exception:
                pass

    async def _run_async(self) -> None:
        self._rooms_lock = asyncio.Lock()
        self._server = await asyncio.start_server(self._handle_connection, self.host, self.port)
        self._ready_event.set()
        async with self._server:
            try:
                await self._server.serve_forever()
            except asyncio.CancelledError:
                pass

    def _thread_main(self) -> None:
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        try:
            self._loop.run_until_complete(self._run_async())
        except BaseException as exc:
            self._start_error = exc
            self._ready_event.set()
        finally:
            self._loop.close()

    def start(self, block: bool = False) -> None:
        self._ready_event.clear()
        self._start_error = None
        print(f"[SignalingGateway] HTTP + WebSocket Signaling listening at http://{self.host}:{self.port} (WS: /ws)")

        if block:
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)
            try:
                self._loop.run_until_complete(self._run_async())
            except KeyboardInterrupt:
                self.stop()
            finally:
                if not self._loop.is_closed():
                    self._loop.close()
        else:
            self._thread = threading.Thread(target=self._thread_main, daemon=True)
            self._thread.start()
            self._ready_event.wait(timeout=5.0)
            if self._start_error:
                raise self._start_error

    def stop(self) -> None:
        if self._loop and self._server and not self._loop.is_closed():
            def _shutdown():
                if self._server:
                    self._server.close()
                for task in asyncio.all_tasks(self._loop):
                    task.cancel()

            self._loop.call_soon_threadsafe(_shutdown)
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        print("[SignalingGateway] Server stopped.")


if __name__ == "__main__":
    lan_ip = get_local_ip()
    port = 8000
    print("==========================================================================")
    print("⚡ WebSocket & HTTP WebRTC Signaling Server Started!")
    print(f"   - Local Web UI:     http://localhost:{port}")
    print(f"   - Same Wi-Fi (LAN): http://{lan_ip}:{port}")
    print(f"   - WebSocket URL:    ws://{lan_ip}:{port}/ws")
    print("")
    print("📱 Phone <-> Tablet Real-World SDP Exchange:")
    print("   1. Expose HTTPS + WSS with Cloudflare Tunnel (needed for phone/tablet mic):")
    print(f"      cloudflared tunnel --url http://localhost:{port}")
    print("   2. Open the https://*.trycloudflare.com URL on BOTH Phone and Tablet.")
    print("   3. Tap 'Join Room' on both devices, then tap 'Call Peer' to watch live")
    print("      WebSocket SDP Offer/Answer + Trickle ICE exchange and talk live!")
    print("==========================================================================")

    server = SignalingGateway(echo_server=None, host="0.0.0.0", port=port)
    server.start(block=True)
