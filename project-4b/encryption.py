import os
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

# A locally generated shared 256-bit key; never committed to Git.
KEY_PATH = Path(__file__).resolve().parent / "aes.key"


def load_key():
    try:
        key = KEY_PATH.read_bytes()
    except FileNotFoundError as exc:
        raise ValueError("AES key missing. Run: py setup_demo.py") from exc
    if len(key) != 32:
        raise ValueError("Invalid AES key: expected 32 bytes")
    return key
NONCE_SIZE = 12

MODES = ("default", "secure", "obfs", "secure-obfs")


def is_secure(mode):
    return mode in ("secure", "secure-obfs")


def is_https(mode):
    return mode in ("obfs", "secure-obfs")


def encode_data(data, mode, key=None):
    if not is_secure(mode):
        print(f"[APP] Plain JSON: {len(data)} bytes", flush=True)
        return data

    key = load_key() if key is None else key
    # Use a fresh nonce with the shared key for each encrypted message.
    nonce = os.urandom(NONCE_SIZE)
    ciphertext = AESGCM(key).encrypt(nonce, data, None)
    wire = nonce + ciphertext
    print(f"[APP] AES-GCM ENCRYPTED: {len(data)} -> {len(wire)} bytes", flush=True)
    print(f"[CIPHERTEXT PREVIEW] {wire[:32].hex()}", flush=True)
    return wire


def decode_data(data, mode, key=None):
    if not is_secure(mode):
        print(f"[APP] Plain JSON received: {len(data)} bytes", flush=True)
        return data
    key = load_key() if key is None else key
    if len(data) < NONCE_SIZE + 16:
        raise ValueError("Truncated encrypted message")

    try:
        plaintext = AESGCM(key).decrypt(data[:NONCE_SIZE], data[NONCE_SIZE:], None)
    except InvalidTag as exc:
        raise ValueError("AES-GCM authentication failed (wrong key or corrupt data)") from exc
    print(f"[APP] AES-GCM DECRYPTED: {len(data)} -> {len(plaintext)} bytes", flush=True)
    return plaintext
