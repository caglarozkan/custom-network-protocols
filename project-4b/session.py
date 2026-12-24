import argparse

from encryption import MODES, is_secure, is_https, encode_data, decode_data
from message import encode_message, decode_message, display_received, prompt_message


def choose_mode(role):
    parser = argparse.ArgumentParser(description=f"Project 4B {role}")
    parser.add_argument("--mode", required=True, choices=MODES)
    mode = parser.parse_args().mode
    print(f"[{role.upper()}] MODE: {mode.upper()}", flush=True)
    print(f"[CARRIER] {'HTTPS' if is_https(mode) else 'TCP'}", flush=True)
    print(f"[APPLICATION ENCRYPTION] {'AES-GCM' if is_secure(mode) else 'NONE'}", flush=True)
    return mode


def pack(message, mode):
    return encode_data(encode_message(message), mode)


def unpack(data, mode, role):
    message = decode_message(decode_data(data, mode))
    display_received(message, role, mode)
    return message


def server_response(data, mode):
    request = unpack(data, mode, "server")
    if request["type"] == "BYE":
        reply = {"type": "BYE"}
    else:
        reply = prompt_message()
    return pack(reply, mode), reply["type"] == "BYE"


def client_session(exchange, mode):
    while True:
        request = prompt_message()
        response = exchange(pack(request, mode))
        if response is None:
            raise ConnectionError("Server closed the connection")
        reply = unpack(response, mode, "client")
        if request["type"] == "BYE" or reply["type"] == "BYE":
            break
