# Custom Network Protocols

Two Python networking projects developed for a Network Programming course. The first implements reliable messaging directly over raw IPv4; the second demonstrates text and file exchange using different combinations of transport and encryption.

## Projects

| Project | Description | Technologies |
| --- | --- | --- |
| [Reliable Chat over Raw IPv4](project-4a/) | Custom transport protocol with acknowledgments, retransmission, packet validation and two-way chat | Raw sockets, IPv4, CRC-32, Stop-and-Wait ARQ |
| [Secure Messaging and File Transfer](project-4b/) | Four communication modes, text messages, file transfer and integrity verification | TCP, HTTPS, TLS, AES-256-GCM, JSON, Base64, SHA-256 |

## Getting started

Python 3 is required. The commands below use Windows PowerShell. Open each project in its own directory and run the server before the client.

### Reliable chat (4A)

Open two Administrator terminals in `project-4a`.

```powershell
py -u server.py
```

```powershell
py -u client.py
```

Use `/quit` to end the session. Run `py -u test_protocol.py` to check the protocol logic without opening raw sockets.

### Secure messaging and file transfer (4B)

In `project-4b`, install the dependency and generate local credentials once:

```powershell
py -m pip install -r requirements.txt
py setup_demo.py
```

Run the server and client in separate terminals:

```powershell
py -u server.py --mode secure-obfs
```

```powershell
py -u client.py --mode secure-obfs
```

Both sides must use the same mode. Use `/file filename` to send a file and `/quit` to close the session.

| Mode | Carrier | Application encryption |
| --- | --- | --- |
| default | TCP | None |
| secure | TCP | AES-256-GCM |
| obfs | HTTPS | None (TLS protects the carrier) |
| secure-obfs | HTTPS | AES-256-GCM |

## Testing

- 4A: eight automated protocol logic tests, plus manual raw IPv4 fault-injection scenarios.
- 4B: integration tests cover all four modes, two-way file transfer, the 256 KiB limit, oversized files and incorrect AES keys. From the repository root, after installing the 4B dependency:

```powershell
py -u tests/test_4b.py
```

The integration test uses a temporary copy and generates temporary credentials; it does not change the working project files. Ports 9000 and 8443 must be free. See the [4B guide](project-4b/README.md) for manual tests.

## Scope

These are educational, single-peer loopback demonstrations, not production-ready networking or security systems. The raw-socket demo requires elevated permissions. The secure modes use a shared local key and a self-signed TLS certificate; generated credentials and received files are excluded from Git.

## Author

Mehmet Çağlar Özkan
