# 03_connecting

### How are connections made?
- No server middle man
- Direct P2P conenction
- P2P connection established through ICE protocol (Interactive Connnectivity Establishment)
- ICE protocol tries to find the best way in which 2 ice agents can communicate.
- Each ICE Agent publishes the ways it is reachable, these are known as candidates

### Why we cannot do direct IP to IP connection
We cannot directly send packets from one device to another (on a separate router) (Cannot establish peer to peer connection directly). Why? Because each device has a private IP behind the router's public IP and why is that? a few reasons
- Maths -> IPv4 -> `255**4` & IPv6 -> `255**6` cannot cover every device
- Security -> Router protect your device from malicious data
Therefore, routers have a public IP and each device gets a private IP.

![alt text](image.png)

### NAT (Network Address Translation)
NAT allows you to make the above type of connection possible. how? You basically want to connect from your private IP (your device) to another private IP over the public internet, both you and the other device have different routers, therefore have different public ips, now you cannot directly connect with their private IP, so the first thing you need is to connect to their router [other public IP], this is where the NAT mapping comes in -> a private IP cannot directly connect to another public IP -> it has to be a public IP <-> public IP connection. That means your router connect to the other router. So NAT mapping is a sort of dict or table maintained on your router - which keeps a tab of what device connects to what other public IP, as describe in the image below

![alt text](image-1.png)

```
    [ Local Host A ]  ----(1. sends packet)---->  [ NAT / Router ]  ----(2. forwards)---->  [ Remote Host B ]
    (192.168.1.5:5000)                             (Public IP: 198.51.100.2)                  (203.0.113.10:8000)
           ^                                              |
           |                                              |
           +-------------(4. routed back to A)------------+ <---(3. sends response to)-------+
                                                           (198.51.100.2:62000)
```

So basically here what happens is when your router sends or tries to send a packet to an external public IP your router first assigns that packet a and you a public IP and port (temp) for example, 
`192.168.1.5:5000 <-> 198.51.100.2:62000`

Now the other IP sees your address the public IP and port assigned to you and it may even reply to the packet (example - aknowledgement, etc) and when your router receives the response it uses the mapping to assign and send the response back to you. Below the whole process is described from the above diagram

1. Host A (the sender inside the private network) wants to communicate with an external host (Host B).
2. Because Host A has a private IP (e.g., 192.168.1.5), it cannot receive traffic directly from the public internet.
3. When Host A sends an outbound packet, that packet hits its router/NAT. This outbound packet triggers ("creates") the mapping.
4.  The NAT router allocates a temporary public port for Host A (e.g., 198.51.100.2:62000) and records a translation rule: `192.168.1.5:5000 (internal) <-> 198.51.100.2:62000 (external)`


### STUN (Session Traversal Utilite for NAT)
If the host A wants to send a packet to another private address, then without knowing the the pulic address how does it do it? And conversly how does host B know where to send the packet back?
Thats where STUN server comes in. STUN server is like a mirror it just reflects back the public IP and the port assigned to you by your router/ISP's NAT back to you. 

#### So why not use the router itself as a STUN instead?
This begs a question like why do we even need a STUN server? why not just use the router and ask it to reflect back my Public IP and port, there are several reasons why it is difficult and not done.
- Multi-Layer NAT and Carrier Grade NAT (CGNAT) -> Your device is often behind more than one NAT: <br/>
``` [ Host A ] ---> [ Home Wi-Fi Router ] ---> [ ISP / Mobile Carrier NAT (CGNAT) ] ---> [ Public Internet ] ```
Even if the router told you the public IP and port there might be a separate public IP and port assigned by the ISP, rendering the router version useless or having another hop to the ISP to get the actual NAT mapping
- Router Protocols and disabled - This is a security concern opening a port in the firewall can be dangerous therefore, it is generally not allowed [Research more here] for example mobile carriers never allow client devices to query or control their carrier routers. And 
- To support router-based reflection, every router vendor (Netgear, Cisco, TP-Link, Asus, ISP modems) would need to implement, maintain, and support standard APIs. STUN bypasses this and works on virtually any router that allows basic internet access, without needing the router's cooperation or special firmware.
There are protocols like UPnP (Universal Plug n Play) and PCP/NAT-PNP (Port Control Protocol) that allow opening a specific port, but they are usually disabled in most networks for security reasons (Malwares absued this vunerability alot) (Find out what are they)

#### STUN Process
```
    [ Host A (Private) ]         [ Host A's NAT / Router ]               [ STUN Server ]
      192.168.1.5:50000             Public: 198.51.100.2                   203.0.113.50:3478
              |                               |                                    |
              |--- 1. STUN Binding Request -->|                                    |
              |    (From: 192.168.1.5:50000)  |                                    |
              |                               |--- 2. Rewrites source IP/port ---->|
              |                               |    (From: 198.51.100.2:62000)      |
              |                               |                                    |
              |                               |                                    | (Inspects packet header:
              |                               |                                    |  "It came from 198.51.100.2:62000")
              |                               |                                    |
              |                               |<-- 3. STUN Binding Response -------|
              |                               |    (Payload: "198.51.100.2:62000") |
              |<-- 4. Forwards to Host A -----|                                    |
              |                               |                                    |
    (Host A now learns its public address!)
```
```
 0                   1                   2                   3
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|0 0|     STUN Message Type     |         Message Length        |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                         Magic Cookie                          |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                                                               |
|                     Transaction ID (96 bits)                  |
|                                                               |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                             Data                              |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+

STUN Packet
```


- Host A opens a local UDP socket on its computer, say 192.168.1.5:50000.
-  It creates a special lightweight packet called a STUN Binding Request. This packet contains a 96 bit random ID (Transaction ID)
- It sends this packet toward the public address of the STUN server (e.g., 203.0.113.50:3478).
- The Router/ISP creates a public IP + Port and stores it in NAT mapping. And rewrites the message (payload) with public ip and port and forwards to the STUN server (the public IP it was meant to be sent to)
- The STUN server receives the UDP packet.
- It looks at the packet's outer IP & UDP headers to see where it arrived from.
- It sees: 198.51.100.2:62000.
- It sends a STUN Binding Response with the payload as `XOR-MAPPED-ADDRESS = 198.51.100.2:62000` 
- It sends this packet back to 198.51.100.2:62000
- The router/ISP receives it and routes it back to the device (host A)
- Host A receives the response, matches the Transaction ID, and reads the XOR-MAPPED-ADDRESS field from the payload.

BUT BUT Host A still doesnt know host B's IP -> That now happens during signalling as described below

#### How host A and B connect?
- Signaling (Out-of-band): Host A sends 198.51.100.2:62000 to your application's web server (via WebSocket / HTTP). The server forwards this to Host B.
- Host B does the same exact process (using any STUN server) and sends its public IP/port to Host A.
- Now both peers know each other's public endpoints and can start sending packets directly to each other!

Below we describe the entire process it is called Trickle ICE

#### Trickle ICE how hosts connect in modern WebRTC architecture?

```
 HOST A                           SIGNALING SERVER (WebSocket)               HOST B
      |                                        |                                  |
      |===================== 1. Media Info Exchange (SDP) ========================|
      |                                        |                                  |
      |-- (Generates SDP Offer: Codecs/Keys) ->|                                  |
      |                                        |--- (Forwards Offer) ------------>|
      |                                        |                                  |
      |                                        |<-- (Sends SDP Answer) -----------|
      |<-- (Forwards Answer) ------------------|                                  |
      |                                        |                                  |
      |=== (Both peers now agree on Audio/Video formats, but have NO IPs yet!) ===|
      |                                        |                                  |
      |================ 2. Concurrent STUN Gathering (paralell) ==================|
      |                                        |                                  |
      |-- Sends STUN Request (in background)   |    -- Sends STUN Request         |
      |-- Receives STUN Candidate (srflx)      |    -- Receives STUN Candidate    |
      |                                        |                                  |
      |===================== 3. Trickling Candidates ============================|
      |                                        |                                  |
      |-- "Here is my Public IP:Port" -------->|                                  |
      |                                        |-- "Here is A's Public IP:Port" ->|
      |                                        |<-- "Here is B's Public IP:Port" -|
      |<-- "Here is B's Public IP:Port" -------|                                  |
      |                                        |                                  |
      |===================== 4. Direct Connectivity Checks ======================|
      |                                                                           |
      |<------------------ Direct Pings between A and B ------------------------->|
      |                    (Verifies the path is open & punches hole)             |
      |                                                                           |
      |===================== 5. Live Media Starts Flowing =======================|
      |                                                                           |
      |<================== Real-Time Audio / Video (RTP/SRTP) ===================>|
```
1. Both connect to the already known public Signalling server (Socket / HTTPS)
2. Media descriptions are exchanged immediately: Host A and Host B use the WebSocket signaling server to exchange codecs, resolutions, and cryptographic keys right away.
3. Parallelly (Or concurrently - While that metadata exchange is happening) both hosts make STUN requests to their respective STUN servers.
4. They get their public IPs and Ports
5. *Candidates are "trickled"*  As soon as a public IP/port is discovered, it is sent over the WebSocket.
6. Hole Punching & Verification: Once Host A and Host B receive each other's candidates, they send direct UDP test packets to each other to confirm the connection works.
7. Media flows: Only after this test succeeds does audio/video streaming begin!

#### Problems with STUN and different NAT Mappings
NAT mapping has 2 jobs
1. Mapping creation - Creating a mapping to assign public IP and port to a host and maintain registry for mapping between the device's private ip and port to public IP and port
2. Filtering - basically maintaining who can send what kind of packet on port.

The issue with STUN arrises when either on of two jobs are strict

**Issue 1 -> Strict Mapping Creation**
When Host A asks a STUN server for its public port, it hopes that port will also work for Host B. But there are 2 types of mappings and it only works for one of them -

1. Endpoint-Independent Mapping (EIM) — The Ideal Case
    - Behavior: The router reuses Port 7000 for Host B because both packets came from local port 5000.
    - Result: No issue! The port Host A learned from STUN (7000) is valid. Host B can reach Host A at 7000.

2. Address and Port Dependent Mappin (APDM)
    - Behaviour: The router assigns one port and public IP for each different call
    - Result: Host B cannot use the same mapping to connect to host A that host A sent after STUN. Making STUN useless

**Issue 2 -> Strict Filtering**
Even if the router assigns the same port, the router's firewall decides who is allowed to send packets back through it.

1. Endpoint-Independent Filtering (EIF)
    - Behaviour: Once a port is opened anyone can send packet to it
    - Result: No issue! The host B can easily send packets to Host A and visa-versa

2. Address Dependent Filtering (ADF)
    - Behaviour: Only an IP address that Host A has already sent a packet to is allowed to send packets back.
    - Result: If Host B tries to send a packet to Host A first, Host A's router says: "Host A never sent anything to Host B's IP yet! Blocked."
    - **Solution: Both sides must send packets to each other at the same time ("hole punching"). Once Host A sends a packet toward Host B, the firewall opens up. Same for Host B (Given both sides have EIM)**

3. Address and Port Dependent Filtering (APDF)
    - Behaviour: Only an IP and Port that Host A has already sent a packet to is allowed to send the packets back.
    - Result: The firewall is extremely picky. If Host B replies from a slightly different port than the one Host A targeted, the packet is instantly discarded.
Here is what happens when two peers with Symmetric NAT try to connect:
```
    [Host A (Symmetric NAT)]                                       [Host B (Symmetric NAT)]
               |                                                              |
        Asks STUN server                                               Asks STUN server
        (Learns Port 7000)                                             (Learns Port 8000)
               |                                                              |
               +----------------- Exchanges candidates -----------------------+
               |                                                              |
        Tries to send to B:8000                                        Tries to send to A:7000
        (Router opens NEW Port 7001!)                                  (Router opens NEW Port 8001!)
               |                                                              |
               v                                                              v
        Packet reaches B at 7000 (Dropped! B is on 8001)               Packet reaches A at 8000 (Dropped! A is on 7001)
```

> *Therefore, for STUN to work one side should have EIF and EIM (ideal case) for it to work.*

| Side A | Side B | Direct connection through these NATs? |
|---|---|---|
| EIM + EIF | APDM + APDF | Yes (peer-reflexive connection) |
| EIM + ADF | APDM + APDF | Yes, provided B uses the same public IP toward STUN and A (peer-reflexive connection) |
| EIM + APDF | APDM + APDF | Normally fails (TURN needed) |
| EIM + APDF | EIM + APDF | Yes, through mutual **hole punching** |


If both sides have strict (Address/Port-Dependent) NATs, a direct peer-to-peer connection is mathematically impossible via STUN. In this situation, ICE connectivity checks fail, and WebRTC must fall back to a TURN relay server to pass the data between them.

### TURN (Traversal Using Relay around NAT)





