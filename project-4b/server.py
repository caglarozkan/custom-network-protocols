from carrier import run_tcp_server, run_https_server
from encryption import is_https
from session import choose_mode, server_response


def main():
    mode = choose_mode("server")
    try:
        if is_https(mode):
            run_https_server(lambda data: server_response(data, mode))
        else:
            run_tcp_server(lambda data: server_response(data, mode))
    except (OSError, ValueError) as exc:
        print(f"[ERROR] {exc}", flush=True)
    except KeyboardInterrupt:
        print("\n[STOPPED]", flush=True)
    print("[SERVER] CLOSED", flush=True)


if __name__ == "__main__":
    main()
