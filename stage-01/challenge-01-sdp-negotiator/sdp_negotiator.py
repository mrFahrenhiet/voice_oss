from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class CodecInfo:
    name: str
    payload_type: int
    clock_rate: int
    channels: int = 1


@dataclass
class MediaSection:
    media_type: str                  # "audio", "video", "application"
    port: int                         # e.g., 9, or 0 if rejected
    protocol: str                     # e.g., "UDP/TLS/RTP/SAVPF"
    formats: List[str]                # list of payload type strings, e.g. ["111", "0", "8"]
    attributes: List[str] = field(default_factory=list)

    def get_rtpmap(self, pt: str) -> Optional[CodecInfo]:
        """Extract CodecInfo from attributes for a given payload type."""
        prefix = f"rtpmap:{pt} "
        for attr in self.attributes:
            if attr.startswith(prefix):
                # Format: <name>/<clock_rate>[/<channels>]
                body = attr[len(prefix):]
                parts = body.split("/")
                name = parts[0]
                clock_rate = int(parts[1]) if len(parts) > 1 else 8000
                channels = int(parts[2]) if len(parts) > 2 else 1
                return CodecInfo(
                    name=name,
                    payload_type=int(pt),
                    clock_rate=clock_rate,
                    channels=channels,
                )
        return None


@dataclass
class SDPSession:
    session_lines: List[str] = field(default_factory=list)
    media_sections: List[MediaSection] = field(default_factory=list)


def parse_sdp(sdp_text: str) -> SDPSession:
    """Parse SDP string into session attributes and media sections."""
    sdp_lines = sdp_text.split("\n")
    sdp_session = SDPSession()

    session_line = True

    for i in range(len(sdp_lines)):
        if "m=" in sdp_lines[i]:
            session_line = False
        
        if session_line:
            sdp_session.session_lines.append(sdp_lines[i])
        else:
            if "m=" in sdp_lines[i]:
                media_list = sdp_lines[i].replace("m=", "").split(" ")
                typ, port, protocol, formats = media_list[0], media_list[1], media_list[2], media_list[3:]
                media_section = MediaSection(typ, int(port), protocol, formats, [])
                for j in range(i+1, len(sdp_lines)):
                    if "m=" in sdp_lines[j]:
                        break
                    media_section.attributes.append(sdp_lines[j].replace("a=", ""))
                i = j
                sdp_session.media_sections.append(media_section)
    
    return sdp_session


def negotiate_sdp_answer(
    offer_sdp: str,
    supported_audio_codecs: List[str],
    allow_video: bool = False,
) -> str:
    """
    Generate an RFC 8866 compliant SDP answer for a voice agent.
    
    1. Parse the offer_sdp.
    2. For each media section:
       - If media_type == 'audio':
         - Find codecs in the offer that match supported_audio_codecs (case-insensitive).
         - Keep only matched payload types in the formats list.
         - Retain only corresponding rtpmap attributes and other media attributes.
       - If media_type == 'video':
         - If allow_video is False, reject section: set port to 0.
    3. Construct and return the answer SDP string.
    """
    # TODO: Implement this function.
    offer_sdp_session = parse_sdp(offer_sdp)
    sdp_answer = "\n".join(offer_sdp_session.session_lines)

    answer_media = [offer_media for offer_media in offer_sdp_session.media_sections]
    for answer in answer_media:
        format_codecs = [answer.get_rtpmap(fmt) for fmt in answer.formats]
        supported_codecs = [str(format_codec.payload_type) for format_codec in format_codecs if format_codec.name in supported_audio_codecs]
        sdp_answer += f"\nm={answer.media_type} {answer.port if ((not allow_video and answer.media_type != 'video') or allow_video) else 0} {answer.protocol} {' '.join(set(supported_codecs).intersection(set(answer.formats)))}" 
        for attr in answer.attributes:
            prefix = "rtpmap:"
            if not attr.startswith(prefix):
                sdp_answer += f"\na={attr}"
            else:
                fmt = attr.split(" ")[0].replace(prefix, "").strip()
                if fmt in supported_codecs:
                    codec = answer.get_rtpmap(fmt)
                    sdp_answer += f"\na={prefix}{fmt} {codec.name}/{codec.clock_rate}" + (f"/{codec.channels}" if codec.channels > 1 else "")
    return sdp_answer
