import queue
import secrets
import threading

from MyL4Protocol import build_packet, parse_packet, TYPE_DATA, TYPE_ACK

TIMEOUT = 1.0
MAX_RETRIES = 3
MAX_SEQ = 0xFFFFFFFF


class ReliableTransport:
    def __init__(self, carrier, local_id, peer_id, is_client):
        self.carrier = carrier
        self.local_id = local_id
        self.peer_id = peer_id
        # Client selects a new nonzero session; server learns it from DATA 1.
        self.session = secrets.randbelow(MAX_SEQ) + 1 if is_client else None
        self.next_seq = 1
        self.expected_seq = 1
        self.pending_seq = None
        self.failed = False
        self.running = True

        self.incoming = queue.Queue()
        self.ack_event = threading.Event()
        self.state_lock = threading.Lock()
        self.send_lock = threading.Lock()
        self.worker = threading.Thread(target=self._receive_loop, daemon=True)
        self.worker.start()

    def send(self, payload):
        with self.send_lock:
            if not self.running or self.failed or self.session is None:
                return False
            seq = self.next_seq
            if seq > MAX_SEQ:
                return False
            packet = build_packet(TYPE_DATA, self.local_id, self.peer_id,
                                  self.session, seq=seq, payload=payload)
            with self.state_lock:
                self.pending_seq = seq
                self.ack_event.clear()

            try:
                for attempt in range(MAX_RETRIES + 1):
                    if attempt:
                        print(f"[L4] RETRANSMIT DATA seq={seq} "
                              f"retry={attempt}/{MAX_RETRIES}", flush=True)
                    else:
                        print(f"[L4] SEND DATA seq={seq}", flush=True)

                    self.carrier.send(packet, TYPE_DATA, seq)
                    if self.ack_event.wait(TIMEOUT):
                        self.next_seq += 1
                        return True
                    print(f"[L4] TIMEOUT seq={seq}", flush=True)
            except OSError as exc:
                print(f"[L4] Socket error: {exc}", flush=True)
            finally:
                with self.state_lock:
                    self.pending_seq = None

            # Delivery is uncertain if all ACKs were lost. Do not reuse seq.
            self.failed = True
            print(f"[L4] SEND FAILED seq={seq}; retry limit/socket failure",
                  flush=True)
            return False

    def receive(self, timeout=None):
        try:
            return self.incoming.get(timeout=timeout)
        except queue.Empty:
            return None

    def _send_ack(self, seq):
        packet = build_packet(TYPE_ACK, self.local_id, self.peer_id,
                              self.session, ack=seq)
        print(f"[L4] SEND ACK ack={seq}", flush=True)
        self.carrier.send(packet, TYPE_ACK, seq)

    def _receive_loop(self):
        while self.running:
            try:
                packet = self.carrier.receive()
                if packet is None:
                    continue
                try:
                    msg_type, src, dst, session, seq, ack, payload = parse_packet(packet)
                except ValueError as exc:
                    print(f"[L4] REJECT packet: {exc}", flush=True)
                    continue

                # Both raw sockets see traffic on loopback. Ignore our own.
                if src != self.peer_id or dst != self.local_id:
                    continue

                if self.session is None:
                    if msg_type != TYPE_DATA or seq != 1:
                        continue
                    self.session = session
                    print(f"[L4] Session={session}", flush=True)
                if session != self.session:
                    continue

                if msg_type == TYPE_ACK:
                    with self.state_lock:
                        if self.pending_seq is not None and ack == self.pending_seq:
                            print(f"[L4] RECEIVED ACK ack={ack}", flush=True)
                            self.ack_event.set()
                        else:
                            print(f"[L4] IGNORE unexpected ACK ack={ack}", flush=True)
                elif seq == self.expected_seq:
                    print(f"[L4] ACCEPT DATA seq={seq}", flush=True)
                    self.expected_seq += 1
                    self.incoming.put(payload)
                    self._send_ack(seq)
                elif seq < self.expected_seq:
                    print(f"[L4] DUPLICATE DATA seq={seq}; ACK again",
                          flush=True)
                    self._send_ack(seq)
                else:
                    print(f"[L4] IGNORE out-of-order DATA seq={seq}",
                          flush=True)

            except OSError as exc:
                if self.running:
                    print(f"[L4] Receive error: {exc}", flush=True)
                    self.running = False

    def close(self):
        self.running = False
        self.carrier.close()
        self.worker.join(timeout=1)
