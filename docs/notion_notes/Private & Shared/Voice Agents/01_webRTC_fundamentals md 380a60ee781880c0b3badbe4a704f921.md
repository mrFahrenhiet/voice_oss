# 01_webRTC_fundamentals.md

![image.png](01_webRTC_fundamentals%20md/image.png)

- Signaling → SDP Protocol → Exchange IP, Ports, number of media chunks, encoding of media chunks, what type of chunks (audio/video)
    - Goal: establishing if the connection is secure, → Can we trust the other guy (For Voice Agents → Can we trust the user ; For the user → Can I trust this voice agent server?)
    - Uses HTTP or anything else other than WebRtc (Out of band → *Any architecture suitable for sending messages can relay the SDPs between the connecting peers REST, Sockets (COMMON), etc*)

![image.png](01_webRTC_fundamentals%20md/image%201.png)

- Connecting → ICE protocol (NAT Traversal → STUN and TURN Servers)
    - Goal: Establishing a P2P connection.
    - ICE (*Interactive Connectivity Establishment)* Allows 2 agents to connect without a middle server (LK room and Client/Voice worker)
- Securing the transport → DTLS ( Datagram Transport Layer Security → TLS over UDP → cryptograpic encoding for secure transport) and SRTP (Secure Realtime transport protocol)
    - Goal: Make the communication secure (Prevent man in the middle attacks → Data encryption)
    - DTLS handshake over the connection established by ICE
    - SRTP session init
- Communication → RTCP (Real time connection) and SCTP (Stream Control Transmission Protocol)→ (SCTP → Dev can turn off reliable and in-order delivery if low latency is needed → This just ensures that each message comes in order → IMP for voice agents)
    - Goal: Main work done in last step this is just how agents communicate
    - *RTP is that it gives flexibility to the developer, allowing them to handle latency, packet loss, and congestion as they please.*