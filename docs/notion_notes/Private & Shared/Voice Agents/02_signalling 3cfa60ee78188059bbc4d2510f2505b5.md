# 02_signalling

- Signalling is done so that 2 connecting agents can know about each other
    - What media is acceptable to both
    - What ports are available etc
- Uses SDP (Session Description Protocol) → Which is just a text file transported to agent using another protocol [HTTPS, Sockets, etc] Sockets are most popular

## SDP (Session Description Protocol)

- Text file (ini) one-letter keys
- Format:
    
    ```jsx
    key=value/n
    ```
    
- Structure

```jsx
  v=0                 ← session-level lines
  o=- ...                (apply to everything)
  s=-
  t=0 0
  a=group:BUNDLE 0 1
  a=fingerprint:sha-256 0F:74:...
  m=audio 9 ...       ← media section 0 starts here
  a=mid:0                every a= line until the next m=
  a=rtpmap:111 opus/48000/2     belongs to THIS section
  a=sendrecv
  m=video 9 ...       ← media section 1 starts here
  a=mid:1
  a=rtpmap:96 VP8/90000
  a=sendrecv
```

- 1 session N media sections → each for each track
    - each section starts with m=…. and follows up with various a=…
    - *m is the media key and a is the attribute key*
- `m=audio 9 UDP/TLS/RTP/SAVPF 111`  What does it mean?
    - `m=<media> <port> <proto> <fmt list>`
    - `media` - kind of media [Video, audio, text etc]
    - `port` - No ops in webrtc we can ignore it, in webrtc ports comes from ICE candidate [Connectivity]
    - `proto`  - `UDP/TLS/RTP/SAVPF` - *RPT secured by DTLS over UDP* This is what makes it WebRTC rather than plain SIP.
    - `fmt list`  a payload type number, not a codec. The list can be 111 63 9 0 8 = "I support these five, in preference order.” These number can be [0, 127] `a=rtpmap:111 opus/48000/2`  binds 111 to the opus/48000/2 codec. So when a packet arrives its 7-bit PT field says 111, and the receiver consults the SDP to learn "111 means Opus, 48kHz, 2 channels." SDP acts like a decoder ring for the RTP packets/
- Offer / Answer
    - Its an exchange between offerer and answerer [Caller and receiver]
    
    ```
                               signaling server
    Alice                                                          Bob
        |  createOffer()                                             |
        |  setLocalDescription(offer)                                |
        |------------- SDP offer (your text, any channel) ---------->|
        |                                        setRemoteDescription(offer)
        |                                        createAnswer()
        |                                        setLocalDescription(answer)
        |<------------ SDP answer -----------------------------------|
        setRemoteDescription(answer)
    ```
    
    - Alice offers → All media channels available, all codecs supported etc
    - Bob answers → Filtered from SDP offer [Filtered copy] → Essentially telling Alice that “out of what you can do I can only support the following tracks and codecs”. If Bob doesn't support VP8 he removes PT 96 from the format list. If he won't accept video at all, he sets that section's port to 0 (rejected). But Bob cant delete the whole section because ordering is important