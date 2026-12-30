#!/usr/bin/python3
"""Generate the IBus-only GTK3 theme from the active Omarchy theme.

The active theme is read from ~/.local/state/omarchy/current/theme/colors.toml
(or the Omarchy themes directory as fallback). Run this after a theme change
(or install it as a theme-set hook) to keep the candidate panel in sync.

Usage:
  update-ibus-theme.py            # write theme CSS and preedit-bg color
  update-ibus-theme.py --print    # print computed colors only
"""

import os
import sys
import tomllib
from pathlib import Path

HOME = Path.home()
THEME_DIR = HOME / ".local/share/themes/Omarchy-IBus"
CSS_PATH = THEME_DIR / "gtk-3.0/gtk.css"
BG_PATH = THEME_DIR / "preedit-bg"
FG_PATH = THEME_DIR / "preedit-fg"

# Candidate highlight and card colours are derived from the active Omarchy
# theme, with the selected-candidate text picked for WCAG contrast (>= 4.5:1)
# against its background so it is never unreadable.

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


def _blend_accent(bg: str, accent: str, amount: float = 0.12) -> str:
    """Tint bg with accent so the selected-candidate highlight stays subtle
    in both light and dark themes while clearly differing from the card."""
    br, bg_, bb = (int(bg[i:i + 2], 16) for i in (1, 3, 5))
    ar, ag, ab = (int(accent[i:i + 2], 16) for i in (1, 3, 5))
    mix = lambda s, d: int(round(s + (d - s) * amount))
    return "#{:02x}{:02x}{:02x}".format(mix(br, ar), mix(bg_, ag), mix(bb, ab))

CURRENT_COLORS = HOME / ".local/state/omarchy/current/theme/colors.toml"
FALLBACK_COLORS = [
    HOME / ".local/state/omarchy/current/theme/colors.toml",
]
# Last resort: look through user and stock Omarchy theme directories for a
# colors.toml whose slug matches the active theme name.
THEME_ROOTS = [
    HOME / ".config/omarchy/themes",
    Path("/usr/share/omarchy/themes"),
]


def active_colors_path() -> Path:
    name_file = HOME / ".local/state/omarchy/current/theme.name"
    theme_name = ""
    try:
        theme_name = name_file.read_text().strip()
    except OSError:
        pass
    for path in FALLBACK_COLORS:
        if path.is_file():
            return path
    if theme_name:
        slug = theme_name.lower().replace(" ", "-")
        for root in THEME_ROOTS:
            candidate = root / slug / "colors.toml"
            if candidate.is_file():
                return candidate
    raise FileNotFoundError("no active Omarchy colors.toml found")


def load_colors() -> dict[str, str]:
    path = active_colors_path()
    with path.open("rb") as f:
        raw = tomllib.load(f)
    colors = {k: v for k, v in raw.items() if isinstance(v, str) and v.startswith("#")}
    if "background" not in colors or "foreground" not in colors:
        raise ValueError(f"{path} is missing background/foreground")
    return colors


def build_css(c: dict[str, str]) -> tuple[str, str, float]:
    """Return (css, card_hex, selected_text_contrast)."""
    # Derive the few shades Omarchy does not expose directly from the active
    # palette so light and dark themes both look coherent.
    mode = "light"
    try:
        with active_colors_path().open("rb") as f:
            mode = tomllib.load(f).get("mode", "light")
    except Exception:
        pass

    accent = c.get("accent", c.get("blue", "#3f6c9b"))
    background = c["background"]
    foreground = c["foreground"]
    selection = c.get("selection", c.get("darker_background", "#cdced0"))
    selection_fg = c.get("selection_foreground", background)
    # The card is slightly lifted from the background; in dark mode it is
    # the theme's lighter surface, in light mode a near-white.
    card = c.get("lighter_background", background) if mode == "dark" else "#fafbfc"
    # The selected candidate: a tint of the theme accent, with text picked
    # for >= 4.5:1 contrast so it is always readable.
    selected_bg = _blend_accent(card, accent)
    selected_fg = readable_text_on(selected_bg, "#000000", foreground,
                                   "#ffffff", background)
    selected_contrast = _contrast(selected_fg, selected_bg)
    border = c.get("darker_background", selection)
    separator = c.get("selection", border)
    hover = selection
    active = border
    if mode == "dark":
        # Keep hover/active visible against the card surface.
        hover = c.get("selection", c.get("darker_background", border))
        active = c.get("dark_background", border)

    return f"""/* Omarchy IBus candidate panel theme (used only by ibus-ui-gtk3 via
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
  background-color: {card};
  color: {foreground};
  border: 1px solid {border};
  border-radius: 2px;
  padding: 6px 8px 6px 8px;
  margin: 0;
  box-shadow: none;
  min-height: 62px;
  font-size: 14pt;
}}

/* Preedit / auxiliary text (direct labels of the inner vbox). Same size as
 * the candidates so the composition stays readable on dark cards. */
#IBusCandidate > box > label {{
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

/* Every candidate label carries the same 1px frame so the highlighted one
 * never changes size. Unhighlighted frames use the card colour (visually
 * invisible but reserving the border); .ibus-selected overrides the colour. */
#IBusCandidate label.ibus-candidate {{
  border: 1px solid {card};
  border-radius: 2px;
  padding: 0 2px;
}}

/* Rounded highlight for the focused candidate (class is added by
 * ibus-candidate-round.so; Pango background is stripped there). */
#IBusCandidate label.ibus-selected {{
  background-color: {selected_bg};
  color: {selected_fg};
  border: 1px solid {border};
  border-radius: 2px;
  padding: 0 2px;
}}

/* Rounded border around every candidate number; the focused one is
 * filled with the highlight background and gets the same border. */
#IBusCandidate label.ibus-candidate-num {{
  border: 1px solid {border};
  border-radius: 2px;
  padding: 0 2px;
}}

#IBusCandidate label.ibus-selected-num {{
  background-color: {selected_bg};
  border: 1px solid {border};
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
""", card, selected_fg, selected_contrast


def main() -> int:
    try:
        colors = load_colors()
        css, card, selected_fg, selected_contrast = build_css(colors)
    except Exception as e:
        print(f"update-ibus-theme: {e}", file=sys.stderr)
        return 1
    if "--print" in sys.argv[1:]:
        print(f"card={card} background={colors['background']} "
              f"foreground={colors['foreground']} "
              f"preedit_fg={selected_fg} "
              f"selected_fg_contrast={selected_contrast:.2f}:1")
        return 0
    THEME_DIR.mkdir(parents=True, exist_ok=True)
    CSS_PATH.parent.mkdir(parents=True, exist_ok=True)
    bg_text = card.lstrip("#") + "\n"
    fg_text = selected_fg.lstrip("#") + "\n"
    # Do not rewrite identical files: callers (the theme-set hook) use this
    # to skip restarting IBus when the theme colours did not change.
    try:
        old_css = CSS_PATH.read_text()
    except OSError:
        old_css = None
    try:
        old_bg = BG_PATH.read_text()
    except OSError:
        old_bg = None
    try:
        old_fg = FG_PATH.read_text()
    except OSError:
        old_fg = None
    if old_css == css and old_bg == bg_text and old_fg == fg_text:
        print("unchanged")
        return 0
    CSS_PATH.write_text(css)
    BG_PATH.write_text(bg_text)
    FG_PATH.write_text(fg_text)
    print(f"wrote {CSS_PATH} (card {card}, preedit {selected_fg})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
