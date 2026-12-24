import socket

from MyL4Protocol import TYPE_DATA, TYPE_ACK

PROTO = 253


def get_payload_from_raw(packet):
    if len(packet) < 20 or packet[0] >> 4 != 4:
        raise ValueError("invalid IPv4 header")
    ihl = (packet[0] & 0x0F) * 4
    total_length = int.from_bytes(packet[2:4], "big")
    if ihl < 20 or total_length < ihl or total_length > len(packet):
        raise ValueError("invalid IPv4 length")
    if packet[9] != PROTO:
        raise ValueError("wrong IP protocol")
    source = socket.inet_ntoa(packet[12:16])
    destination = socket.inet_ntoa(packet[16:20])
    return packet[ihl:total_length], source, destination, ihl


class FaultHook:
    def __init__(self, fault="none"):
        self.fault = fault
        self.armed = False
        self.used = False

    def arm_faults(self):
        self.armed = True

    def apply(self, segment, msg_type, number):
        if not self.armed:
            return segment
        if self.fault == "drop-all-data" and msg_type == TYPE_DATA:
            print(f"[FAULT] Dropped DATA seq={number}", flush=True)
            return None
        if not self.used:
            if self.fault == "drop-data" and msg_type == TYPE_DATA:
                self.used = True
                print(f"[FAULT] Dropped DATA seq={number}", flush=True)
                return None
            if self.fault == "drop-ack" and msg_type == TYPE_ACK:
                self.used = True
                print(f"[FAULT] Dropped ACK ack={number}", flush=True)
                return None
            if self.fault == "corrupt-data" and msg_type == TYPE_DATA:
                self.used = True
                print(f"[FAULT] Corrupted DATA seq={number}", flush=True)
                return segment[:-1] + bytes([segment[-1] ^ 1])
        return segment


class RawCarrier:
    def __init__(self, local_ip, peer_ip, fault="none"):
        self.local_ip = local_ip
        self.peer_ip = peer_ip
        self.fault_hook = FaultHook(fault)
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_RAW, PROTO)
        self.socket.setsockopt(socket.IPPROTO_IP, socket.IP_HDRINCL, 0)
        self.socket.bind((local_ip, 0))
        self.socket.settimeout(0.2)
        self.logged_header = False

    def arm_faults(self):
        self.fault_hook.arm_faults()

    def send(self, segment, msg_type, number):
        segment = self.fault_hook.apply(segment, msg_type, number)
        if segment is not None:
            self.socket.sendto(segment, (self.peer_ip, 0))

    def receive(self):
        try:
            packet, addr = self.socket.recvfrom(65535)
        except socket.timeout:
            return None
        try:
            segment, source, destination, ihl = get_payload_from_raw(packet)
        except ValueError:
            return None

        if source != self.peer_ip or addr[0] != self.peer_ip:
            return None
        if destination != self.local_ip:
            return None

        if not self.logged_header:
            print(f"[IPv4] protocol={PROTO}, IHL={ihl} bytes, "
                  f"segment={len(segment)} bytes; no UDP/TCP header",
                  flush=True)
            self.logged_header = True
        return segment

    def close(self):
        self.socket.close()
