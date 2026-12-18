"""Selectable recap voices and themes.

This module is deliberately free of heavy imports so the web app can use it
for form validation and for rendering the selector without loading the recap
engine (Sleeper client, caches, ...).
"""

from __future__ import annotations

DEFAULT_STYLE = "nfl_reporter"
DEFAULT_THEME = "none"
DEFAULT_RECAP_TYPE = "weekly"

# Voice / language of the play-by-play text.
STYLE_META: dict[str, dict[str, str]] = {
    "nfl_reporter": {
        "name": "NFL Reporter",
        "emoji": "🎙️",
        "language": "en",
        "description": "Broadcast-Feeling wie ESPN: Box Score, Film Session, kein Gerede.",
    },
    "bromance": {
        "name": "Football Bromance",
        "emoji": "🍻",
        "language": "de",
        "description": "Lockerer Buddy-Trash-Talk auf Deutsch: Memes, Bench-Roasts, null Mitleid.",
    },
}

# Optional seasonal overlay. Works with every voice.
THEME_META: dict[str, dict[str, str]] = {
    "none": {
        "name": "Kein Theme",
        "emoji": "📋",
        "description": "Normaler Recap ohne saisonale Einfärbung.",
    },
    "christmas": {
        "name": "Weihnachten",
        "emoji": "🎄",
        "description": "Bescherung, Wunschzettel und Christkind — für die Feiertagswochen.",
    },
    "halloween": {
        "name": "Halloween",
        "emoji": "🎃",
        "description": "Grusel-Modus mit Geisterstunde, Horror-Lines und Süßem oder Saurem.",
    },
    "thanksgiving": {
        "name": "Thanksgiving",
        "emoji": "🦃",
        "description": "Festmahl, Gratitude und Black Friday — Truthahn statt Bench-Roast.",
    },
    "tight_end": {
        "name": "Tight End Week",
        "emoji": "🧱",
        "description": "Die Woche der Tight Ends: Blocking, Streamer und gebrochene Herzen.",
    },
}

# Recap type: the regular week-in-review or the playoff race edition.
RECAP_TYPE_META: dict[str, dict[str, str]] = {
    "weekly": {
        "name": "Weekly recap",
        "emoji": "📝",
        "description": "Das übliche Wochen-Recap: Spiele, Waiver, Trades und Tabelle.",
    },
    "playoff": {
        "name": "Playoff recap",
        "emoji": "🏆",
        "description": "Playoff-Chancen, Status, Spannung und die entscheidenden Momente — zusätzlich zum Wochen-Recap.",
    },
}

STYLE_IDS = tuple(STYLE_META)
THEME_IDS = tuple(THEME_META)
RECAP_TYPE_IDS = tuple(RECAP_TYPE_META)


def normalize_style(value: str | None) -> str:
    """Return a known style id, falling back to the default."""
    key = (value or "").strip().lower()
    return key if key in STYLE_META else DEFAULT_STYLE


def normalize_theme(value: str | None) -> str:
    """Return a known theme id, falling back to 'none'."""
    key = (value or "").strip().lower()
    return key if key in THEME_META else DEFAULT_THEME


def normalize_recap_type(value: str | None) -> str:
    """Return a known recap type id, falling back to 'weekly'."""
    key = (value or "").strip().lower()
    return key if key in RECAP_TYPE_META else DEFAULT_RECAP_TYPE


def style_label(style: str | None) -> str:
    meta = STYLE_META.get(normalize_style(style))
    return f"{meta['emoji']} {meta['name']}" if meta else ""


def theme_label(theme: str | None) -> str:
    meta = THEME_META.get(normalize_theme(theme))
    return f"{meta['emoji']} {meta['name']}" if meta else ""


def recap_type_label(recap_type: str | None) -> str:
    meta = RECAP_TYPE_META.get(normalize_recap_type(recap_type))
    return f"{meta['emoji']} {meta['name']}" if meta else ""
