#!/usr/bin/python3
"""Generate the IBus-only GTK3 light/dark themes from the active Omarchy theme.

The active theme is read from ~/.local/state/omarchy/current/theme/colors.toml.
The theme matching colors.toml's `mode` is generated from the current palette;
the opposite polarity is produced by inverting every colour's HSL lightness.
Both variants are written as gtk-light.css and gtk-dark.css, and the variant
matching the active Omarchy mode is copied to gtk.css. Run this after a theme
change (or install it as a theme-set hook) to keep the candidate panel in sync.

Usage:
  update-ibus-theme.py            # write both themes, active CSS and mappings
  update-ibus-theme.py --print    # print computed colors only
"""

import colorsys
import re
import sys
import tomllib
from pathlib import Path

HOME = Path.home()
THEME_DIR = HOME / ".local/share/themes/Omarchy-IBus"
GTK_DIR = THEME_DIR / "gtk-3.0"
CSS_PATH = GTK_DIR / "gtk.css"
LIGHT_CSS_PATH = GTK_DIR / "gtk-light.css"
DARK_CSS_PATH = GTK_DIR / "gtk-dark.css"
BG_PATH = THEME_DIR / "preedit-bg"
FG_PATH = THEME_DIR / "preedit-fg"
CANDIDATE_BG_PATH = THEME_DIR / "candidate-bg"
CANDIDATE_FG_PATH = THEME_DIR / "candidate-fg"
CANDIDATE_BORDER_PATH = THEME_DIR / "candidate-border"
SELECTED_BG_PATH = THEME_DIR / "selected-bg"
SELECTED_FG_PATH = THEME_DIR / "selected-fg"
SELECTED_BORDER_PATH = THEME_DIR / "selected-border"
NUMBER_BG_PATH = THEME_DIR / "number-bg"
NUMBER_FG_PATH = THEME_DIR / "number-fg"
NUMBER_BORDER_PATH = THEME_DIR / "number-border"
SELECTED_NUMBER_BG_PATH = THEME_DIR / "selected-number-bg"
SELECTED_NUMBER_FG_PATH = THEME_DIR / "selected-number-fg"
SELECTED_NUMBER_BORDER_PATH = THEME_DIR / "selected-number-border"
MODE_PATH = THEME_DIR / "mode"

CURRENT_COLORS = HOME / ".local/state/omarchy/current/theme/colors.toml"
# Last resort: look through user and stock Omarchy theme directories for a
# colors.toml whose slug matches the active theme name.
THEME_ROOTS = [
    HOME / ".config/omarchy/themes",
    Path("/usr/share/omarchy/themes"),
]


def _channel(value: float) -> float:
    return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4


def _relative_luminance(hex_color: str) -> float:
    r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    r, g, b = _channel(r), _channel(g), _channel(b)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a: str, b: str) -> float:
    la, lb = _relative_luminance(a), _relative_luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def readable_text_on(bg: str, *candidates: str) -> str:
    """Return the candidate that reads best on bg (largest contrast)."""
    return max(candidates, key=lambda c: _contrast(c, bg))


def _invert_lightness(hex_color: str) -> str:
    """Invert a colour's HSL lightness (L -> 1 - L), keeping hue and
    saturation: the transformation that turns a light theme into its dark
    counterpart (and vice versa)."""
    r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    r2, g2, b2 = colorsys.hls_to_rgb(h, 1.0 - l, s)
    return "#{:02x}{:02x}{:02x}".format(
        round(r2 * 255), round(g2 * 255), round(b2 * 255))


def _invert_hex(value: str) -> str:
    value = value if value.startswith("#") else "#" + value
    return _invert_lightness(value)


def _invert_css_colors(css: str) -> str:
    """Build the inverse theme by flipping the lightness of every hex colour
    in the CSS, so the dark file is the exact inverse of the light file."""
    return re.sub(r"#[0-9a-fA-F]{6}\b",
                  lambda m: _invert_lightness(m.group(0)), css)


def _invert_mapping(mapping: dict[Path, str]) -> dict[Path, str]:
    return {path: _invert_hex(value) for path, value in mapping.items()}


def active_colors_path() -> Path:
    if CURRENT_COLORS.is_file():
        return CURRENT_COLORS
    name_file = HOME / ".local/state/omarchy/current/theme.name"
    theme_name = ""
    try:
        theme_name = name_file.read_text().strip()
    except OSError:
        pass
    if theme_name:
        slug = theme_name.lower().replace(" ", "-")
        for root in THEME_ROOTS:
            candidate = root / slug / "colors.toml"
            if candidate.is_file():
                return candidate
    raise FileNotFoundError("no active Omarchy colors.toml found")


def load_theme() -> tuple[dict[str, str], str]:
    path = active_colors_path()
    with path.open("rb") as f:
        raw = tomllib.load(f)
    colors = {k: v for k, v in raw.items()
              if isinstance(v, str) and v.startswith("#")}
    if "background" not in colors or "foreground" not in colors:
        raise ValueError(f"{path} is missing background/foreground")
    mode = raw.get("mode", "light")
    mode = mode.strip().lower() if isinstance(mode, str) else "light"
    if mode not in ("light", "dark"):
        mode = "light"
    return colors, mode


def build_theme(c: dict[str, str], mode: str) -> tuple[str, dict[Path, str], dict[str, str | float]]:
    """Return (css, mapping, info) for the active Omarchy theme and mode."""
    accent = c.get("accent", c.get("blue", "#3f6c9b"))
    background = c["background"]
    foreground = c["foreground"]
    selection = c.get("selection", c.get("darker_background", "#cdced0"))
    border = c.get("darker_background", selection)

    # Derive every candidate-window element from the active Omarchy palette.
    card = c.get("lighter_background", background) if mode == "dark" else c.get("lighter_background", "#fafbfc")

    preedit_bg = card
    preedit_fg = readable_text_on(preedit_bg, foreground,
                                  c.get("light_foreground", foreground),
                                  c.get("bright_foreground", foreground),
                                  "#000000", "#ffffff")

    candidate_bg = card
    candidate_fg = readable_text_on(candidate_bg, foreground,
                                    c.get("light_foreground", foreground),
                                    c.get("bright_foreground", foreground),
                                    "#000000", "#ffffff")
    candidate_border = readable_text_on(candidate_bg, border, selection,
                                        c.get("muted", border),
                                        "#000000", "#ffffff")

    if mode == "light":
        # Highlighted candidates/numbers are black-on-white with a black 2px
        # rounded frame in the light theme; the dark theme is their inverse.
        selected_bg = "#ffffff"
        selected_fg = "#000000"
        selected_border = "#000000"
        number_border = "#000000"
    else:
        selected_bg = "#000000"
        selected_fg = "#ffffff"
        selected_border = "#ffffff"
        number_border = "#ffffff"
    selected_contrast = _contrast(selected_fg, selected_bg)

    number_bg = card
    number_fg = readable_text_on(number_bg, foreground,
                                 c.get("light_foreground", foreground),
                                 c.get("bright_foreground", foreground),
                                 "#000000", "#ffffff")

    selected_number_bg = selected_bg
    selected_number_fg = selected_fg
    selected_number_border = selected_border
    hover = selection
    active = border
    if mode == "dark":
        # Keep hover/active visible against the card surface.
        hover = c.get("selection", c.get("darker_background", border))
        active = c.get("dark_background", border)

    css = f"""/* Omarchy IBus candidate panel theme (used only by ibus-ui-gtk3 via
 * org.freedesktop.ibus.panel custom-theme = "Omarchy-IBus").
 * Generated by update-ibus-theme.py from the active Omarchy theme.
 */

@import url("resource:///org/gtk/libgtk/theme/Adwaita/gtk-contained.css");

/* Match the active Omarchy theme. */
@define-color theme_selected_bg_color {selected_bg};
@define-color theme_selected_fg_color {selected_fg};
@define-color theme_bg_color {background};
@define-color theme_fg_color {foreground};

/* Let #IBusCandidate draw its own rounded card (no shadow). */
window.background {{
  background-color: transparent;
  background-image: none;
  border: none;
  box-shadow: none;
}}

#IBusCandidate {{
  background-color: {preedit_bg};
  color: {preedit_fg};
  border: 1px solid {candidate_border};
  border-radius: 2px;
  padding: 6px 8px 6px 8px;
  margin: 0;
  box-shadow: none;
  min-height: 62px;
  font-size: 14pt;
}}

/* Preedit / auxiliary text. */
#IBusCandidate > box > label {{
  background-color: {preedit_bg};
  color: {preedit_fg};
  font-size: 14pt;
}}

/* The left drag handle is X11-only; hide its gray bar on Wayland. */
#IBusHandle {{
  background-color: transparent;
  min-width: 2px;
}}

#IBusCandidate label {{
  color: {foreground};
}}

/* Every candidate label carries the same 1px frame. */
#IBusCandidate label.ibus-candidate {{
  background-color: {candidate_bg};
  color: {candidate_fg};
  border: 1px solid {candidate_bg};
  border-radius: 2px;
  padding: 0 2px;
}}

/* Highlighted candidate. */
#IBusCandidate label.ibus-selected {{
  background-color: {selected_bg};
  color: {selected_fg};
  border: 1px solid {selected_border};
  border-radius: 2px;
  padding: 0 2px;
}}

/* General candidate number. */
#IBusCandidate label.ibus-candidate-num {{
  background-color: {number_bg};
  color: {number_fg};
  border: 1px solid {number_border};
  border-radius: 2px;
  padding: 0 2px;
}}

/* Highlighted candidate number. */
#IBusCandidate label.ibus-selected-num {{
  background-color: {selected_number_bg};
  color: {selected_number_fg};
  border: 1px solid {selected_number_border};
  border-radius: 2px;
  padding: 0 2px;
}}

/* Hide separators (preedit/candidate divider and vertical/horizontal rules). */
#IBusCandidate separator,
#IBusCandidate > box > separator {{
  background-color: transparent;
  background-image: none;
  min-height: 0;
  min-width: 0;
  margin: 0;
  padding: 0;
  border: none;
  opacity: 0;
}}

#IBusCandidate button {{
  background-color: transparent;
  background-image: none;
  border: none;
  box-shadow: none;
  color: {accent};
  min-height: 20px;
  min-width: 20px;
  padding: 2px;
  margin: 0;
  border-radius: 2px;
}}

#IBusCandidate button:hover {{
  background-color: {hover};
}}

#IBusCandidate button:active {{
  background-color: {active};
}}

#IBusCandidate image {{
  color: {accent};
}}
"""

    mapping = {
        BG_PATH: preedit_bg,
        FG_PATH: preedit_fg,
        CANDIDATE_BG_PATH: candidate_bg,
        CANDIDATE_FG_PATH: candidate_fg,
        CANDIDATE_BORDER_PATH: candidate_border,
        SELECTED_BG_PATH: selected_bg,
        SELECTED_FG_PATH: selected_fg,
        SELECTED_BORDER_PATH: selected_border,
        NUMBER_BG_PATH: number_bg,
        NUMBER_FG_PATH: number_fg,
        NUMBER_BORDER_PATH: number_border,
        SELECTED_NUMBER_BG_PATH: selected_number_bg,
        SELECTED_NUMBER_FG_PATH: selected_number_fg,
        SELECTED_NUMBER_BORDER_PATH: selected_number_border,
    }
    info: dict[str, str | float] = {
        "background": background,
        "foreground": foreground,
        "card": card,
        "preedit_bg": preedit_bg,
        "preedit_fg": preedit_fg,
        "candidate_bg": candidate_bg,
        "candidate_fg": candidate_fg,
        "candidate_border": candidate_border,
        "selected_bg": selected_bg,
        "selected_fg": selected_fg,
        "selected_border": selected_border,
        "number_bg": number_bg,
        "number_fg": number_fg,
        "number_border": number_border,
        "selected_number_bg": selected_number_bg,
        "selected_number_fg": selected_number_fg,
        "selected_number_border": selected_number_border,
        "selected_fg_contrast": selected_contrast,
    }
    return css, mapping, info


def write_if_changed(path: Path, text: str) -> bool:
    try:
        old = path.read_text()
    except OSError:
        old = None
    if old == text:
        return False
    path.write_text(text)
    return True


def main() -> int:
    try:
        colors, mode = load_theme()
        css, mapping, info = build_theme(colors, mode)
    except Exception as e:
        print(f"update-ibus-theme: {e}", file=sys.stderr)
        return 1

    inverse_mode = "dark" if mode == "light" else "light"
    inverse_css = _invert_css_colors(css)
    inverse_mapping = _invert_mapping(mapping)
    if mode == "light":
        light_css, dark_css = css, inverse_css
    else:
        light_css, dark_css = inverse_css, css

    if "--print" in sys.argv[1:]:
        print(f"mode={mode} active_mode={mode} inverse_mode={inverse_mode} "
              f"card={info['card']} background={info['background']} "
              f"foreground={info['foreground']} "
              f"preedit_bg={info['preedit_bg']} preedit_fg={info['preedit_fg']} "
              f"candidate_bg={info['candidate_bg']} candidate_fg={info['candidate_fg']} "
              f"candidate_border={info['candidate_border']} "
              f"selected_bg={info['selected_bg']} selected_fg={info['selected_fg']} "
              f"selected_border={info['selected_border']} "
              f"number_bg={info['number_bg']} number_fg={info['number_fg']} "
              f"number_border={info['number_border']} "
              f"selected_number_bg={info['selected_number_bg']} "
              f"selected_number_fg={info['selected_number_fg']} "
              f"selected_number_border={info['selected_number_border']} "
              f"selected_fg_contrast={float(info['selected_fg_contrast']):.2f}:1")
        return 0

    THEME_DIR.mkdir(parents=True, exist_ok=True)
    GTK_DIR.mkdir(parents=True, exist_ok=True)

    changed = write_if_changed(LIGHT_CSS_PATH, light_css)
    changed |= write_if_changed(DARK_CSS_PATH, dark_css)
    changed |= write_if_changed(MODE_PATH, mode + "\n")

    for path, value in mapping.items():
        changed |= write_if_changed(path, value.lstrip("#") + "\n")

    active_css = light_css if mode == "light" else dark_css
    changed |= write_if_changed(CSS_PATH, active_css)

    if not changed:
        print("unchanged")
        return 0

    print(f"wrote {CSS_PATH} (mode {mode}, card {info['card']}, "
          f"preedit {info['preedit_fg']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
