# Challenge 01: SDP Offer/Answer & Codec Negotiation Parser

## Learning Objective
Understand how WebRTC endpoints negotiate media capabilities out-of-band using the Session Description Protocol (SDP, RFC 8866). You will build a parser and negotiator that filters incoming codecs and constructs a valid WebRTC SDP answer.

## Background & Context
In WebRTC, when Alice calls Bob:
1. Alice generates an **SDP Offer** listing all tracks (audio, video) and codecs she can decode/encode (e.g., Opus, PCMU, VP8).
2. The Voice Agent (Bob) receives the offer. Because this is a voice-only agent, Bob must:
   - Accept the audio media section (`m=audio`).
   - Match Alice's codecs against the agent's supported codecs (e.g., preferring Opus `48000/2`).
   - Filter Alice's format list (`fmt list`) to keep only agreed-upon payload types.
   - Reject any video media section (`m=video`) by setting its port to `0`.
   - Maintain section order and session-level attributes (`a=group:BUNDLE`, `a=fingerprint:...`).

This directly corresponds to your notes in `02_signalling.md` on SDP structure and `m=audio 9 UDP/TLS/RTP/SAVPF 111`.

## Task
Open [`sdp_negotiator.py`](file:///Users/shreyanshgupta/learning/voice_oss/stage-01/challenge-01-sdp-negotiator/sdp_negotiator.py) and implement:
1. `parse_sdp(sdp_text: str) -> SDPSession`: Parse lines into session attributes and media sections.
2. `negotiate_sdp_answer(offer_sdp: str, supported_audio_codecs: list[str], allow_video: bool = False) -> str`: Generate a valid SDP answer conforming to RFC 8866.

## Files to Edit
- [`sdp_negotiator.py`](file:///Users/shreyanshgupta/learning/voice_oss/stage-01/challenge-01-sdp-negotiator/sdp_negotiator.py)

## Validation Command
```bash
python3 -m unittest stage-01/challenge-01-sdp-negotiator/test_sdp_negotiator.py
```
*(Or inside the container / virtualenv: `pytest stage-01/challenge-01-sdp-negotiator`)*

## Passing Criteria
- All 4 tests in `test_sdp_negotiator.py` pass.
- Audio section in the answer retains only codecs in `supported_audio_codecs` (case-insensitive).
- Unsupported sections (like video when `allow_video=False`) have their port set to `0`.
- Session attributes (`v=`, `o=`, `s=`, `t=`, `a=group:BUNDLE`, `a=fingerprint`) are preserved or correctly populated.

## Hint Ladder
- **Hint 1 (SDP Structure)**: Lines before the first `m=` are session-level. Every line starting with `m=` begins a new media section that owns all subsequent `a=` lines until the next `m=` line.
- **Hint 2 (RTPMAP Attribute)**: `a=rtpmap:<pt> <codec_name>/<clock_rate>[/<channels>]`. For example, `a=rtpmap:111 opus/48000/2` maps payload type 111 to `opus`.
- **Hint 3 (Port 0 Rejection)**: RFC 8866 specifies that setting the port to `0` in a media line (e.g., `m=video 0 UDP/TLS/RTP/SAVPF 96`) signifies that the recipient rejects that media stream.
