# Reliable Chat over Raw IPv4

A two-way chat application with a custom reliable transport protocol over IPv4 protocol 253. It uses raw sockets instead of TCP or UDP.

## Run

Open two PowerShell terminals as Administrator in this folder. No third-party packages are needed.

```powershell
py -u server.py
```

```powershell
py -u client.py
```

Wait for ACTIVE, exchange messages, then enter `/quit`. Restart both programs for each session.

## Architecture

| File | Purpose |
| --- | --- |
| MyL4Protocol.py | Binary segment header, encoding, validation and CRC-32 |
| raw_carrier.py | Raw IPv4 I/O, header parsing and fault injection |
| reliable_transport.py | Stop-and-Wait ARQ, ACK, timeout, retries and duplicate suppression |
| app_protocol.py | UTF-8 JSON application messages |
| chat.py | HELLO, CHAT, ERROR and BYE session handling |
| server.py / client.py | Application entry points |
| test_protocol.py | Automated in-memory protocol tests |

The 24-byte transport header contains version, packet type, source and destination IDs, session ID, sequence and acknowledgment numbers, payload length and CRC-32. Maximum payload is 512 bytes. Each direction uses its own sequence state, a one-second timeout and up to three retransmissions.

## Tests

```powershell
py -u test_protocol.py
```

The automated tests use an in-memory carrier. For actual raw IPv4 demos and packet-loss simulations, see [TESTS.md](TESTS.md).
