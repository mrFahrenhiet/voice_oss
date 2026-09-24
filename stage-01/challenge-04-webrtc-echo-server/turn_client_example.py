from __future__ import annotations

import hashlib
import hmac
import os
import socket
import struct
import sys
from typing import Dict, Optional, Tuple

"""
RFC 8656 / RFC 5766: Traversal Using Relays around NAT (TURN)
-------------------------------------------------------------
Why STUN is not enough:
In Symmetric NAT (common on cellular 4G/5G, enterprise Wi-Fi, and corporate firewalls),
the NAT mapping creates a new external port for every distinct destination IP/port.
Because the port observed by the STUN server is NOT the port used to talk to the peer,
and the NAT drops incoming packets from unfamiliar IP:port pairs, direct UDP hole punching fails.

TURN solves this by allocating an external relay address on a public server.
Media path: Client <---> TURN Relay <---> WebRTC Agent / Peer.
"""

# STUN / TURN Message Types
STUN_BINDING_REQUEST = 0x0001
STUN_BINDING_RESPONSE = 0x0101
TURN_ALLOCATE_REQUEST = 0x0003
TURN_ALLOCATE_SUCCESS = 0x0103
TURN_ALLOCATE_ERROR = 0x0113
TURN_CREATE_PERMISSION_REQUEST = 0x0008
TURN_CREATE_PERMISSION_SUCCESS = 0x0108

# STUN Magic Cookie (RFC 5389)
STUN_MAGIC_COOKIE = 0x2112A442

# TURN Attributes
ATTR_MAPPED_ADDRESS = 0x0001
ATTR_USERNAME = 0x0006
ATTR_MESSAGE_INTEGRITY = 0x0008
ATTR_ERROR_CODE = 0x0009
ATTR_LIFETIME = 0x000D
ATTR_REALM = 0x0014
ATTR_NONCE = 0x0015
ATTR_XOR_RELAYED_ADDRESS = 0x0016
ATTR_REQUESTED_TRANSPORT = 0x0019
ATTR_XOR_MAPPED_ADDRESS = 0x0020


def build_stun_header(msg_type: int, length: int, transaction_id: bytes) -> bytes:
    """Pack 20-byte STUN header: type (2B), length (2B), magic cookie (4B), transaction id (12B)."""
    return struct.pack("!HHI12s", msg_type, length, STUN_MAGIC_COOKIE, transaction_id)


def compute_turn_key(username: str, realm: str, password: str) -> bytes:
    """
    RFC 5389 Long-Term Credential Mechanism:
    key = MD5(username + ":" + realm + ":" + password)
    """
    raw = f"{username}:{realm}:{password}".encode("utf-8")
    return hashlib.md5(raw).digest()


def parse_attributes(data: bytes, offset: int = 20) -> Dict[int, bytes]:
    """Parse TLV (Type-Length-Value) attributes from STUN/TURN packet."""
    attrs = {}
    idx = offset
    length = len(data)
    while idx + 4 <= length:
        attr_type, attr_len = struct.unpack("!HH", data[idx:idx + 4])
        val_start = idx + 4
        val_end = val_start + attr_len
        attrs[attr_type] = data[val_start:val_end]
        # Pad to 4-byte boundary
        pad = (4 - (attr_len % 4)) % 4
        idx = val_end + pad
    return attrs


def unpack_xor_address(attr_bytes: bytes) -> Tuple[str, int]:
    """Decode XOR-MAPPED-ADDRESS or XOR-RELAYED-ADDRESS attribute."""
    # Attribute format: 1 byte reserved (0x00), 1 byte family (0x01=IPv4), 2 bytes xor-port, 4 bytes xor-ip
    _, family, xor_port, xor_ip = struct.unpack("!BBHI", attr_bytes[:8])
    port = xor_port ^ (STUN_MAGIC_COOKIE >> 16)
    ip_int = xor_ip ^ STUN_MAGIC_COOKIE
    ip_str = socket.inet_ntoa(struct.pack("!I", ip_int))
    return ip_str, port


class TURNRelayClient:
    """
    A lightweight TURN client demonstrating RFC 8656 Allocation.
    Can be tested against local Coturn (docker compose up coturn).
    """
    def __init__(self, turn_host: str, turn_port: int, username: str, password: str, realm: str = "voice.local"):
        self.turn_host = turn_host
        self.turn_port = turn_port
        self.username = username
        self.password = password
        self.realm = realm
        self.relayed_address: Optional[Tuple[str, int]] = None

    def build_allocate_request(
        self,
        transaction_id: bytes,
        nonce: Optional[bytes] = None,
        realm: Optional[str] = None,
    ) -> bytes:
        """
        Build a TURN Allocate Request.
        If nonce and realm are provided, attaches MESSAGE-INTEGRITY authentication.
        """
        # REQUESTED-TRANSPORT attribute (UDP = 17 = 0x11, 3 bytes padding)
        transport_attr = struct.pack("!HHI", ATTR_REQUESTED_TRANSPORT, 4, 0x11000000)
        
        # LIFETIME attribute (600 seconds)
        lifetime_attr = struct.pack("!HHI", ATTR_LIFETIME, 4, 600)
        
        payload = transport_attr + lifetime_attr

        if nonce and realm:
            # USERNAME attribute
            u_bytes = self.username.encode("utf-8")
            u_pad = (4 - (len(u_bytes) % 4)) % 4
            username_attr = struct.pack("!HH", ATTR_USERNAME, len(u_bytes)) + u_bytes + (b"\x00" * u_pad)

            # REALM attribute
            r_bytes = realm.encode("utf-8")
            r_pad = (4 - (len(r_bytes) % 4)) % 4
            realm_attr = struct.pack("!HH", ATTR_REALM, len(r_bytes)) + r_bytes + (b"\x00" * r_pad)

            # NONCE attribute
            n_pad = (4 - (len(nonce) % 4)) % 4
            nonce_attr = struct.pack("!HH", ATTR_NONCE, len(nonce)) + nonce + (b"\x00" * n_pad)

            payload += username_attr + realm_attr + nonce_attr

            # MESSAGE-INTEGRITY placeholder (20 bytes SHA1)
            # Total message length must include the 24-byte MESSAGE-INTEGRITY attribute
            msg_length = len(payload) + 24
            header = build_stun_header(TURN_ALLOCATE_REQUEST, msg_length, transaction_id)

            # Compute HMAC-SHA1 over (header + payload)
            key = compute_turn_key(self.username, realm, self.password)
            integrity = hmac.new(key, header + payload, hashlib.sha1).digest()
            integrity_attr = struct.pack("!HH", ATTR_MESSAGE_INTEGRITY, 20) + integrity

            return header + payload + integrity_attr
        else:
            header = build_stun_header(TURN_ALLOCATE_REQUEST, len(payload), transaction_id)
            return header + payload

    def allocate(self, timeout_sec: float = 2.0) -> Optional[Tuple[str, int]]:
        """
        Execute full 2-step TURN Allocation Handshake:
        1. Send unauthenticated Allocate Request -> Expect 401 Unauthorized with Realm and Nonce.
        2. Send authenticated Allocate Request -> Receive 200 Allocate Success with XOR-RELAYED-ADDRESS.
        """
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(timeout_sec)

        try:
            # --- Step 1: Initial Allocate Request ---
            tx_id_1 = os.urandom(12)
            req_1 = self.build_allocate_request(tx_id_1)
            sock.sendto(req_1, (self.turn_host, self.turn_port))

            resp_1, _ = sock.recvfrom(2048)
            msg_type, msg_len = struct.unpack("!HH", resp_1[:4])
            if msg_type != TURN_ALLOCATE_ERROR:
                print(f"[TURN] Expected 401 challenge, got {hex(msg_type)}")
                return None

            attrs_1 = parse_attributes(resp_1)
            nonce = attrs_1.get(ATTR_NONCE)
            realm_bytes = attrs_1.get(ATTR_REALM)
            realm = realm_bytes.decode("utf-8") if realm_bytes else self.realm

            if not nonce:
                print("[TURN] Missing NONCE in 401 response")
                return None

            # --- Step 2: Authenticated Allocate Request ---
            tx_id_2 = os.urandom(12)
            req_2 = self.build_allocate_request(tx_id_2, nonce=nonce, realm=realm)
            sock.sendto(req_2, (self.turn_host, self.turn_port))

            resp_2, _ = sock.recvfrom(2048)
            msg_type_2, _ = struct.unpack("!HH", resp_2[:4])
            if msg_type_2 != TURN_ALLOCATE_SUCCESS:
                print(f"[TURN] Allocation failed with status {hex(msg_type_2)}")
                return None

            attrs_2 = parse_attributes(resp_2)
            if ATTR_XOR_RELAYED_ADDRESS in attrs_2:
                relay_ip, relay_port = unpack_xor_address(attrs_2[ATTR_XOR_RELAYED_ADDRESS])
                self.relayed_address = (relay_ip, relay_port)
                print(f"[TURN] Successfully allocated Relay Candidate: {relay_ip}:{relay_port}")
                return self.relayed_address

            return None
        except socket.timeout:
            print(f"[TURN] Connection to TURN server {self.turn_host}:{self.turn_port} timed out.")
            return None
        finally:
            sock.close()


if __name__ == "__main__":
    print("Testing TURN Relay Allocation...")
    client = TURNRelayClient(
        turn_host="127.0.0.1",
        turn_port=3478,
        username="voice_user",
        password="voice_password",
        realm="voice.local",
    )
    res = client.allocate()
    if res:
        print(f"Allocated Relay Address: {res[0]}:{res[1]}")
    else:
        print("Note: To run a local TURN server for live testing, run: docker compose up -d coturn")
