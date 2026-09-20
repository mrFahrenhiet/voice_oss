import sys
import unittest
from pathlib import Path

# Add current challenge directory to path for imports
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sdp_negotiator import parse_sdp, negotiate_sdp_answer

SAMPLE_OFFER = """v=0
o=- 123456789 2 IN IP4 127.0.0.1
s=-
t=0 0
a=group:BUNDLE 0 1
a=fingerprint:sha-256 0F:74:28:B2:67:8A:2D:33:0B:44:B2:76:EE:E3:69:BE:88:CF:DE:BC:67:9A:88:51:77:24:D6:03:DC:03:EE:01
m=audio 9 UDP/TLS/RTP/SAVPF 111 0 8
a=mid:0
a=rtpmap:111 opus/48000/2
a=rtpmap:0 PCMU/8000
a=rtpmap:8 PCMA/8000
a=sendrecv
m=video 9 UDP/TLS/RTP/SAVPF 96
a=mid:1
a=rtpmap:96 VP8/90000
a=sendrecv
"""


class TestSDPNegotiator(unittest.TestCase):
    def test_parse_sdp_structure(self):
        session = parse_sdp(SAMPLE_OFFER)
        self.assertEqual(len(session.media_sections), 2)
        
        audio = session.media_sections[0]
        self.assertEqual(audio.media_type, "audio")
        self.assertEqual(audio.port, 9)
        self.assertEqual(audio.protocol, "UDP/TLS/RTP/SAVPF")
        self.assertEqual(audio.formats, ["111", "0", "8"])
        
        video = session.media_sections[1]
        self.assertEqual(video.media_type, "video")
        self.assertEqual(video.formats, ["96"])

    def test_codec_filtering_opus_only(self):
        answer = negotiate_sdp_answer(SAMPLE_OFFER, supported_audio_codecs=["opus"], allow_video=False)
        answer_session = parse_sdp(answer)
        
        audio = answer_session.media_sections[0]
        self.assertEqual(audio.formats, ["111"])
        
        # Ensure PCMU (0) and PCMA (8) rtpmap lines are removed
        rtpmaps = [attr for attr in audio.attributes if attr.startswith("rtpmap:")]
        self.assertEqual(len(rtpmaps), 1)
        self.assertIn("111 opus/48000/2", rtpmaps[0])

    def test_reject_video_section_when_audio_only(self):
        answer = negotiate_sdp_answer(SAMPLE_OFFER, supported_audio_codecs=["opus"], allow_video=False)
        answer_session = parse_sdp(answer)

        
        self.assertEqual(len(answer_session.media_sections), 2)
        video = answer_session.media_sections[1]
        self.assertEqual(video.media_type, "video")
        self.assertEqual(video.port, 0, "Rejected media section port must be set to 0 per RFC 8866")

    def test_preserve_session_attributes(self):
        answer = negotiate_sdp_answer(SAMPLE_OFFER, supported_audio_codecs=["opus"], allow_video=False)
        self.assertIn("a=fingerprint:sha-256", answer)
        self.assertIn("v=0", answer)


if __name__ == "__main__":
    unittest.main()
