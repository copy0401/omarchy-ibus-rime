#!/usr/bin/python3
"""Send a command to the running copy0401.ibus-rime helper.

Usage: ibus-rime-ctl toggle|deploy|query

The helper listens on $XDG_RUNTIME_DIR/copy0401-ibus-rime.sock. Commands are
plain lines; state updates are broadcast to connected clients and the bar
widget. Exit status is non-zero if the helper is not running.
"""
import os
import socket
import sys

SOCKET_PATH = os.path.join(
    os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "copy0401-ibus-rime.sock")


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in ("toggle", "deploy", "query"):
        print("usage: ibus-rime-ctl toggle|deploy|query", file=sys.stderr)
        return 2
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(2)
        s.connect(SOCKET_PATH)
        s.sendall((sys.argv[1] + "\n").encode())
    except OSError as e:
        print(f"ibus-rime-ctl: {e}", file=sys.stderr)
        return 1
    finally:
        try:
            s.close()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
