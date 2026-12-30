# IBus Rime for Omarchy

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md)

![IBus Rime preview](preview.png)

**GitHub repository:** `omarchy-ibus-rime`<br>
**Plugin ID:** `copy0401.ibus-rime`<br>
**Description:** “Remove all fcitx5 components and replace them with ibus-rime.”

An Omarchy / Hyprland integration for IBus and ibus-rime. It includes a bar widget for Rime’s Chinese/ASCII state, GTK3 candidate-window styling, and an installer for the input-method environment.

> The plugin has not been submitted to plugins.omarchy.org. This repository is being prepared for a future listing; no submission has been created.

## Features

- Bar state indicator: **ㄓ** for Rime Chinese mode, **Ａ** for Rime ASCII mode, and **…** while IBus is unavailable or Rime is deploying.
- Left click toggles Rime’s own `InputMode` property; it does not switch to a separate English engine.
- Right click opens `~/.config/ibus/rime`; middle click deploys Rime in the running engine.
- GTK3 candidate-window theme generated from the active Omarchy theme. Card, text, border, buttons and the selected-candidate highlight all derive from the current theme’s `colors.toml`; highlighted candidate and number text are always white, and the accent-derived highlight background is adjusted as needed to keep at least 4.5:1 WCAG contrast. Every candidate label carries the same 1px rounded frame so the highlighted one never changes size; unhighlighted frames use the card colour so they stay invisible while reserving the border.
- Three optional LD_PRELOAD shims for panel timing and candidate/preedit appearance.
- Vertical Rime candidate list enabled by default; set `RIME_VERTICAL=0` for horizontal candidates.
- English, Traditional Chinese, and Simplified Chinese widget strings.

## Requirements and dependencies

Target: Omarchy 4.5 / 4.6+ on Arch Linux with Hyprland, uwsm, Quickshell, and the `omarchy` CLI. The installed test system is Omarchy 4.6.3.

Required to run:

- `ibus`, `ibus-rime`, `librime`, and `librime-data`.
- System `/usr/bin/python3` with PyGObject (`gi`) for the bar-state helper and theme generator.
- GTK3 and Pango runtime libraries.

Required to build the shims:

- A C compiler (`cc`), `pkg-config` (`pkgconf` on Arch), GTK3 development files, and Pango development files.

Optional:

- `jq` hides the IBus tray icon in Omarchy’s `shell.json`.
- `pkexec` allows the installer to write `/etc/environment.d/99-ibus.conf` without running the whole installer as root. User-session environment settings are written either way.

The installer can install the IBus/Rime packages through `omarchy pkg add` (or `pacman` when the Omarchy CLI is unavailable). It removes the listed fcitx5 packages by default; use `--keep-fcitx5` to retain them. Review `install.sh` before running: it first asks for confirmation, then changes input-method environment and Hyprland settings, creates timestamped backups, and restarts IBus. `--yes` skips only the installer's confirmation prompt.

## Install

From the GitHub repository:

```bash
omarchy plugin add https://github.com/copy0401/omarchy-ibus-rime.git --enable
cd ~/.config/omarchy/plugins/copy0401.ibus-rime
./install.sh
```

Or clone and install manually:

```bash
git clone https://github.com/copy0401/omarchy-ibus-rime.git
cd omarchy-ibus-rime
./install.sh
```

Common options:

```bash
./install.sh --no-packages        # Do not install/remove packages; still builds and configures
./install.sh --keep-fcitx5        # Keep fcitx5 packages installed
./install.sh --yes                # Accept the documented changes without an interactive prompt
RIME_VERTICAL=0 ./install.sh      # Use horizontal Rime candidates
./install.sh --uninstall          # Remove integration; retain IBus packages and Rime user data
./install.sh --uninstall --purge-packages
```

`--no-packages` does not mean “build only”: it still writes configuration, installs the widget and wrappers, and restarts IBus. To only compile the shims, use the commands in [Build](#build-the-shims). When upgrading from the previous `cc.ibus-rime` ID, the installer replaces its managed settings and retires that old shell plugin after enabling this one.

## Build the shims

The widget itself is QML and needs no compilation. The helper is Python. `install.sh` builds these three C shims automatically:

```bash
mkdir -p ~/.local/lib
cc -shared -fPIC -O2 -Wall -Wextra \
  -o ~/.local/lib/ibus-low-latency.so assets/ibus-low-latency.c -ldl
cc -shared -fPIC -O2 -Wall -Wextra \
  -o ~/.local/lib/ibus-rime-no-bg.so assets/ibus-rime-no-bg.c -ldl
cc -shared -fPIC -O2 -Wall -Wextra \
  -o ~/.local/lib/ibus-candidate-round.so assets/ibus-candidate-round.c \
  $(pkg-config --cflags --libs gtk+-3.0 pango)
```

The installer creates `~/.local/bin/ibus`, which preloads the shims before executing `/usr/bin/ibus`. The low-latency shim clamps IBus GTK3’s cancellable Wayland panel timers from **100ms to 5ms** for maximum responsiveness. This can expose intermediate states and cause candidate-window flicker when a composition is immediately cleared. Set `PANEL_WAYLAND_DEBOUNCE_MS` to `100` in `assets/ibus-low-latency.c` if stability is preferred.

## Use

- **ㄓ** means Rime Chinese mode; **Ａ** means Rime ASCII mode; **…** means IBus is unavailable or Rime is deploying.
- **Left click** the widget to toggle Chinese/ASCII inside Rime. The global IBus engine stays `rime`.
- **Right click** opens the Rime user directory.
- **Middle click** deploys and reloads Rime in the running engine.
- **Super+I** also toggles Rime Chinese/ASCII mode.
- **Super+Shift+I** restarts the whole IBus stack (daemon, panel, and the Rime engine). It is a manual escape hatch when typing stops for another reason (an IBus hiccup, a crashed engine, a bad update); theme switches no longer need it because the shim hot-reloads the candidate theme.
- Open **Settings → Keyboard → Input method** to launch `ibus-setup`.

The installer configures IBus to start with `ibus start --type wayland`, writes IBus environment variables, sets vertical candidates by default, generates the GTK3 theme, and adds managed Hyprland configuration blocks. Environment changes may require logging out and back in.

## What the installer changes

The installer backs up files it edits with `.bak.<timestamp>`. The main locations are:

- `~/.config/omarchy/plugins/copy0401.ibus-rime/` and the Omarchy shell plugin/bar configuration.
- `~/.local/lib/ibus-*.so`, `~/.local/bin/ibus`, `~/.local/bin/ibus-setup`, and `~/.local/bin/ibus-rime-ctl`.
- Hyprland autostart, window rules, and the `Super+I` binding; uwsm input-method environment settings.
- `/etc/environment.d/99-ibus.conf` when permissions allow (otherwise the installer warns and retains the user-session settings).
- `~/.local/share/themes/Omarchy-IBus/` and a theme-set hook. The hook regenerates the GTK3 theme when the Omarchy theme changes. The candidate-round shim watches the CSS file and hot-reloads it, so a theme switch never restarts IBus and never interrupts live input. The bar helper also watches the active theme's `colors.toml` and regenerates the CSS promptly, without restarting IBus. Old hook backups are moved to `~/.config/omarchy/hooks/.backups/`, because Omarchy executes every file in `theme-set.d` on each theme switch and a stale backup could otherwise restart IBus.
- `~/.config/ibus/rime/ibus_rime.custom.yaml` for vertical candidates.

The installer does not remove `~/.config/ibus/rime/` or user dictionaries. By default it removes fcitx5 packages, but keeps `librime` and `librime-data`.

## Validation

```bash
omarchy plugin validate ~/.config/omarchy/plugins/copy0401.ibus-rime
qmllint -I "$OMARCHY_PATH/shell" ~/.config/omarchy/plugins/copy0401.ibus-rime/*.qml
omarchy-shell shell rescanPlugins
omarchy plugin list --json
```

Confirm the IBus stack and shim load with:

```bash
ibus engine
pgrep -a -f 'ibus-ui-gtk3|ibus-engine-rime|ibus-daemon'
grep -o ibus-low-latency.so /proc/$(pgrep -x ibus-ui-gtk3)/maps
```

## Remove

From the installed plugin directory:

```bash
cd ~/.config/omarchy/plugins/copy0401.ibus-rime
./install.sh --uninstall
```

This removes the plugin integration, wrappers, shims, generated theme, and managed configuration. It keeps IBus/Rime packages and `~/.config/ibus/rime/` user data. To also remove the `ibus` and `ibus-rime` packages, use `./install.sh --uninstall --purge-packages`. The purge option does not remove `librime` or `librime-data`.

To retain the packages but remove only the widget from the Omarchy shell, use:

```bash
omarchy plugin remove copy0401.ibus-rime
```

## License

MIT. See [LICENSE](LICENSE).
