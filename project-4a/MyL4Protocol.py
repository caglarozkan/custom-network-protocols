import struct
import zlib

VERSION = 1
TYPE_DATA = 1
TYPE_ACK = 2
MAX_PAYLOAD = 512

# version, type, source ID, destination ID, session ID,
# sequence, acknowledgment, payload length, checksum
HEADER_FORMAT = "!BBHHIIIHI"
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)


def build_packet(msg_type, src, dst, session, seq=0, ack=0, payload=b""):
    if not isinstance(payload, bytes) or len(payload) > MAX_PAYLOAD:
        raise ValueError("invalid payload")
    header = struct.pack(HEADER_FORMAT, VERSION, msg_type, src, dst,
                         session, seq, ack, len(payload), 0)
    checksum = zlib.crc32(header + payload) & 0xFFFFFFFF
    packet = struct.pack(HEADER_FORMAT, VERSION, msg_type, src, dst,
                         session, seq, ack, len(payload), checksum) + payload
    # Apply the same rules to outgoing packets.
    parse_packet(packet)
    return packet


def parse_packet(packet):
    if len(packet) < HEADER_SIZE:
        raise ValueError("packet too short")

    version, msg_type, src, dst, session, seq, ack, length, checksum = (
        struct.unpack(HEADER_FORMAT, packet[:HEADER_SIZE])
    )
    payload = packet[HEADER_SIZE:]

    if version != VERSION:
        raise ValueError("invalid version")
    if msg_type not in (TYPE_DATA, TYPE_ACK):
        raise ValueError("invalid packet type")
    if src == 0 or dst == 0 or src == dst or session == 0:
        raise ValueError("invalid endpoint or session")
    if length != len(payload) or length > MAX_PAYLOAD:
        raise ValueError("length mismatch")

    header = struct.pack(HEADER_FORMAT, version, msg_type, src, dst,
                         session, seq, ack, length, 0)
    if zlib.crc32(header + payload) & 0xFFFFFFFF != checksum:
        raise ValueError("checksum mismatch")

    if msg_type == TYPE_DATA and (seq == 0 or ack != 0 or length == 0):
        raise ValueError("invalid DATA")
    if msg_type == TYPE_ACK and (seq != 0 or ack == 0 or length != 0):
        raise ValueError("invalid ACK")

    return msg_type, src, dst, session, seq, ack, payload
