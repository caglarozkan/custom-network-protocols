# Secure Messaging and File Transfer

A request-response client/server application for text and files up to 256 KiB using four operating modes.

## Setup

```powershell
py -m pip install -r requirements.txt
py setup_demo.py
```

The setup script generates `aes.key` (a shared 32-byte AES key), `server.crt` (a self-signed localhost certificate) and `server.key` (its private key) if absent. All three are ignored by Git. The certificate is trusted explicitly by the local client; TLS verification remains enabled. If the certificate expires, replace the local certificate and key pair by removing both and rerunning setup.

## Run

Open two terminals in this folder; start the server first.

| Mode | Server | Client |
| --- | --- | --- |
| Default | `py -u server.py --mode default` | `py -u client.py --mode default` |
| Secure | `py -u server.py --mode secure` | `py -u client.py --mode secure` |
| OBFS | `py -u server.py --mode obfs` | `py -u client.py --mode obfs` |
| Secure OBFS | `py -u server.py --mode secure-obfs` | `py -u client.py --mode secure-obfs` |

Use the same mode in both terminals. Enter text to send a message. To test files, enter `/file client_file.txt` on the client, then `/file server_file.txt` on the server. Received files appear under `received/`. The SHA-256 check reports MATCH for unchanged files. Enter `/quit` to close.

## Architecture

| File | Purpose |
| --- | --- |
| carrier.py | TCP framing and HTTPS POST request/response |
| encryption.py | AES-256-GCM with a fresh random nonce per message |
| message.py | JSON, Base64 file encoding and SHA-256 integrity |
| session.py | Mode selection and request-response flow |
| server.py / client.py | Entry points |
| setup_demo.py | Locally generated demonstration credentials |

TCP uses a four-byte length prefix on port 9000. HTTPS uses `POST https://127.0.0.1:8443/message`. The fixed local AES key is shared by the two processes; it is not distributed or committed.

This is a local educational demo, not a production secure messenger. Do not reuse the generated credentials for other services.
