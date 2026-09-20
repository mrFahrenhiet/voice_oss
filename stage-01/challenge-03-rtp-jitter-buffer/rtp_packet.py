from __future__ import annotations

import struct
from dataclasses import dataclass


@dataclass
class RTPPacket:
    version: int              # 2 bits (must be 2 for WebRTC)
    padding: bool             # 1 bit
    extension: bool           # 1 bit
    csrc_count: int           # 4 bits
    marker: bool              # 1 bit
    payload_type: int         # 7 bits (e.g. 111 for Opus)
    sequence_number: int      # 16 bits (0 - 65535)
    timestamp: int            # 32 bits
    ssrc: int                 # 32 bits (synchronization source identifier)
    payload: bytes            # Encoded audio frame (Opus)

    @classmethod
    def unpack(cls, raw_bytes: bytes) -> RTPPacket:
        """
        Parse raw bytes into an RTPPacket per RFC 3550.
        Header is at least 12 bytes.
        """
        # TODO: Implement this function.
        raise NotImplementedError("Implement RTPPacket.unpack")

    def pack(self) -> bytes:
        """
        Serialize this RTPPacket into RFC 3550 wire format.
        """
        # TODO: Implement this function.
        raise NotImplementedError("Implement RTPPacket.pack")
