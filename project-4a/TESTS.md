# Raw IPv4 tests

Start each scenario in two Administrator terminals in this folder, server first. Wait for ACTIVE before sending a message. End successful sessions with /quit and use Ctrl+C to stop a waiting peer after persistent failure.

| Scenario | Server command | Client command | Expected result |
| --- | --- | --- | --- |
| Normal | `py -u server.py` | `py -u client.py` | HELLO, two-way chat and BYE |
| DATA loss | `py -u server.py` | `py -u client.py --fault drop-data` | Timeout, retry and ACK |
| ACK loss | `py -u server.py --fault drop-ack` | `py -u client.py` | Retry, duplicate suppression, ACK again |
| Corruption | `py -u server.py` | `py -u client.py --fault corrupt-data` | CRC rejection, clean retry and ACK |
| Persistent loss | `py -u server.py` | `py -u client.py --fault drop-all-data` | Three retries followed by send failure |

Send the test message from the client in fault scenarios. The receiver's [IPv4] log reports the parsed protocol number, IPv4 header size and segment length.

Run `py -u test_protocol.py` for eight in-memory logic tests. These do not replace real raw-socket demonstrations.
