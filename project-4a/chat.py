import argparse
import queue
import threading
import time

from app_protocol import encode_message, decode_message
from raw_carrier import RawCarrier
from reliable_transport import ReliableTransport, TIMEOUT, MAX_RETRIES

FAULTS = ("none", "drop-data", "drop-ack", "corrupt-data", "drop-all-data")
LINGER = TIMEOUT * (MAX_RETRIES + 1) + 0.5


def send_message(transport, msg_type, name, text=""):
    return transport.send(encode_message(msg_type, name, text))


def read_input(lines):
    while True:
        try:
            line = input("You: ")
        except EOFError:
            lines.put("/quit")
            return
        lines.put(line)
        if line == "/quit":
            return


def receive_hello(transport, name, deadline=None):
    while transport.running:
        if deadline is not None and time.monotonic() >= deadline:
            return None
        payload = transport.receive(timeout=0.2)
        if payload is None:
            continue
        try:
            msg = decode_message(payload)
            if msg["type"] == "HELLO":
                return msg["sender"]
            if msg["type"] == "ERROR":
                print("[APP] Peer error:", msg["text"], flush=True)
                continue
            raise ValueError("expected HELLO")
        except ValueError as exc:
            print("[APP] Invalid message:", exc, flush=True)
            if not send_message(transport, "ERROR", name, str(exc)):
                return None
    return None


def run_chat(is_client):
    parser = argparse.ArgumentParser()
    parser.add_argument("--local", default="127.0.0.1")
    parser.add_argument("--peer", default="127.0.0.1")
    parser.add_argument("--name", default="Client" if is_client else "Server")
    parser.add_argument("--fault", choices=FAULTS, default="none")
    args = parser.parse_args()
    try:
        encode_message("HELLO", args.name)
    except ValueError as exc:
        parser.error(str(exc))

    try:
        carrier = RawCarrier(args.local, args.peer, args.fault)
    except OSError as exc:
        print("Could not open raw socket. Run as Administrator/root:", exc)
        return

    # Logical endpoints, not TCP/UDP ports.
    local_id, peer_id = (1, 2) if is_client else (2, 1)
    transport = ReliableTransport(carrier, local_id, peer_id, is_client)
    try:
        print(f"[APP] START: {args.name} (endpoint {local_id}), "
              f"IPv4 protocol 253, fault={args.fault}", flush=True)

        if is_client:
            if not send_message(transport, "HELLO", args.name):
                return
            peer_name = receive_hello(transport, args.name,
                                      time.monotonic() + 15)
        else:
            peer_name = receive_hello(transport, args.name)
            if peer_name is not None:
                if not send_message(transport, "HELLO", args.name):
                    return

        if peer_name is None:
            print("[APP] HELLO failed", flush=True)
            return

        carrier.arm_faults()  # Test hooks affect chat, not the handshake.
        print(f"[APP] ACTIVE: HELLO completed with {peer_name}", flush=True)
        print("[APP] Type /quit to send BYE and close.", flush=True)
        lines = queue.Queue()
        threading.Thread(target=read_input, args=(lines,), daemon=True).start()

        while transport.running:
            payload = transport.receive(timeout=0.1)
            if payload is not None:
                try:
                    msg = decode_message(payload)
                    if msg["sender"] != peer_name:
                        raise ValueError("sender does not match HELLO")
                    if msg["type"] == "CHAT":
                        print(f"\n{msg['sender']}: {msg['text']}", flush=True)
                    elif msg["type"] == "BYE":
                        print(f"\n[APP] BYE received from {peer_name}", flush=True)
                        # Keep ACKing duplicate BYE packets if its ACK was lost.
                        time.sleep(LINGER)
                        break
                    elif msg["type"] == "ERROR":
                        print(f"\n[APP] ERROR: {msg['text']}", flush=True)
                    else:
                        raise ValueError("unexpected HELLO in ACTIVE state")
                except ValueError as exc:
                    print(f"\n[APP] Invalid message: {exc}", flush=True)
                    if not send_message(transport, "ERROR", args.name, str(exc)):
                        break

            try:
                line = lines.get_nowait()
            except queue.Empty:
                continue
            if line == "/quit":
                if send_message(transport, "BYE", args.name):
                    print("[APP] BYE acknowledged", flush=True)
                else:
                    print("[APP] BYE delivery failed", flush=True)
                break
            if not line.strip():
                continue
            try:
                if send_message(transport, "CHAT", args.name, line):
                    print("[APP] Message acknowledged", flush=True)
                else:
                    print("[APP] Message delivery failed; session ends", flush=True)
                    break
            except ValueError as exc:
                print("[APP]", exc, flush=True)
    except KeyboardInterrupt:
        print("\n[APP] Interrupted", flush=True)
    finally:
        transport.close()
        print("[APP] CLOSED", flush=True)
