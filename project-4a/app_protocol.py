import json

from MyL4Protocol import MAX_PAYLOAD

MESSAGE_TYPES = ("HELLO", "CHAT", "BYE", "ERROR")


def encode_message(msg_type, sender, text=""):
    message = {"type": msg_type, "sender": sender, "text": text}
    validate_message(message)
    payload = json.dumps(message, ensure_ascii=False, separators=(",", ":"),
                         sort_keys=True).encode("utf-8")
    if len(payload) > MAX_PAYLOAD:
        raise ValueError("message exceeds 512 encoded bytes")
    return payload


def validate_message(message):
    if not isinstance(message, dict) or set(message) != {"type", "sender", "text"}:
        raise ValueError("invalid message fields")
    msg_type = message["type"]
    sender = message["sender"]
    text = message["text"]
    if not isinstance(msg_type, str) or msg_type not in MESSAGE_TYPES:
        raise ValueError("invalid message type")
    if not isinstance(sender, str) or not sender.strip() or len(sender) > 32:
        raise ValueError("invalid sender")
    if not isinstance(text, str):
        raise ValueError("invalid text")
    if msg_type in ("HELLO", "BYE") and text != "":
        raise ValueError("HELLO/BYE text must be empty")
    if msg_type in ("CHAT", "ERROR") and not text.strip():
        raise ValueError("empty CHAT/ERROR")


def decode_message(payload):
    if len(payload) > MAX_PAYLOAD:
        raise ValueError("message exceeds 512 bytes")
    try:
        message = json.loads(payload.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("invalid JSON") from exc
    validate_message(message)
    return message
