#!/usr/bin/env python3
"""Live IBus Rime state for the copy0401.ibus-rime bar widget.

IBus runs in Wayland mode (ibus start --type wayland -> ibus-ui-gtk3
--enable-wayland-im), and that panel already owns the org.freedesktop.IBus.Panel
name. So this helper is NOT a panel: it subscribes to the IBus engine's
property broadcasts on the daemon's private bus.

  * RegisterProperties / UpdateProperty from org.freedesktop.IBus.Engine are
    broadcast signals; they carry the Rime InputMode IBusProperty, whose icon
    tells Chinese (zh.png) from English (abc.png) and maintenance (disabled.png).
  * The active engine (GlobalEngineChanged) tells us whether Rime or the plain
    xkb keyboard is in use; everything except Rime counts as English.
  * toggle  - activate the Rime engine's InputMode IBusProperty, which
              flips Rime between Chinese and its own ascii (English) mode
              while keeping the global engine on rime
  * deploy  - call the running Rime engine's "deploy" IBusProperty, which
              restarts librime in process and reloads the freshly built data;
              then ping the engine until it reports a real InputMode again
              (ibus-rime leaves the Maintenance property set until the next
              key event / new session)
  * query   - re-emit the current state

The bar builds one widget per monitor, so one process becomes the leader (it
owns the IBus connection and a local UNIX socket); any other instance is a
client of that socket and mirrors the same state while forwarding commands.

Output: one JSON line per change: {"connected":bool,"mode":str}
  mode is "chinese" | "ascii" | "disabled" | "unknown".
"""

import fcntl
import json
import os
import socket
import subprocess
import sys
from pathlib import Path

RIME_USER_DIR = os.path.expanduser("~/.config/ibus/rime")
RIME_SHARED_DIR = "/usr/share/rime-data"
RIME_ENGINE = "rime"
RIME_BUS_NAME = "im.rime.Rime"  # well-known name ibus-engine-rime owns
PING_KEYVAL = 0xFFE1  # Shift_L: a modifier press that Rime ignores, used to
                      # make the engine refresh its property after a deploy
DEPLOY_POLL_MS = 500
DEPLOY_POLL_LIMIT = 120  # 60 s before giving up on the maintenance poll

SOCKET_PATH = os.path.join(
    os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "copy0401-ibus-rime.sock")
LOCK_PATH = SOCKET_PATH + ".lock"


def ibus_address():
    """Discover the daemon's private socket address (`ibus address`)."""
    try:
        out = subprocess.run(
            ["ibus", "address"], capture_output=True, text=True, timeout=3
        ).stdout.strip()
        return out or None
    except (OSError, subprocess.TimeoutExpired):
        return None


def prop_from_unpacked(t):
    """Turn one already-unpacked IBusProperty tuple into a dict."""
    if not isinstance(t, tuple) or len(t) < 10 or t[0] != "IBusProperty":
        return None
    label = t[4][2] if isinstance(t[4], tuple) and len(t[4]) > 2 else ""
    return {
        "key": t[2],
        "label": label,
        "icon": (t[5] or "").rsplit("/", 1)[-1],
        "state": int(t[9]),
    }


def props_from_registration(variant):
    """RegisterProperties carries an IBusPropList: ("IBusPropList", {}, [...])."""
    out = []
    try:
        t = variant.unpack()
    except Exception:
        return out
    if isinstance(t, tuple) and len(t) > 2 and t[0] == "IBusPropList":
        for item in (t[2] or []):
            prop = prop_from_unpacked(item)
            if prop:
                out.append(prop)
    return out


def prop_from_update(variant):
    try:
        return prop_from_unpacked(variant.unpack())
    except Exception:
        return None


def classify_input_mode(prop):
    """Map the Rime InputMode IBusProperty to a mode string."""
    if prop is None:
        return "unknown"
    icon = prop.get("icon", "")
    label = prop.get("label", "")
    if icon == "disabled.png" or label == "Maintenance":
        return "disabled"
    if icon == "abc.png":
        return "ascii"
    if icon == "zh.png":
        return "chinese"
    return "ascii" if label.strip().lower() == "abc" else ("chinese" if label else "unknown")


def add_watch(fd, condition, callback):
    from gi.repository import GLib
    channel = GLib.IOChannel.unix_new(fd)
    return GLib.io_add_watch(channel, condition, callback)


def deploy_rime_fallback():
    """Rebuild the Rime data files without involving the running engine."""
    try:
        subprocess.Popen(
            ["rime_deployer", "--build", RIME_USER_DIR, RIME_SHARED_DIR],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError:
        return False


def leader_main():
    from gi.repository import Gio, GLib

    addr = ibus_address()
    if not addr:
        return "no daemon"

    conn = Gio.DBusConnection.new_for_address_sync(
        addr,
        Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT
        | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION,
        None, None)

    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        try:
            os.unlink(SOCKET_PATH)
        except OSError:
            pass
        srv.bind(SOCKET_PATH)
    except OSError:
        srv.close()
        return "no socket"
    srv.listen(8)
    srv.setblocking(False)

    state = {"engine": "", "input_mode": None, "mode": "unknown",
             "line": json.dumps({"connected": True, "mode": "unknown"}),
             "engine_path": None, "engine_sender": None,
             "deploy_poll": 0, "poll_left": 0, "poll_ticks": 0,
             "deploy_seen_disabled": False}
    clients = set()
    loop = GLib.MainLoop()

    def emit():
        payload = (state["line"] + "\n").encode()
        try:
            sys.stdout.write(state["line"] + "\n")
            sys.stdout.flush()
        except OSError:
            pass
        dead = []
        for c in list(clients):
            try:
                c.sendall(payload)
            except OSError:
                dead.append(c)
        for c in dead:
            clients.discard(c)

    def recompute():
        if state["engine"] != RIME_ENGINE:
            mode = "ascii"
        else:
            mode = classify_input_mode(state["input_mode"])
            if mode == "unknown":
                mode = "chinese"
        if mode == "disabled":
            state["deploy_seen_disabled"] = True
        if mode == state["mode"] and state["line"]:
            return
        state["mode"] = mode
        state["line"] = json.dumps(
            {"connected": True, "mode": mode}, ensure_ascii=False)
        emit()

    def get_property(iface, name):
        r = conn.call_sync(
            "org.freedesktop.IBus", "/org/freedesktop/IBus",
            "org.freedesktop.DBus.Properties", "Get",
            GLib.Variant("(ss)", (iface, name)), None,
            Gio.DBusCallFlags.NONE, 1000, None)
        return r.unpack()[0]

    def read_engine():
        try:
            r = conn.call_sync(
                "org.freedesktop.IBus", "/org/freedesktop/IBus",
                "org.freedesktop.IBus", "GetGlobalEngine", None, None,
                Gio.DBusCallFlags.NONE, 1000, None)
            # returns a serialized IBusEngineDesc variant; first string is type,
            # third is the engine name (like "rime").
            t = r.unpack()[0]
            if isinstance(t, tuple) and len(t) > 2:
                return str(t[2])
        except Exception:
            pass
        try:
            return str(get_property("org.freedesktop.IBus", "GlobalEngine"))
        except Exception:
            return ""

    def set_engine(name):
        conn.call_sync(
            "org.freedesktop.IBus", "/org/freedesktop/IBus",
            "org.freedesktop.IBus", "SetGlobalEngine",
            GLib.Variant("(s)", (name,)), None,
            Gio.DBusCallFlags.NONE, 2000, None)

    def note_engine(sender, path):
        # Remember where the Rime engine object lives so deploy can call it.
        state["engine_sender"] = sender
        state["engine_path"] = path

    def on_register(c, sender, path, iface, member, params):
        note_engine(sender, path)
        props = props_from_registration(params.get_child_value(0))
        for p in props:
            if p["key"] == "InputMode":
                state["input_mode"] = p
        recompute()

    def on_update(c, sender, path, iface, member, params):
        note_engine(sender, path)
        p = prop_from_update(params.get_child_value(0))
        if p and p["key"] == "InputMode":
            state["input_mode"] = p
            recompute()

    def on_engine_changed(c, sender, path, iface, member, params):
        try:
            name = params.unpack()[0]
        except Exception:
            name = ""
        state["engine"] = str(name)
        if state["engine"] != RIME_ENGINE:
            state["input_mode"] = None
        recompute()

    for member, cb in (("RegisterProperties", on_register),
                       ("UpdateProperty", on_update)):
        conn.signal_subscribe(
            None, "org.freedesktop.IBus.Engine", member, None, None,
            Gio.DBusSignalFlags.NONE, cb)
    conn.signal_subscribe(
        None, "org.freedesktop.IBus", "GlobalEngineChanged", None, None,
        Gio.DBusSignalFlags.NONE, on_engine_changed)

    def engine_call(member, sig, value, timeout=5000):
        """Call a method on the active Rime engine object."""
        path = state.get("engine_path")
        if not path:
            return False
        dests = []
        for d in (state.get("engine_sender"), RIME_BUS_NAME):
            if d and d not in dests:
                dests.append(d)
        for dest in dests:
            try:
                conn.call_sync(
                    dest, path, "org.freedesktop.IBus.Engine", member,
                    GLib.Variant(sig, value), None,
                    Gio.DBusCallFlags.NONE, timeout, None)
                return True
            except Exception:
                continue
        return False

    def stop_deploy_poll():
        if state["deploy_poll"]:
            try:
                GLib.source_remove(state["deploy_poll"])
            except Exception:
                pass
            state["deploy_poll"] = 0

    def poll_after_deploy():
        state["deploy_poll"] = 0
        if state["poll_left"] <= 0:
            return False
        if state["deploy_seen_disabled"] and state["mode"] != "disabled":
            state["poll_left"] = 0
            return False
        state["poll_ticks"] += 1
        if not state["deploy_seen_disabled"] and state["poll_ticks"] > 10:
            # The engine never reported Maintenance; the deploy call failed
            # or finished before we saw it. No need to keep pinging.
            state["poll_left"] = 0
            return False
        state["poll_left"] -= 1
        # A modifier press makes ibus-rime recreate its (stale) session and
        # emit UpdateProperty with the real InputMode. Rime ignores it.
        engine_call("ProcessKeyEvent", "(uuu)", (PING_KEYVAL, 0, 0),
                    timeout=1500)
        state["deploy_poll"] = GLib.timeout_add(DEPLOY_POLL_MS, poll_after_deploy)
        return False

    def deploy_rime():
        # Use the engine's own "deploy" property: ibus_rime stops and restarts
        # librime in process, so the running engine picks up the rebuilt data.
        if state["engine"] == RIME_ENGINE and state.get("engine_path"):
            stop_deploy_poll()
            state["deploy_seen_disabled"] = False
            state["poll_ticks"] = 0
            if engine_call("PropertyActivate", "(su)", ("deploy", 0)):
                state["poll_left"] = DEPLOY_POLL_LIMIT
                state["deploy_poll"] = GLib.timeout_add(
                    DEPLOY_POLL_MS, poll_after_deploy)
                return True
        # No engine endpoint known yet: at least rebuild the files.
        return deploy_rime_fallback()

    def toggle_rime_ascii():
        # Keep the global engine on rime; use Rime's own InputMode property
        # to switch between Chinese and ascii mode. If some other global
        # engine is active, bring rime back first.
        if state["engine"] != RIME_ENGINE:
            try:
                set_engine(RIME_ENGINE)
            except Exception:
                pass
            return False
        if state.get("engine_path"):
            return engine_call("PropertyActivate", "(su)", ("InputMode", 0))
        # No engine endpoint seen yet (no focus-in yet): nothing to call.
        return False

    def handle(line):
        cmd = line.strip()
        if cmd == "toggle":
            toggle_rime_ascii()
        elif cmd == "deploy":
            deploy_rime()
        elif cmd == "query":
            recompute()

    def on_stdin(_ch, _cond):
        line = sys.stdin.readline()
        if not line:
            loop.quit()
            return False
        handle(line)
        return True

    add_watch(0, GLib.IOCondition.IN | GLib.IOCondition.HUP, on_stdin)

    def on_accept(_srv, _cond):
        try:
            c, _ = srv.accept()
        except OSError:
            return True
        c.setblocking(False)
        clients.add(c)
        try:
            c.sendall((state["line"] + "\n").encode())
        except OSError:
            clients.discard(c)
            return True

        def on_client(_ch, _cond, fd=c):
            try:
                data = c.recv(4096)
            except OSError:
                data = b""
            if not data:
                clients.discard(c)
                try:
                    c.close()
                except OSError:
                    pass
                return False
            for line in data.decode(errors="replace").splitlines():
                handle(line)
            return True

        add_watch(c.fileno(),
                  GLib.IOCondition.IN | GLib.IOCondition.HUP, on_client)
        return True

    add_watch(srv.fileno(), GLib.IOCondition.IN, on_accept)

    def on_closed(*_args):
        loop.quit()
        return True
    conn.connect("closed", on_closed)

    # Watch the active theme's colors.toml. Omarchy rewrites it near the start
    # of `omarchy theme set`, long before the theme-set hooks run. A periodic
    # mtime poll is more reliable than Gio.FileMonitor on this directory, so
    # poll every 500 ms and regenerate + restart IBus when it changes.
    THEME_COLORS = Path.home() / ".local/state/omarchy/current/theme/colors.toml"
    last_mtime = [0.0]
    theme_debounce = [0]

    def regenerate_theme():
        # Regenerate the IBus GTK3 theme first, so the restarted panel gets the
        # new colours in one cycle. Then restart IBus. This is the only restart
        # a theme switch needs: the later theme-set hook sees an unchanged file
        # and skips its own restart.
        try:
            gen = subprocess.run(
                [str(Path.home() /
                     ".config/omarchy/plugins/copy0401.ibus-rime/assets/"
                     "update-ibus-theme.py")],
                capture_output=True, text=True, timeout=30)
            changed = "unchanged" not in (gen.stdout or "")
        except OSError:
            changed = True
        try:
            subprocess.run(
                [str(Path.home() / ".local/bin/ibus-rime-ctl"), "restart"],
                capture_output=True, timeout=60)
        except OSError:
            pass
        theme_debounce[0] = 0
        return False

    def poll_theme():
        try:
            st = THEME_COLORS.stat()
            mtime = st.st_mtime_ns
        except OSError:
            return True
        if last_mtime[0] and mtime != last_mtime[0]:
            # Give Omarchy a moment to finish writing the file before restart.
            if not theme_debounce[0]:
                theme_debounce[0] = GLib.timeout_add(400, regenerate_theme)
        last_mtime[0] = mtime
        return True

    theme_poll = GLib.timeout_add(500, poll_theme)

    # Initial state: read the active engine and emit immediately.
    state["engine"] = read_engine()
    recompute()
    if state["mode"] == "unknown":
        emit()

    try:
        loop.run()
    finally:
        if theme_poll:
            GLib.source_remove(theme_poll)
        if theme_debounce[0]:
            GLib.source_remove(theme_debounce[0])
        try:
            srv.close()
        except OSError:
            pass
        try:
            os.unlink(SOCKET_PATH)
        except OSError:
            pass
    return None


def client_main():
    """A non-leader instance: mirror state and forward widget commands."""
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        sock.connect(SOCKET_PATH)
    except OSError:
        return "no leader"

    import threading

    def pump_stdin():
        for line in sys.stdin:
            if not line:
                break
            try:
                sock.sendall(line.encode())
            except OSError:
                break
        try:
            sock.shutdown(socket.SHUT_WR)
        except OSError:
            pass

    threading.Thread(target=pump_stdin, daemon=True).start()

    try:
        while True:
            data = sock.recv(4096)
            if not data:
                break
            sys.stdout.write(data.decode(errors="replace"))
            sys.stdout.flush()
    except OSError:
        pass
    finally:
        try:
            sock.close()
        except OSError:
            pass
    return None


def main():
    lock_fd = os.open(LOCK_PATH, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        # Another helper is the leader; mirror it.
        client_main()
        return 0

    try:
        leader_main()
    finally:
        os.close(lock_fd)
    return 0


if __name__ == "__main__":
    sys.exit(main())
