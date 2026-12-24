import http.client
import socket
import ssl
import struct
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

HOST = "127.0.0.1"
TCP_PORT = 9000
HTTPS_PORT = 8443
ENDPOINT = "/message"
MAX_WIRE_SIZE = 1024 * 1024
ROOT = Path(__file__).resolve().parent
CERT = ROOT / "server.crt"
KEYFILE = ROOT / "server.key"


def receive_exact(conn, size, allow_eof=False):
    data = bytearray()
    while len(data) < size:
        chunk = conn.recv(size - len(data))
        if not chunk:
            if allow_eof and not data:
                return None
            raise ConnectionError("Connection closed during frame")
        data.extend(chunk)
    return bytes(data)


def send_frame(conn, data):
    if not 0 < len(data) <= MAX_WIRE_SIZE:
        raise ValueError("Invalid frame size")
    conn.sendall(struct.pack("!I", len(data)) + data)
    print(f"[TCP] Sent frame: {len(data)} bytes", flush=True)


def receive_frame(conn):
    header = receive_exact(conn, 4, allow_eof=True)
    if header is None:
        return None
    size = struct.unpack("!I", header)[0]
    if not 0 < size <= MAX_WIRE_SIZE:
        raise ValueError("Invalid frame size")
    data = receive_exact(conn, size)
    print(f"[TCP] Received frame: {size} bytes", flush=True)
    return data


def run_tcp_server(respond):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((HOST, TCP_PORT))
        sock.listen(1)
        print(f"[TCP] Listening on {HOST}:{TCP_PORT}", flush=True)
        conn, addr = sock.accept()
        with conn:
            print(f"[TCP] Connected: {addr}", flush=True)
            while True:
                request = receive_frame(conn)
                if request is None:
                    break
                reply, finished = respond(request)
                send_frame(conn, reply)
                if finished:
                    break


class MessageHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != ENDPOINT:
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_WIRE_SIZE:
                raise ValueError("Invalid request length")
            body = self.rfile.read(length)
            if len(body) != length:
                raise ValueError("Incomplete request body")
            print(f"[HTTPS] POST {ENDPOINT} via {self.connection.version()}; "
                  f"request body={len(body)} bytes", flush=True)
            reply, finished = self.server.respond(body)
            if not 0 < len(reply) <= MAX_WIRE_SIZE:
                raise ValueError("Invalid response size")
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(reply)))
            self.end_headers()
            self.wfile.write(reply)
            print(f"[HTTPS] 200 OK; response body={len(reply)} bytes", flush=True)
            self.server.finished = finished
        except (ValueError, OSError) as exc:
            print(f"[ERROR] {exc}", flush=True)
            self.send_error(400, "Invalid message")
            self.server.finished = True

    def log_message(self, *_args):
        pass  # Explicit HTTPS logs above are easier to read.


def run_https_server(respond):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certfile=str(CERT), keyfile=str(KEYFILE))
    with HTTPServer((HOST, HTTPS_PORT), MessageHandler) as server:
        server.respond = respond
        server.finished = False
        server.socket = context.wrap_socket(server.socket, server_side=True)
        print(f"[HTTPS] Listening on https://{HOST}:{HTTPS_PORT}{ENDPOINT}", flush=True)
        while not server.finished:
            server.handle_request()


def https_exchange(data):
    if not 0 < len(data) <= MAX_WIRE_SIZE:
        raise ValueError("Invalid request size")
    # Trust only the local demonstration certificate; verify IP/SAN.
    context = ssl.create_default_context(cafile=str(CERT))
    conn = http.client.HTTPSConnection(HOST, HTTPS_PORT, context=context, timeout=600)
    try:
        conn.connect()
        print(f"[HTTPS] TLS verified: {conn.sock.version()}", flush=True)
        conn.request("POST", ENDPOINT, body=data,
                     headers={"Content-Type": "application/octet-stream"})
        print(f"[HTTPS] POST {ENDPOINT}; request body={len(data)} bytes", flush=True)
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f"HTTPS response error: {response.status}")
        size = int(response.getheader("Content-Length", "0"))
        if not 0 < size <= MAX_WIRE_SIZE:
            raise ValueError("Invalid response length")
        reply = response.read(size)
        if len(reply) != size:
            raise ValueError("Incomplete response")
        print(f"[HTTPS] 200 OK; response body={len(reply)} bytes", flush=True)
        return reply
    finally:
        conn.close()
