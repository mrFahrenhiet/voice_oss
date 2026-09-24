from __future__ import annotations

import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger("SignalingGateway")


class SignalingHTTPHandler(BaseHTTPRequestHandler):
    """
    HTTP Signaling Handler:
    - GET /: Serves echo_test.html for interactive testing.
    - GET /health: Healthcheck endpoint.
    - POST /offer: Receives browser SDP offer, returns negotiated SDP answer.
    - OPTIONS *: CORS preflight handling.
    """
    server_instance: Any = None
    html_content: str = ""

    def _set_headers(self, status: int = 200, content_type: str = "application/json"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_OPTIONS(self):
        self._set_headers(204)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            html_path = Path(__file__).resolve().parent / "echo_test.html"
            if html_path.exists():
                content = html_path.read_text(encoding="utf-8")
                self._set_headers(200, "text/html; charset=utf-8")
                self.wfile.write(content.encode("utf-8"))
            else:
                self._set_headers(404, "text/plain")
                self.wfile.write(b"echo_test.html not found")
        elif self.path == "/health":
            self._set_headers(200)
            self.wfile.write(json.dumps({"status": "ok", "service": "webrtc-signaling"}).encode("utf-8"))
        else:
            self._set_headers(404)
            self.wfile.write(json.dumps({"error": "Not Found"}).encode("utf-8"))

    def do_POST(self):
        if self.path == "/offer":
            try:
                content_length = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(content_length).decode("utf-8")
                payload = json.loads(body)
                offer_sdp = payload.get("sdp", "")

                if not offer_sdp:
                    self._set_headers(400)
                    self.wfile.write(json.dumps({"error": "Missing 'sdp' in offer payload"}).encode("utf-8"))
                    return

                # Delegate SDP negotiation to the WebRTCAudioEchoServer
                if self.server_instance:
                    answer_sdp = self.server_instance.handle_signaling_offer(offer_sdp)
                else:
                    self._set_headers(500)
                    self.wfile.write(json.dumps({"error": "Server instance not bound"}).encode("utf-8"))
                    return

                response_data = {
                    "type": "answer",
                    "sdp": answer_sdp,
                }
                self._set_headers(200)
                self.wfile.write(json.dumps(response_data).encode("utf-8"))
            except Exception as exc:
                logger.exception("Error processing SDP offer: %s", exc)
                self._set_headers(500)
                self.wfile.write(json.dumps({"error": str(exc)}).encode("utf-8"))
        else:
            self._set_headers(404)
            self.wfile.write(json.dumps({"error": "Endpoint not found"}).encode("utf-8"))

    def log_message(self, format: str, *args: Any):
        # Override to keep terminal output clean during testing
        pass


class SignalingGateway:
    def __init__(self, echo_server: Any, host: str = "0.0.0.0", port: int = 8000):
        self.echo_server = echo_server
        self.host = host
        self.port = port
        self._httpd: Optional[HTTPServer] = None
        self._thread: Optional[threading.Thread] = None

    def start(self, block: bool = False):
        handler = SignalingHTTPHandler
        handler.server_instance = self.echo_server

        self._httpd = HTTPServer((self.host, self.port), handler)
        print(f"[SignalingGateway] HTTP Signaling listening at http://{self.host}:{self.port}")

        if block:
            try:
                self._httpd.serve_forever()
            except KeyboardInterrupt:
                self.stop()
        else:
            self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
            self._thread.start()

    def stop(self):
        if self._httpd:
            self._httpd.shutdown()
            self._httpd.server_close()
            print("[SignalingGateway] Server stopped.")


if __name__ == "__main__":
    # Test stub
    class MockEchoServer:
        def handle_signaling_offer(self, sdp: str) -> str:
            return "v=0\r\nm=audio 50000 UDP/TLS/RTP/SAVPF 111\r\na=rtpmap:111 opus/48000/2\r\n"

    server = SignalingGateway(MockEchoServer(), port=8000)
    server.start(block=True)
