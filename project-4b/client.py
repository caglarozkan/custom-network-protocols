import socket

from carrier import HOST, TCP_PORT, send_frame, receive_frame, https_exchange
from encryption import is_https
from session import choose_mode, client_session


def main():
    mode = choose_mode("client")
    try:
        if is_https(mode):
            client_session(https_exchange, mode)
        else:
            with socket.create_connection((HOST, TCP_PORT)) as conn:
                print(f"[TCP] Connected to {HOST}:{TCP_PORT}", flush=True)

                def exchange(data):
                    send_frame(conn, data)
                    return receive_frame(conn)

                client_session(exchange, mode)
    except (OSError, ValueError) as exc:
        print(f"[ERROR] {exc}", flush=True)
    except KeyboardInterrupt:
        print("\n[STOPPED]", flush=True)
    print("[CLIENT] CLOSED", flush=True)


if __name__ == "__main__":
    main()
