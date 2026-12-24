import base64
import binascii
import hashlib
import json
from pathlib import Path

MAX_FILE_SIZE = 256 * 1024


def text_message(text):
    if not text.strip():
        raise ValueError("Empty message")
    return {"type": "TEXT", "text": text}


def file_message(filename):
    path = Path(filename)
    if not path.is_file():
        raise ValueError("File not found")
    if path.stat().st_size > MAX_FILE_SIZE:
        raise ValueError("File cannot exceed 256 KiB")
    data = path.read_bytes()
    if len(data) > MAX_FILE_SIZE:
        raise ValueError("File cannot exceed 256 KiB")

    return {"type": "FILE", "filename": path.name,
            "data": base64.b64encode(data).decode("ascii"),
            "sha256": hashlib.sha256(data).hexdigest()}


def encode_message(message):
    return json.dumps(message, ensure_ascii=False).encode("utf-8")


def decode_message(data):
    try:
        message = json.loads(data.decode("utf-8"))
    except (UnicodeError, ValueError) as exc:
        raise ValueError("Invalid JSON message") from exc
    if not isinstance(message, dict):
        raise ValueError("Invalid message")
    kind = message.get("type")
    if kind == "TEXT":
        if set(message) != {"type", "text"}:
            raise ValueError("Invalid TEXT format")
        if not isinstance(message["text"], str) or not message["text"].strip():
            raise ValueError("Invalid text")
    elif kind == "FILE":
        if set(message) != {"type", "filename", "data", "sha256"}:
            raise ValueError("Invalid FILE format")
        filename = message["filename"]
        if (not isinstance(filename, str) or filename in ("", ".", "..")
                or any(ch in filename for ch in '/\\:*?"<>|')
                or filename[-1] in (".", " ")
                or Path(filename).name != filename):
            raise ValueError("Invalid filename")
        if not isinstance(message["data"], str) or not isinstance(message["sha256"], str):
            raise ValueError("Invalid file data")
    elif kind == "BYE":
        if set(message) != {"type"}:
            raise ValueError("Invalid BYE format")
    else:
        raise ValueError("Invalid message type")
    return message


def display_received(message, role, mode):
    kind = message["type"]
    if kind == "TEXT":
        print(f"[RECEIVED TEXT] {message['text']}", flush=True)
    elif kind == "FILE":
        try:
            data = base64.b64decode(message["data"], validate=True)
        except (ValueError, binascii.Error) as exc:
            raise ValueError("Invalid Base64 file data") from exc
        if len(data) > MAX_FILE_SIZE:
            raise ValueError("File exceeds 256 KiB")
        digest = hashlib.sha256(data).hexdigest()
        if digest != message["sha256"]:
            raise ValueError("SHA-256 mismatch: file rejected")

        directory = Path("received") / role / mode
        directory.mkdir(parents=True, exist_ok=True)
        destination = directory / message["filename"]
        destination.write_bytes(data)
        saved_digest = hashlib.sha256(destination.read_bytes()).hexdigest()
        if saved_digest != digest:
            raise ValueError("Saved file hash mismatch")
        print(f"[RECEIVED FILE] {destination} ({len(data)} bytes)", flush=True)
        print(f"[SHA-256] {saved_digest}", flush=True)
        print("[MATCH] Received file matches the sender's SHA-256", flush=True)
    else:
        print("[RECEIVED] BYE", flush=True)


def prompt_message():
    while True:
        try:
            text = input("You (/file filename, /quit): ").strip()
        except EOFError:
            return {"type": "BYE"}
        if text == "/quit":
            return {"type": "BYE"}
        try:
            if text.startswith("/file "):
                filename = text[6:].strip().strip('"')
                message = file_message(filename)
                size = len(base64.b64decode(message["data"]))
                print(f"[SENDING FILE] {message['filename']} ({size} bytes)", flush=True)
                print(f"[SHA-256] {message['sha256']}", flush=True)
                return message
            message = text_message(text)
            print(f"[SENDING TEXT] {text}", flush=True)
            return message
        except (OSError, ValueError) as exc:
            print(f"[ERROR] {exc}", flush=True)
