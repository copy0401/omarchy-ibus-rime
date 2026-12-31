import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Ui

// Bar widget showing the Rime input mode (ㄓ/Ａ) through the IBus property API.
//
// IBus runs as a Wayland IM (ibus start --type wayland); ibus-ui-gtk3 owns the
// org.freedesktop.IBus.Panel name. A small Python helper (ibus_state.py) listens
// to the Rime engine's RegisterProperties / UpdateProperty broadcasts and
// GlobalEngineChanged on the daemon's private bus, and reports
// {"connected":bool,"mode":str} as JSON lines on stdout; the widget draws ㄓ
// for Chinese, Ａ for Rime ASCII mode, and … while IBus is down or Rime is
// under maintenance.
//
//   left click   - toggle Rime's ASCII mode via its InputMode property
//   right click  - open the Rime user directory
//   middle click - trigger the Rime engine's own "deploy" property, which
//                  rebuilds and reloads Rime in the running engine
//
// Related files outside this directory (see README.md for the full setup):
//   ~/.local/share/themes/Omarchy-IBus/gtk-3.0/gtk.css  active IBus GTK3 theme
//   ~/.local/lib/ibus-*.so                              compiled shims from assets/
//   ~/.local/bin/ibus, ~/.local/bin/ibus-setup          wrappers (LD_PRELOAD shims)
//   ~/.config/hypr/{autostart,hyprland,bindings}.lua    autostart / rules / Super+I
//   /etc/environment.d/99-ibus.conf, ~/.config/uwsm/env.d/50-omarchy-input-method
BarWidget {
  id: root
  moduleName: "copy0401.ibus-rime"

  // ---- State from the helper ------------------------------------------
  property string mode: "unknown"      // "chinese" | "ascii" | "disabled" | "unknown"
  property bool ibusConnected: false

  Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  readonly property bool isChinese: mode === "chinese"
  readonly property bool isDisabled: mode === "disabled"

  // ㄓ marks Rime Chinese mode; full-width Ａ marks Rime ASCII mode.
  // An ellipsis means IBus is unavailable or Rime is under maintenance.
  readonly property string labelText:
    (!ibusConnected || isDisabled) ? "…" : (isChinese ? "ㄓ" : "Ａ")

  readonly property string modeName: {
    if (!ibusConnected) return strings.t("ibus.off")
    if (isDisabled) return strings.t("ibus.maintenance")
    return isChinese ? strings.t("ibus.chinese") : strings.t("ibus.english")
  }
  readonly property string tooltipText: strings.t("ibus.tooltip").arg(modeName)

  readonly property string home: Quickshell.env("HOME") || "/home/cc"
  // Qt.resolvedUrl gives a file:// URL; Process wants a filesystem path.
  readonly property string helperPath:
    String(Qt.resolvedUrl("ibus_state.py")).replace(/^file:\/\//, "")

  // ---- Helper process -------------------------------------------------
  // One leader instance owns the IBus D-Bus connection and a UNIX socket;
  // any second instance (another monitor's bar) becomes a client that
  // mirrors the leader's state and forwards commands, so every bar shows
  // the same mode. The helper exits when the IBus daemon is not reachable;
  // retryTimer brings it back once the daemon appears.
  Process {
    id: watcher
    command: ["/usr/bin/python3", root.helperPath]
    running: true
    stdinEnabled: true

    stdout: SplitParser {
      onRead: data => {
        try {
          const obj = JSON.parse(data)
          if (typeof obj.mode === "string") root.mode = obj.mode
          if (typeof obj.connected === "boolean") root.ibusConnected = obj.connected
        } catch (e) { /* partial line; ignore */ }
      }
    }
    onExited: retryTimer.restart()
  }

  Timer {
    id: retryTimer
    interval: 3000
    repeat: false
    onTriggered: {
      if (!watcher.running) watcher.running = true
    }
  }

  // ---- Actions --------------------------------------------------------
  function toggleMode() {
    if (!watcher.running) { watcher.running = true; return }
    watcher.write("toggle\n")
  }

  function deployRime() {
    if (!watcher.running) { watcher.running = true; return }
    watcher.write("deploy\n")
  }

  function openRimeDir() {
    Quickshell.execDetached(["uwsm-app", "--", "xdg-open", root.home + "/.config/ibus/rime"])
  }

  // ---- Bar presentation ------------------------------------------------
  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: root.labelText
    fontFamily: Style.font.family
    fontSize: Style.font.caption
    horizontalMargin: 6
    dimmed: !root.ibusConnected || root.isDisabled
    tooltipText: root.tooltipText

    onPressed: function(mouseButton) {
      if (mouseButton === Qt.LeftButton) root.toggleMode()
      else if (mouseButton === Qt.MiddleButton) root.deployRime()
      else if (mouseButton === Qt.RightButton) root.openRimeDir()
    }
  }
}
