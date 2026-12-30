#!/usr/bin/python3
"""Control the running copy0401.ibus-rime integration.

Usage: ibus-rime-ctl toggle|deploy|query|restart

  toggle / deploy / query
      forwarded to the running helper over its UNIX socket
      ($XDG_RUNTIME_DIR/copy0401-ibus-rime.sock). State updates are broadcast
      to connected clients and the bar widget.
  restart
      restarts the whole IBus stack (daemon, Wayland panel and the Rime
      engine) and is the reliable way to re-enable typing after a broken
      IBus. It never touches the helper or Rime user data.
"""
import os
import socket
import subprocess
import sys
import time

SOCKET_PATH = os.path.join(
    os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "copy0401-ibus-rime.sock")

IBUS_WRAPPER = os.path.expanduser("~/.local/bin/ibus")
IBUS_BIN = IBUS_WRAPPER if os.path.isfile(IBUS_WRAPPER) else "ibus"


def _run(args, **kw):
    return subprocess.run(args, capture_output=True, text=True, timeout=10,
                          **kw)


def restart_ibus() -> int:
    """Stop every ibus process, start a fresh Wayland session, and make sure
    the Rime engine is active again. Returns 0 on success."""
    try:
        _run(["pkill", "-x", "ibus-engine-rime"])
        _run(["pkill", "-x", "ibus-ui-gtk3"])
        time.sleep(0.3)
        _run(["pkill", "-x", "ibus-daemon"])
    except (OSError, subprocess.TimeoutExpired):
        pass
    time.sleep(0.8)

    proc = subprocess.Popen(
        [IBUS_BIN, "start", "--type", "wayland"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        start_new_session=True)
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass

    for _ in range(30):
        if _run(["pgrep", "-x", "ibus-ui-gtk3"]).returncode == 0:
            break
        time.sleep(0.2)
    for _ in range(15):
        if _run([IBUS_BIN, "engine", "rime"]).returncode == 0:
            break
        time.sleep(0.2)
    return 0


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: ibus-rime-ctl toggle|deploy|query|restart",
              file=sys.stderr)
        return 2
    cmd = sys.argv[1]
    if cmd == "restart":
        return restart_ibus()
    if cmd not in ("toggle", "deploy", "query"):
        print("usage: ibus-rime-ctl toggle|deploy|query|restart",
              file=sys.stderr)
        return 2
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(2)
        s.connect(SOCKET_PATH)
        s.sendall((cmd + "\n").encode())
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
