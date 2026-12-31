# IBus Rime for Omarchy (slim)

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md)

**GitHub repository:** `omarchy-ibus-rime` (`dev` branch)<br>
**Plugin ID:** `copy0401.ibus-rime`

An Omarchy / Hyprland integration for IBus and ibus-rime: a bar widget for
Rime's Chinese/ASCII state and an installer for the input-method environment.
**No** candidate-window theming — the candidate window follows the stock GTK
appearance. One optional latency shim (`ibus-low-latency`) clamps the IBus
GTK3 Wayland candidate-panel debounce from 100 ms to 5 ms so the popup appears
right after the first keypress; remove the preload from `~/.local/bin/ibus`
if you ever see intermediate-state flicker. Chinese input is completely
unaffected either way.

> `dev` is the slimmed-down branch; `main` keeps the theming and shim features.

## Repository layout

```
omarchy-ibus-rime/
├── manifest.json            Omarchy plugin manifest (bar-widget entry point
│                            → BarWidget.qml)
├── BarWidget.qml            Bar widget: draws ㄓ / Ａ / … from the helper's
│                            JSON lines; left click toggles, right click opens
│                            the Rime user directory, middle click deploys
├── ibus_state.py            State helper. One "leader" instance connects to
│                            the IBus daemon's private bus, tracks the Rime
│                            InputMode property, serves toggle/deploy/query
│                            over a UNIX socket; further instances mirror it
├── install.sh               Installer/uninstaller: packages, wrappers, env
│                            vars, Hyprland blocks, menu override; backs up
│                            edited files
├── assets/
│   ├── ibus-rime-ctl.py     Installed as ~/.local/bin/ibus-rime-ctl;
│   │                        toggle|deploy|query the running helper, or
│   │                        restart the whole IBus stack
│   └── ibus-low-latency.c   Optional LD_PRELOAD shim, built to
│                            ~/.local/lib and preloaded by ~/.local/bin/ibus:
│                            clamps the 100 ms candidate-panel debounce
│                            timers (ui/gtk3/candidatepanel.vala) to 5 ms
├── i18n/                    Widget strings: en.json, zh-TW.json, zh-CN.json
├── README.md / README.zh-TW.md / README.zh-CN.md
├── preview.png              Marketplace screenshot
├── MARKETPLACE_SUBMISSION.md
├── LICENSE                  MIT
└── .gitignore
```

Files created by `install.sh`:

```
~/.local/bin/ibus-rime-ctl                          control command
~/.local/bin/ibus                                   thin wrapper over /usr/bin/ibus
~/.local/bin/ibus-setup                             wrapper forcing system python
~/.config/omarchy/plugins/copy0401.ibus-rime/       the enabled plugin copy
$XDG_RUNTIME_DIR/copy0401-ibus-rime.sock            helper control socket
```

## Features

- Bar state indicator: **ㄓ** Chinese mode, **Ａ** ASCII mode, **…** IBus down or Rime deploying.
- Left click toggles Chinese/ASCII through Rime's own `InputMode` property; the global engine stays `rime`.
- Right click opens `~/.config/ibus/rime`; middle click deploys Rime.
- **Super+I** toggles Chinese/ASCII; **Super+Shift+I** restarts the IBus stack.
- Vertical candidate list by default (`RIME_VERTICAL=0` for horizontal).
- Widget strings in English, Traditional Chinese, and Simplified Chinese.

## Requirements

- Omarchy 4.5 / 4.6+ (Hyprland, uwsm, Quickshell, the `omarchy` CLI).
- `ibus`, `ibus-rime`, `librime`, `librime-data` (the installer can add them).
- System `/usr/bin/python3` with PyGObject (`gi`).
- To rebuild the latency shim: `cc` (dev files not needed; `-ldl` only).

## Install

```bash
omarchy plugin add https://github.com/copy0401/omarchy-ibus-rime.git --enable
cd ~/.config/omarchy/plugins/copy0401.ibus-rime
./install.sh
```

Common options:

```bash
./install.sh --no-packages        # skip package installation/removal
./install.sh --keep-fcitx5        # keep fcitx5 packages
./install.sh --yes                # skip the confirmation prompt
RIME_VERTICAL=0 ./install.sh      # horizontal candidates
./install.sh --uninstall          # remove the integration, keep packages and data
./install.sh --uninstall --purge-packages
```

## What the installer changes

- `~/.config/omarchy/plugins/copy0401.ibus-rime/` and the Omarchy shell plugin/bar configuration.
- `~/.local/bin/ibus` (preload wrapper), `ibus-setup`, `ibus-rime-ctl`.
- Hyprland autostart, window rules, the `Super+I` binding.
- `~/.config/ibus/rime/ibus_rime.custom.yaml` (vertical candidates).
- **Removes** `GTK_IM_MODULE`/`QT_IM_MODULE`/`XMODIFIERS`/`SDL_IM_MODULE`/`GLFW_IM_MODULE`/`INPUT_METHOD` from `/etc/environment.d/99-ibus.conf` and `~/.config/uwsm/env.d/` (written by earlier versions): Wayland-mode IBus needs none of them. GTK and Qt apps use the native Wayland `text-input` protocol, and Hyprland forwards to IBus over the `input-method-v2` protocol. Setting those variables would only push apps onto the legacy IM-module paths.

Uninstalling also cleans up leftovers from earlier (`main`-branch) installs:
the shims (`~/.local/lib/ibus-*.so`), the generated theme
(`~/.local/share/themes/Omarchy-IBus/`), the theme hook, and the related
gsettings keys. It never removes `~/.config/ibus/rime/` user data; fcitx5
packages are removed by default, `librime` is kept.

## Remove

```bash
cd ~/.config/omarchy/plugins/copy0401.ibus-rime
./install.sh --uninstall
```

## License

MIT. See [LICENSE](LICENSE).
