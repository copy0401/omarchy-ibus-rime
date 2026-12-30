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


def _blend_accent(bg: str, accent: str, amount: float = 0.38) -> str:
    """Tint bg with accent so the selected-candidate highlight stays subtle
    in both light and dark themes while clearly differing from the card."""
    br, bg_, bb = (int(bg[i:i + 2], 16) for i in (1, 3, 5))
    ar, ag, ab = (int(accent[i:i + 2], 16) for i in (1, 3, 5))
    mix = lambda s, d: int(round(s + (d - s) * amount))
    return "#{:02x}{:02x}{:02x}".format(mix(br, ar), mix(bg_, ag), mix(bb, ab))

def _selected_bg_for_white(card: str, accent: str, colors: dict[str, str]) -> str:
    """Keep the selected text white and make its background both readable
    and visibly distinct from the card, including in light themes."""
    highlight = _blend_accent(card, accent, 0.38)
    if _contrast("#ffffff", highlight) >= 4.5:
        return highlight

    # On a light card, a tint of the card can be too pale for white lettering.
    # Build the highlight from the darkest theme surface while retaining as
    # much of the theme accent as the contrast requirement allows.
    anchors = [colors[k] for k in (
        "dark_foreground", "darker_background", "dark_background",
        "foreground", "background") if k in colors]
    anchors.append("#000000")
    anchors.sort(key=_relative_luminance)
    for anchor in anchors:
        for amount in (0.38, 0.30, 0.22, 0.15, 0.08, 0.0):
            candidate = _blend_accent(anchor, accent, amount)
            if (_contrast("#ffffff", candidate) >= 4.5 and
                    _contrast(candidate, card) >= 1.5):
                return candidate
    return "#000000"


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

    # Keep highlighted candidate text white; choose/darken an accent-derived
    # background as needed to maintain readable contrast on every theme.
    selected_bg = _selected_bg_for_white(card, accent, c)
    selected_fg = "#ffffff"
    selected_contrast = _contrast(selected_fg, selected_bg)
    selected_border = readable_text_on(selected_bg, border, selection, accent,
                                       "#000000", "#ffffff")

    number_bg = card
    number_fg = readable_text_on(number_bg, foreground,
                                 c.get("light_foreground", foreground),
                                 c.get("bright_foreground", foreground),
                                 "#000000", "#ffffff")
    number_border = readable_text_on(number_bg, border, selection,
                                     c.get("muted", border),
                                     "#000000", "#ffffff")

    selected_number_bg = selected_bg
    selected_number_fg = selected_fg
    selected_number_border = selected_border
    separator = c.get("selection", border)
    hover = selection
    active = border
    if mode == "dark":
        # Keep hover/active visible against the card surface.
        hover = c.get("selection", c.get("darker_background", border))
        active = c.get("dark_background", border)

    return (f"""/* Omarchy IBus candidate panel theme (used only by ibus-ui-gtk3 via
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
  border: 1px solid {number_bg};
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
""",
        card, preedit_bg, preedit_fg,
        candidate_bg, candidate_fg, candidate_border,
        selected_bg, selected_fg, selected_border,
        number_bg, number_fg, number_border,
        selected_number_bg, selected_number_fg, selected_number_border,
        selected_contrast)


def main() -> int:
    try:
        colors = load_colors()
        (css, card, preedit_bg, preedit_fg,
         candidate_bg, candidate_fg, candidate_border,
         selected_bg, selected_fg, selected_border,
         number_bg, number_fg, number_border,
         selected_number_bg, selected_number_fg, selected_number_border,
         selected_contrast) = build_css(colors)
    except Exception as e:
        print(f"update-ibus-theme: {e}", file=sys.stderr)
        return 1

    if "--print" in sys.argv[1:]:
        print(f"card={card} background={colors['background']} "
              f"foreground={colors['foreground']} "
              f"preedit_bg={preedit_bg} preedit_fg={preedit_fg} "
              f"candidate_bg={candidate_bg} candidate_fg={candidate_fg} "
              f"candidate_border={candidate_border} "
              f"selected_bg={selected_bg} selected_fg={selected_fg} "
              f"selected_border={selected_border} "
              f"number_bg={number_bg} number_fg={number_fg} "
              f"number_border={number_border} "
              f"selected_number_bg={selected_number_bg} "
              f"selected_number_fg={selected_number_fg} "
              f"selected_number_border={selected_number_border} "
              f"selected_fg_contrast={selected_contrast:.2f}:1")
        return 0

    THEME_DIR.mkdir(parents=True, exist_ok=True)
    CSS_PATH.parent.mkdir(parents=True, exist_ok=True)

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

    try:
        old_css = CSS_PATH.read_text()
    except OSError:
        old_css = None

    changed = old_css != css
    for path, value in mapping.items():
        text = value.lstrip("#") + "\n"
        try:
            old = path.read_text()
        except OSError:
            old = None
        if old != text:
            path.write_text(text)
            changed = True

    if not changed:
        print("unchanged")
        return 0

    CSS_PATH.write_text(css)
    print(f"wrote {CSS_PATH} (card {card}, preedit {preedit_fg})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
