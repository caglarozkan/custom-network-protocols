"""Logic tests only. Real raw-socket tests are in TESTS.md."""
import queue
import threading
import unittest

import reliable_transport
from app_protocol import encode_message, decode_message
from MyL4Protocol import build_packet, parse_packet, TYPE_DATA, TYPE_ACK
from raw_carrier import FaultHook, get_payload_from_raw
from reliable_transport import ReliableTransport


class MemoryCarrier:
    """Exchange segments in memory instead of using raw IPv4."""
    def __init__(self, fault="none"):
        self.inbox = queue.Queue()
        self.peer = None
        self.hook = FaultHook(fault)

    def send(self, segment, msg_type, number):
        segment = self.hook.apply(segment, msg_type, number)
        if segment is not None:
            self.peer.inbox.put(segment)
            self.inbox.put(segment)  # Simulate a local copy on loopback.

    def receive(self):
        try:
            return self.inbox.get(timeout=0.02)
        except queue.Empty:
            return None

    def close(self):
        pass


class ProtocolTests(unittest.TestCase):
    def test_packet_and_app(self):
        payload = encode_message("CHAT", "Client", "hello")
        packet = build_packet(TYPE_DATA, 1, 2, 17, seq=1, payload=payload)
        self.assertEqual(parse_packet(packet), (TYPE_DATA, 1, 2, 17, 1, 0, payload))
        self.assertEqual(decode_message(payload)["text"], "hello")
        for invalid in (packet[:-1], bytes([2]) + packet[1:],
                        packet[:-1] + bytes([packet[-1] ^ 1])):
            with self.assertRaises(ValueError):
                parse_packet(invalid)
        with self.assertRaises(ValueError):
            build_packet(TYPE_DATA, 1, 2, 17, seq=1, payload=b"x" * 513)
        with self.assertRaises(ValueError):
            decode_message(b'{"type":"HELLO"}')

    def test_ipv4_options(self):
        header = bytearray(24)
        header[0] = 0x46  # IPv4, 6 words (24 bytes)
        header[2:4] = (27).to_bytes(2, "big")
        header[9] = 253
        header[12:16] = bytes([127, 0, 0, 1])
        header[16:20] = bytes([127, 0, 0, 1])
        self.assertEqual(get_payload_from_raw(bytes(header) + b"abc"),
                         (b"abc", "127.0.0.1", "127.0.0.1", 24))

    def run_exchange(self, client_fault="none", server_fault="none",
                     expect_success=True, concurrent=False):
        # Shorter timeout for unit tests; actual app uses 1 second.
        old_timeout = reliable_transport.TIMEOUT
        reliable_transport.TIMEOUT = 0.15
        c = MemoryCarrier(client_fault)
        s = MemoryCarrier(server_fault)
        c.peer, s.peer = s, c
        server = ReliableTransport(s, 2, 1, False)
        client = ReliableTransport(c, 1, 2, True)
        try:
            self.assertTrue(client.send(b"hello"))
            self.assertEqual(server.receive(1), b"hello")
            self.assertTrue(server.send(b"hello reply"))
            self.assertEqual(client.receive(1), b"hello reply")
            c.hook.arm_faults()
            s.hook.arm_faults()
            if concurrent:
                results = []
                thread = threading.Thread(target=lambda: results.append(server.send(b"server chat")))
                thread.start()
                self.assertTrue(client.send(b"client chat"))
                thread.join(timeout=3)
                self.assertEqual(results, [True])
                self.assertEqual(client.receive(1), b"server chat")
            else:
                self.assertEqual(client.send(b"client chat"), expect_success)
            if expect_success:
                self.assertEqual(server.receive(1), b"client chat")
                self.assertIsNone(server.receive(0.25))  # No duplicated chat.
                self.assertTrue(client.send(b"next chat"))
                self.assertEqual(server.receive(1), b"next chat")
            else:
                self.assertIsNone(server.receive(0.25))
                self.assertFalse(client.send(b"another message"))
        finally:
            client.close()
            server.close()
            reliable_transport.TIMEOUT = old_timeout

    def test_bidirectional(self):
        self.run_exchange(concurrent=True)

    def test_drop_data(self):
        self.run_exchange(client_fault="drop-data")

    def test_drop_ack(self):
        self.run_exchange(server_fault="drop-ack")

    def test_corrupt(self):
        self.run_exchange(client_fault="corrupt-data")

    def test_retry_failure(self):
        self.run_exchange(client_fault="drop-all-data", expect_success=False)

    def test_wrong_ack(self):
        old_timeout = reliable_transport.TIMEOUT
        reliable_transport.TIMEOUT = 0.15
        a, b = MemoryCarrier(), MemoryCarrier()
        a.peer, b.peer = b, a
        client = ReliableTransport(a, 1, 2, True)
        try:
            self.assertIsNotNone(client.session)
            result = []
            thread = threading.Thread(target=lambda: result.append(client.send(b"hello")))
            thread.start()
            first = b.inbox.get(timeout=1)
            session = parse_packet(first)[3]
            for wrong in (
                build_packet(TYPE_ACK, 2, 1, session, ack=2),
                build_packet(TYPE_ACK, 2, 1, (session % 0xFFFFFFFF) + 1, ack=1),
                build_packet(TYPE_ACK, 1, 2, session, ack=1),
            ):
                a.inbox.put(wrong)
            thread.join(timeout=2)
            self.assertEqual(result, [False])
        finally:
            client.close()
            reliable_transport.TIMEOUT = old_timeout


if __name__ == "__main__":
    unittest.main(verbosity=2)
