"""The Thanksgiving theme is selectable and renders themed recaps."""

import unittest
from string import Formatter

from recapcore.narrate import league_recap
from recapcore.options import THEME_IDS, normalize_theme, theme_label
from recapcore.themes import THEME_DECKS

# Placeholders that narrate.py provides to themed flavour lines.
SUPPORTED_FIELDS = {
    "away",
    "home",
    "winner",
    "loser",
    "wp",
    "lp",
    "margin",
    "week",
    "name",
    "pts",
    "te_name",
    "te_pts",
}

BLOCK = {
    "league": {
        "name": "Test League",
        "roster_positions": ["QB", "RB", "WR", "TE", "FLEX"],
        "rosters": [],
    },
    "team_names": {"1": "Turkey Legs", "2": "Stuffing Squad"},
    "matchups": [
        {
            "matchup_id": 1,
            "roster_id": 1,
            "points": 121.4,
            "starters": ["p1"],
            "players_points": {"p1": 28.5},
        },
        {
            "matchup_id": 1,
            "roster_id": 2,
            "points": 98.2,
            "starters": ["p2"],
            "players_points": {"p2": 11.0},
        },
    ],
}

PLAYERS = {
    "p1": {"n": "A. Receiver", "p": "WR", "t": "DAL"},
    "p2": {"n": "T. End", "p": "TE", "t": "DET"},
}


class ThanksgivingThemeTests(unittest.TestCase):
    def test_theme_is_selectable(self):
        self.assertIn("thanksgiving", THEME_IDS)
        self.assertEqual(normalize_theme("  THANKSGIVING "), "thanksgiving")
        self.assertEqual(theme_label("thanksgiving"), "🦃 Thanksgiving")

    def test_deck_is_complete(self):
        deck = THEME_DECKS["thanksgiving"]

        self.assertTrue(deck["openers"])
        self.assertTrue(deck["closers"])
        self.assertTrue(deck["flavor"])
        self.assertEqual(
            set(deck["headings"]),
            {"matchups", "transactions", "standings"},
        )

    def test_all_placeholders_are_supported(self):
        deck = THEME_DECKS["thanksgiving"]
        lines = deck["openers"] + deck["closers"] + deck["flavor"]

        for line in lines:
            for _, field, _, _ in Formatter().parse(line):
                if field:
                    self.assertIn(field, SUPPORTED_FIELDS, line)

    def test_recap_uses_thanksgiving_copy(self):
        deck = THEME_DECKS["thanksgiving"]
        openers = {line.format(week=12) for line in deck["openers"]}

        for seed in range(20):
            text = league_recap(
                BLOCK,
                PLAYERS,
                week=12,
                style="bromance",
                theme="thanksgiving",
                seed=seed,
            )

            self.assertIn("Thanksgiving", text)
            self.assertIn("### Das Festmahl", text)
            self.assertIn("### Black-Friday-Deals", text)
            self.assertIn("### Tischordnung", text)
            self.assertNotIn("{", text)
            self.assertNotIn("}", text)
            self.assertTrue(any(line in text for line in openers))
            self.assertTrue(any(line in text for line in deck["closers"]))

    def test_flavor_line_is_used(self):
        deck = THEME_DECKS["thanksgiving"]["flavor"]
        ctx = {
            "week": 12,
            "winner": "Turkey Legs",
            "loser": "Stuffing Squad",
            "wp": 121.4,
            "lp": 98.2,
            "margin": 23.2,
            "name": "A. Receiver (WR/DAL)",
            "pts": 28.5,
            "te_name": "T. End (TE/DET)",
            "te_pts": 11.0,
            "away": "Turkey Legs",
            "home": "Stuffing Squad",
        }
        formatted = {line.format(**ctx) for line in deck}
        used = set()

        for seed in range(30):
            text = league_recap(
                BLOCK,
                PLAYERS,
                week=12,
                style="nfl_reporter",
                theme="thanksgiving",
                seed=seed,
            )
            used.update(line for line in text.splitlines() if line in formatted)

        self.assertTrue(used)


if __name__ == "__main__":
    unittest.main()
