#!/bin/bash
# Install / configure IBus + ibus-rime and the copy0401.ibus-rime Omarchy plugin.
#
# The plugin folder can be cloned anywhere; by default it installs to
# ~/.config/omarchy/plugins/copy0401.ibus-rime unless run from there already.
#
# Usage:
#   ./install.sh                 # full install (packages + configs + plugin)
#   ./install.sh --no-packages   # skip package installation/removal
#   ./install.sh --keep-fcitx5   # do not remove fcitx5 packages
#   ./install.sh --yes           # confirm the documented install/config changes
#   ./install.sh --uninstall     # remove configs/plugin (keeps packages, Rime data)
#   ./install.sh --uninstall --purge-packages
#
# Safe to re-run. Existing files are backed up with .bak.<timestamp>.

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PLUGIN_ID="copy0401.ibus-rime"
PLUGIN_DIR="$HOME/.config/omarchy/plugins/$PLUGIN_ID"
THEME_NAME="Omarchy-IBus"
THEME_DIR="$HOME/.local/share/themes/$THEME_NAME"
SHIM_DIR="$HOME/.local/lib"
BIN_DIR="$HOME/.local/bin"
STAMP="$(date +%Y%m%d-%H%M%S)"

NO_PACKAGES=0
KEEP_FCITX5=0
UNINSTALL=0
PURGE_PACKAGES=0
ASSUME_YES=0

for arg in "$@"; do
  case "$arg" in
    --no-packages) NO_PACKAGES=1 ;;
    --keep-fcitx5) KEEP_FCITX5=1 ;;
    --uninstall) UNINSTALL=1 ;;
    --purge-packages) PURGE_PACKAGES=1 ;;
    --yes) ASSUME_YES=1 ;;
    -h|--help)
      sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'
      exit 0 ;;
    *) echo "Unknown option: $arg" >&2; exit 2 ;;
  esac
done

say() { printf ':: %s\n' "$*"; }
warn() { printf '!! %s\n' "$*" >&2; }
die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

confirm_install() {
  [ "$ASSUME_YES" = 1 ] && return 0
  [ -t 0 ] || die "Installation changes system/user configuration; rerun interactively or pass --yes"

  say "This will install the IBus/Rime integration and modify input-method, Hyprland, Omarchy shell, and GTK theme settings. Existing files are backed up."
  if [ "$NO_PACKAGES" = 0 ] && [ "$KEEP_FCITX5" = 0 ]; then
    say "The default package step also removes the listed fcitx5 packages (librime and librime-data are kept)."
  elif [ "$NO_PACKAGES" = 0 ]; then
    say "The package step keeps fcitx5 because --keep-fcitx5 was specified."
  else
    say "Package installation/removal is skipped because --no-packages was specified."
  fi
  read -r -p "Continue? [y/N] " answer
  case "$answer" in
    y|Y|yes|YES) ;;
    *) die "Installation cancelled" ;;
  esac
}

backup_file() {
  local path="$1"
  if [ -e "$path" ] && [ ! -e "$path.bak.$STAMP" ]; then
    cp -a "$path" "$path.bak.$STAMP"
  fi
}

# Replace a marked block in a file, or append it. Markers use the comment
# syntax of the target file: '--' for .lua, '#' otherwise (.conf/.env/.sh).
# Using '#' in a .lua file is a Lua syntax error, so the marker must match.
upsert_block() {
  local file="$1" content="$2"
  local marker="#"
  [[ "$file" == *.lua ]] && marker="--"
  mkdir -p "$(dirname "$file")"
  [ -f "$file" ] || : > "$file"
  backup_file "$file"
  /usr/bin/python3 - "$file" "$PLUGIN_ID" "$content" "$marker" <<'PY'
import sys
from pathlib import Path
path, tag, content, marker = Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
start = f"{marker} >>> {tag} >>>\n"
end = f"{marker} <<< {tag} <<<\n"
text = path.read_text() if path.exists() else ""
if start in text and end in text:
    before = text.split(start, 1)[0]
    after = text.split(end, 1)[1]
    new = before + start + content + end + after
else:
    if text and not text.endswith("\n"):
        text += "\n"
    new = text + "\n" + start + content + end
path.write_text(new)
PY
}

remove_block() {
  local file="$1" tag="${2:-$PLUGIN_ID}"
  [ -f "$file" ] || return 0
  local marker="#"
  [[ "$file" == *.lua ]] && marker="--"
  if grep -Fq -- "$marker >>> $tag >>>" "$file"; then
    backup_file "$file"
  fi
  /usr/bin/python3 - "$file" "$tag" "$marker" <<'PY'
import sys
from pathlib import Path
path, tag, marker = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
start = f"{marker} >>> {tag} >>>\n"
end = f"{marker} <<< {tag} <<<\n"
text = path.read_text()
if start in text and end in text:
    before = text.split(start, 1)[0]
    after = text.split(end, 1)[1]
    path.write_text((before.rstrip() + "\n" + after.lstrip()).lstrip("\n"))
PY
}

install_packages() {
  if command -v omarchy >/dev/null 2>&1; then
    say "Installing ibus / ibus-rime via omarchy pkg add"
    omarchy pkg add ibus ibus-rime librime librime-data
  else
    say "Installing ibus / ibus-rime via pacman"
    sudo pacman -S --needed --noconfirm ibus ibus-rime librime librime-data
  fi
}

remove_fcitx5() {
  if [ "$KEEP_FCITX5" = 1 ]; then
    say "Keeping fcitx5 packages (--keep-fcitx5)"
    return 0
  fi
  if command -v omarchy >/dev/null 2>&1; then
    say "Removing fcitx5 packages via omarchy pkg drop"
    omarchy pkg drop fcitx5 fcitx5-chewing-fuzzy fcitx5-chinese-addons \
      fcitx5-configtool fcitx5-gtk fcitx5-hangul fcitx5-mozc fcitx5-qt \
      fcitx5-rime fcitx5-table-extra libchewing libime || true
  else
    say "Removing fcitx5 packages via pacman"
    local pkgs=()
    for p in fcitx5 fcitx5-chewing-fuzzy fcitx5-chinese-addons \
             fcitx5-configtool fcitx5-gtk fcitx5-hangul fcitx5-mozc \
             fcitx5-qt fcitx5-rime fcitx5-table-extra libchewing libime; do
      pacman -Q "$p" >/dev/null 2>&1 && pkgs+=("$p")
    done
    [ "${#pkgs[@]}" -gt 0 ] && sudo pacman -Rns --noconfirm "${pkgs[@]}" || true
  fi
  systemctl --user disable --now omarchy-fcitx5.service >/dev/null 2>&1 || true
}

install_shims() {
  say "Building LD_PRELOAD shims"
  mkdir -p "$SHIM_DIR"
  cc -shared -fPIC -O2 -Wall -Wextra \
    -o "$SHIM_DIR/ibus-low-latency.so" "$HERE/assets/ibus-low-latency.c" -ldl
  cc -shared -fPIC -O2 -Wall -Wextra \
    -o "$SHIM_DIR/ibus-rime-no-bg.so" "$HERE/assets/ibus-rime-no-bg.c" -ldl
  cc -shared -fPIC -O2 -Wall -Wextra \
    -o "$SHIM_DIR/ibus-candidate-round.so" \
    "$HERE/assets/ibus-candidate-round.c" \
    $(pkg-config --cflags --libs gtk+-3.0 pango)

  mkdir -p "$BIN_DIR"
  backup_file "$BIN_DIR/ibus"
  cat > "$BIN_DIR/ibus" <<'EOF'
#!/bin/sh
# Preload IBus shims:
#  - low-latency: clamp IBus GTK3's cancellable Wayland debounce to 5ms
#  - rime-no-bg: use the card color instead of ibus-rime's #d4d4d4 preedit bg
#  - candidate-round: draw the selected candidate highlight via CSS (rounded)
for name in ibus-low-latency.so ibus-rime-no-bg.so ibus-candidate-round.so; do
    SHIM="$HOME/.local/lib/$name"
    if [ -f "$SHIM" ]; then
        export LD_PRELOAD="$SHIM${LD_PRELOAD:+:$LD_PRELOAD}"
    fi
done
exec /usr/bin/ibus "$@"
EOF
  chmod +x "$BIN_DIR/ibus"

  backup_file "$BIN_DIR/ibus-setup"
  cat > "$BIN_DIR/ibus-setup" <<'EOF'
#!/bin/sh
# Force the system python (with PyGObject) instead of a PATH shim such as mise.
exec env PYTHON=/usr/bin/python3 /usr/bin/ibus-setup "$@"
EOF
  chmod +x "$BIN_DIR/ibus-setup"

  install -m 755 "$HERE/assets/ibus-rime-ctl.py" "$BIN_DIR/ibus-rime-ctl"
}

install_env() {
  say "Writing IBus environment variables"
  local env_content
  env_content=$(cat <<'EOF'
GTK_IM_MODULE=wayland
QT_IM_MODULES=wayland;ibus
QT_IM_MODULE=ibus
XMODIFIERS=@im=ibus
SDL_IM_MODULE=ibus
GLFW_IM_MODULE=ibus
INPUT_METHOD=ibus
EOF
)
  local system_env="/etc/environment.d/99-ibus.conf"
  if [ -w /etc/environment.d ] || [ -e "$system_env" ] && [ -w "$system_env" ]; then
    printf '%s\n' "$env_content" > "$system_env"
  elif [ ! -e "$system_env" ] || ! cmp -s <(printf '%s\n' "$env_content") "$system_env" 2>/dev/null; then
    if [ "$(id -u)" = 0 ]; then
      mkdir -p /etc/environment.d
      printf '%s\n' "$env_content" > "$system_env"
    elif command -v pkexec >/dev/null 2>&1; then
      say "Writing $system_env (needs admin)"
      mkdir -p /tmp/opencode
      local tmp; tmp="$(mktemp)"
      printf '%s\n' "$env_content" > "$tmp"
      pkexec install -Dm644 "$tmp" "$system_env" || warn "Could not write $system_env; user uwsm env is still installed"
      rm -f "$tmp"
    else
      warn "Could not write $system_env (no root); user uwsm env is still installed"
    fi
  fi

  local uwsm_env="$HOME/.config/uwsm/env.d/50-omarchy-input-method"
  remove_block "$uwsm_env" "cc.ibus-rime"
  # Drop old unmarked IBus exports/comments from earlier manual setups before
  # adding the managed block, so variables are not duplicated.
  if [ -f "$uwsm_env" ]; then
    /usr/bin/python3 - "$uwsm_env" <<'PY'
import re, sys
from pathlib import Path
p = Path(sys.argv[1])
text = p.read_text()
keys = ("GTK_IM_MODULE", "QT_IM_MODULES", "QT_IM_MODULE", "XMODIFIERS",
        "SDL_IM_MODULE", "GLFW_IM_MODULE", "INPUT_METHOD")
out = []
for line in text.splitlines():
    if line.lstrip().startswith("#") and "Input method framework: IBus" in line:
        continue
    m = re.match(r'\s*export\s+(\w+)=', line)
    if m and m.group(1) in keys:
        continue
    out.append(line)
p.write_text("\n".join(out).rstrip() + "\n")
PY
  fi
  upsert_block "$uwsm_env" \
"export GTK_IM_MODULE=wayland
export QT_IM_MODULES=\"wayland;ibus\"
export QT_IM_MODULE=ibus
export XMODIFIERS=@im=ibus
export SDL_IM_MODULE=ibus
export GLFW_IM_MODULE=ibus
export INPUT_METHOD=ibus
"
}

install_hypr() {
  say "Writing Hyprland autostart / window rule / keybindings"
  local autostart="$HOME/.config/hypr/autostart.lua"
  local hyprland="$HOME/.config/hypr/hyprland.lua"
  local bindings="$HOME/.config/hypr/bindings.lua"

  # Migrate the previous plugin ID's managed configuration blocks.
  remove_block "$autostart" "cc.ibus-rime"
  remove_block "$hyprland" "cc.ibus-rime"
  remove_block "$bindings" "cc.ibus-rime"

  # Remove old unmarked copies/comments from earlier manual setups before
  # adding the managed block.
  if [ -f "$autostart" ]; then
    /usr/bin/python3 - "$autostart" <<'PY'
import sys
from pathlib import Path
p = Path(sys.argv[1])
lines = p.read_text().splitlines()
out = []
skip_comment = 0
for line in lines:
    if line.startswith("-- IBus in Wayland mode:"):
        skip_comment = 4
        continue
    if skip_comment > 0:
        if line.startswith("--"):
            skip_comment -= 1
            continue
        skip_comment = 0
    if line.strip() == 'o.exec_on_start("ibus start --type wayland")':
        continue
    out.append(line)
p.write_text("\n".join(out).rstrip() + "\n")
PY
  fi
  upsert_block "$autostart" \
'o.exec_on_start("ibus start --type wayland")
'

  if [ -f "$hyprland" ]; then
    /usr/bin/python3 - "$hyprland" <<'PY'
import sys
from pathlib import Path
p = Path(sys.argv[1])
lines = p.read_text().splitlines()
out = []
skip_comment = 0
for line in lines:
    if line.startswith("-- IBus candidate/menu windows"):
        skip_comment = 4
        continue
    if skip_comment > 0:
        if line.startswith("--"):
            skip_comment -= 1
            continue
        skip_comment = 0
    if line.strip().startswith('o.window("(ibus|IBus|org\\\\.freedesktop\\\\.IBus)"'):
        continue
    out.append(line)
p.write_text("\n".join(out).rstrip() + "\n")
PY
  fi
  upsert_block "$hyprland" \
'o.window("(ibus|IBus|org\\.freedesktop\\.IBus)", { float = true, no_focus = true })
'
  # If this machine already has the old hand-written IBus block, strip it so
  # it does not override the managed block below.
  if [ -f "$bindings" ] && grep -q 'SUPER + I' "$bindings"; then
    backup_file "$bindings"
    /usr/bin/python3 - "$bindings" <<'PY'
import re
import sys
from pathlib import Path
p = Path(sys.argv[1])
s = p.read_text()
s = re.sub(r'\n?-- IBus Rime toggle[^\n]*\n(?:hl\.unbind\("SUPER \+ I"\)\n|hl\.unbind\("SUPER \+ SHIFT \+ I"\)\n|o\.bind\("SUPER \+ I"[^\n]*\n)+', '\n', s)
p.write_text(s.lstrip('\n'))
PY
  fi
  upsert_block "$bindings" \
'hl.unbind("SUPER + I")
hl.unbind("SUPER + SHIFT + I")
o.bind("SUPER + I", "Rime Chinese/ASCII toggle", "ibus-rime-ctl toggle")
o.bind("SUPER + SHIFT + I", "IBus restart", "ibus-rime-ctl restart")
'
}

install_theme() {
  say "Generating IBus theme from active Omarchy theme"
  "$HERE/assets/update-ibus-theme.py"
  gsettings set org.freedesktop.ibus.panel custom-theme "$THEME_NAME"
  gsettings set org.freedesktop.ibus.panel use-custom-theme true
  gsettings set org.freedesktop.ibus.panel use-custom-font false

  # Keep the IBus theme in sync on future theme changes. The candidate-round
  # shim hot-reloads the CSS file, so no IBus restart is needed on a theme
  # switch. The helper also regenerates the CSS when colors.toml changes.
  local hooks_dir="$HOME/.config/omarchy/hooks/theme-set.d"
  local hooks_bak="$HOME/.config/omarchy/hooks/.backups"
  mkdir -p "$hooks_dir" "$hooks_bak"
  # Omarchy runs every file in theme-set.d on each theme switch, so stale
  # .bak.* hook copies (which used to restart IBus) must never stay there.
  # Move any leftovers out of the live directory before installing ours.
  find "$hooks_dir" -maxdepth 1 -name '*.bak.*' -exec mv -f {} "$hooks_bak/" \; 2>/dev/null || true
  backup_file "$hooks_dir/50-ibus-theme"
  # Move the backup outside the hook directory too.
  mv -f "$hooks_dir/50-ibus-theme.bak."* "$hooks_bak/" 2>/dev/null || true
  cat > "$hooks_dir/50-ibus-theme" <<EOF
#!/bin/bash
# Regenerate the IBus candidate theme after an Omarchy theme change.
# The candidate-round shim watches gtk.css and hot-reloads it, so no IBus
# restart is needed (restarting would drop live input for a few seconds).
"$PLUGIN_DIR/assets/update-ibus-theme.py" >/dev/null 2>&1 || true
EOF
  chmod +x "$hooks_dir/50-ibus-theme"
}

install_menu() {
  say "Overriding Omarchy menu input method entry"
  local menu="$HOME/.config/omarchy/extensions/omarchy-menu.jsonc"
  backup_file "$menu"
  /usr/bin/python3 - "$menu" <<'PY'
import json
import re
import sys
from pathlib import Path

path = Path(sys.argv[1])
raw = path.read_text() if path.exists() else ""
encoding_icon = "\uf11c"
entry = {
    "icon": encoding_icon,
    "label": "輸入法",
    "action": 'setsid -f "$HOME/.local/bin/ibus-setup" >/dev/null 2>&1 < /dev/null',
}

def strip_jsonc(text):
    s = re.sub(r'^\s*//[^\n]*(\n|$)', '', text, flags=re.M)
    s = re.sub(r',(\s*[}\]])', r'\1', s)
    return s

data = {}
if raw.strip():
    try:
        stripped = strip_jsonc(raw)
        if stripped.strip():
            data = json.loads(stripped)
    except Exception:
        data = {}
if not isinstance(data, dict):
    data = {}
data["setup.keyboard.input-methods"] = entry
path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
PY
}

install_plugin() {
  say "Installing plugin into $PLUGIN_DIR"
  if [ "$HERE" != "$PLUGIN_DIR" ]; then
    mkdir -p "$PLUGIN_DIR"
    find "$HERE" -mindepth 1 -maxdepth 1 ! -name .git -exec cp -a {} "$PLUGIN_DIR/" \;
  fi
  chmod +x "$PLUGIN_DIR/assets/update-ibus-theme.py"
  if command -v omarchy >/dev/null 2>&1; then
    omarchy plugin validate "$PLUGIN_DIR" >/dev/null
    say "Enabling plugin on the bar"
    omarchy plugin enable "$PLUGIN_ID" >/dev/null 2>&1 || omarchy bar put "$PLUGIN_ID" --section right || true
    # Retire the previous local ID after the replacement is registered.
    omarchy plugin disable cc.ibus-rime >/dev/null 2>&1 || true
    omarchy plugin remove cc.ibus-rime --yes >/dev/null 2>&1 || true
  fi

  # Hide the ibus-ui-gtk3 tray icon in shell.json if jq is available.
  local shell_json="$HOME/.config/omarchy/shell.json"
  if [ -f "$shell_json" ] && command -v jq >/dev/null 2>&1; then
    backup_file "$shell_json"
    local tmp; tmp="$(mktemp)"
    jq '
      (.bar.layout.right[]? | select(.id == "omarchy.tray") | .hidden) as $h
      | if $h == null then .
        elif ($h | index("ibus-ui-gtk3")) then .
        else (.bar.layout.right[]? | select(.id == "omarchy.tray") | .hidden) += ["ibus-ui-gtk3"]
        end
    ' "$shell_json" > "$tmp" && mv "$tmp" "$shell_json"
  fi
}

configure_rime_vertical() {
  # Optional: vertical candidate list. Controlled by RIME_VERTICAL=0/1,
  # default 1 (vertical). Writes ~/.config/ibus/rime/ibus_rime.custom.yaml.
  local vertical="${RIME_VERTICAL:-1}"
  local dir="$HOME/.config/ibus/rime"
  if [ "$vertical" = "0" ]; then
    say "Setting Rime candidates to horizontal"
    mkdir -p "$dir"
    if [ -f "$dir/ibus_rime.custom.yaml" ]; then
      backup_file "$dir/ibus_rime.custom.yaml"
      rm -f "$dir/ibus_rime.custom.yaml"
    fi
  else
    say "Setting Rime candidates to vertical"
    mkdir -p "$dir"
    backup_file "$dir/ibus_rime.custom.yaml"
    cat > "$dir/ibus_rime.custom.yaml" <<'EOF'
patch:
  style/horizontal: false
EOF
  fi
}

start_ibus() {
  say "Restarting IBus"
  pkill -x ibus-engine-rime 2>/dev/null || true
  pkill -x ibus-ui-gtk3 2>/dev/null || true
  sleep 0.5
  pkill -x ibus-daemon 2>/dev/null || true
  sleep 1
  setsid -f "$BIN_DIR/ibus" start --type wayland >/dev/null 2>&1 < /dev/null || true
  sleep 2
}

uninstall_all() {
  say "Removing IBus configuration for $PLUGIN_ID"
  remove_block "$HOME/.config/hypr/autostart.lua"
  remove_block "$HOME/.config/hypr/hyprland.lua"
  remove_block "$HOME/.config/hypr/bindings.lua"
  remove_block "$HOME/.config/uwsm/env.d/50-omarchy-input-method"

  local system_env="/etc/environment.d/99-ibus.conf"
  if [ -f "$system_env" ]; then
    if [ -w "$system_env" ]; then
      rm -f "$system_env"
    elif command -v pkexec >/dev/null 2>&1; then
      pkexec rm -f "$system_env" || warn "Could not remove $system_env"
    fi
  fi

  rm -f "$HOME/.local/bin/ibus" "$HOME/.local/bin/ibus-setup" "$HOME/.local/bin/ibus-rime-ctl"
  rm -f "$SHIM_DIR/ibus-low-latency.so" "$SHIM_DIR/ibus-rime-no-bg.so" \
        "$SHIM_DIR/ibus-candidate-round.so"
  # Leftovers from the earliest layout, where shim sources lived in
  # ~/.local/src; remove the stale copies if they are still there.
  rm -f "$HOME/.local/src/ibus-low-latency/ibus-low-latency.c"
  rm -f "$HOME/.local/src/ibus-rime-no-bg/ibus-rime-no-bg.c"
  rmdir --ignore-fail-on-non-empty "$HOME/.local/src/ibus-low-latency" "$HOME/.local/src/ibus-rime-no-bg" 2>/dev/null || true

  rm -f "$HOME/.config/omarchy/hooks/theme-set.d/50-ibus-theme"
  rm -rf "$THEME_DIR"
  gsettings reset org.freedesktop.ibus.panel custom-theme 2>/dev/null || true
  gsettings reset org.freedesktop.ibus.panel use-custom-theme 2>/dev/null || true

  # Remove the vertical-candidate override if this plugin wrote it.
  local rime_custom="$HOME/.config/ibus/rime/ibus_rime.custom.yaml"
  if [ -f "$rime_custom" ] && grep -q 'style/horizontal: false' "$rime_custom"; then
    rm -f "$rime_custom"
  fi

  # Remove our menu override only if it still points at ibus-setup.
  local menu="$HOME/.config/omarchy/extensions/omarchy-menu.jsonc"
  if [ -f "$menu" ] && command -v jq >/dev/null 2>&1; then
    if jq -e '."setup.keyboard.input-methods".action | strings | contains("ibus-setup")' "$menu" >/dev/null 2>&1; then
      backup_file "$menu"
      local tmp; tmp="$(mktemp)"
      jq 'del(."setup.keyboard.input-methods")' "$menu" > "$tmp" && mv "$tmp" "$menu"
    fi
  fi

  if command -v omarchy >/dev/null 2>&1; then
    omarchy plugin remove "$PLUGIN_ID" --yes >/dev/null 2>&1 || true
  else
    rm -rf "$PLUGIN_DIR"
  fi

  if [ "$PURGE_PACKAGES" = 1 ]; then
    say "Removing ibus / ibus-rime packages"
    if command -v omarchy >/dev/null 2>&1; then
      omarchy pkg drop ibus ibus-rime || true
    else
      sudo pacman -Rns --noconfirm ibus ibus-rime || true
    fi
  fi
  say "Uninstall complete. Rime user data stayed in ~/.config/ibus/rime."
}

if [ "$UNINSTALL" = 1 ]; then
  uninstall_all
  exit 0
fi

[ -f "$HERE/assets/ibus-low-latency.c" ] || die "Run install.sh from the plugin folder"
command -v cc >/dev/null 2>&1 || die "gcc/cc is required to build the LD_PRELOAD shims"

confirm_install

if [ "$NO_PACKAGES" = 0 ]; then
  install_packages
  remove_fcitx5
  command -v ibus >/dev/null 2>&1 || die "ibus was not installed"
  [ -f /usr/lib/ibus-rime/ibus-engine-rime ] || die "ibus-rime is not installed"
else
  say "Skipping package installation (--no-packages)"
fi

install_shims
install_env
install_hypr
install_menu
install_plugin
install_theme
configure_rime_vertical
start_ibus

say "Done. Verify with:"
printf '    ibus engine              # expect rime\n'
printf '    pgrep -a -f ibus\n'
printf '    grep -o ibus-low-latency.so /proc/$(pgrep -x ibus-ui-gtk3)/maps\n'
