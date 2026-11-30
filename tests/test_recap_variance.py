"""Recap variance: bigger decks, no back-to-back repeats, context-aware picks."""

import random
import unittest

from recapcore import copy_bank as en
from recapcore import styles_de as de
from recapcore.narrate import _STYLE_PACKS, league_recap
from recapcore.copy_bank import Deck

VERDICT_CONTEXT = {
    "away": "Away Team",
    "home": "Home Team",
    "winner": "Away Team",
    "loser": "Home Team",
    "wp": 152.0,
    "lp": 140.0,
    "margin": 12.0,
    "week": 12,
}

STAR_CONTEXT = {"name": "Star Player (WR/DAL)", "pts": 34.0}


def make_block(points_a, points_b, star_pts, name="Star Player"):
    return (
        {
            "league": {
                "name": "Test League",
                "roster_positions": ["QB", "RB", "WR", "TE", "FLEX"],
                "rosters": [],
            },
            "team_names": {"1": "Away Team", "2": "Home Team"},
            "matchups": [
                {
                    "matchup_id": 1,
                    "roster_id": 1,
                    "points": points_a,
                    "starters": ["p1"],
                    "players_points": {"p1": star_pts},
                },
                {
                    "matchup_id": 1,
                    "roster_id": 2,
                    "points": points_b,
                    "starters": ["p2"],
                    "players_points": {"p2": 8.0},
                },
            ],
        },
        {
            "p1": {"n": name, "p": "WR", "t": "DAL"},
            "p2": {"n": "Other Guy", "p": "TE", "t": "DET"},
        },
    )


def collect_lines(deck, context, style="bromance", seeds=range(20)):
    formatted = {line.format(**context) for line in deck}
    found = set()
    for seed in seeds:
        block, players = make_block(152.0, 140.0, 25.0)
        text = league_recap(block, players, week=12, style=style, theme="none", seed=seed)
        found.update(line for line in text.splitlines() if line in formatted)
    return found


class DeckTests(unittest.TestCase):
    def test_deck_never_repeats_back_to_back(self):
        deck = Deck(["alpha", "beta", "gamma"], random.Random(7))
        draws = [deck.draw() for _ in range(120)]

        for before, after in zip(draws, draws[1:]):
            self.assertNotEqual(before, after)

    def test_style_decks_are_populated(self):
        required = (
            "openers",
            "match_leads",
            "blowout",
            "close",
            "solid",
            "shootout",
            "grind",
            "star",
            "star_steady",
            "quiet",
            "blunder_intros",
            "blunder_bullets",
            "no_blunder",
            "drop",
            "trade_win",
            "trade_loss",
            "no_moves",
            "closers",
            "bye",
            "no_matchups",
        )
        for style, pack in _STYLE_PACKS.items():
            for key in required:
                self.assertGreaterEqual(len(pack[key]), 3, f"{style}.{key}")


class ContextAwareSelectionTests(unittest.TestCase):
    def test_shootout_deck_is_used_for_high_scoring_game(self):
        found = collect_lines(en.SHOOTOUT, VERDICT_CONTEXT, style="nfl_reporter")
        self.assertTrue(found)

    def test_grind_deck_is_used_for_low_scoring_game(self):
        context = dict(VERDICT_CONTEXT, wp=93.0, lp=78.0, margin=15.0)
        formatted = {line.format(**context) for line in de.BROMANCE_GRIND}
        found = set()
        for seed in range(20):
            block, players = make_block(93.0, 78.0, 25.0)
            text = league_recap(block, players, week=12, style="bromance", theme="none", seed=seed)
            found.update(line for line in text.splitlines() if line in formatted)
        self.assertTrue(found)

    def test_steady_star_deck_is_used_for_midrange_top_score(self):
        formatted = {line.format(**dict(STAR_CONTEXT, pts=25.0)) for line in en.STAR_STEADY}
        found = set()
        for seed in range(20):
            block, players = make_block(120.0, 100.0, 25.0)
            text = league_recap(block, players, week=12, style="nfl_reporter", theme="none", seed=seed)
            found.update(line for line in text.splitlines() if line in formatted)
        self.assertTrue(found)

    def test_boom_star_deck_is_used_for_big_top_score(self):
        formatted = {line.format(**STAR_CONTEXT) for line in en.STAR_LINES}
        found = set()
        for seed in range(20):
            block, players = make_block(120.0, 100.0, 34.0)
            text = league_recap(block, players, week=12, style="nfl_reporter", theme="none", seed=seed)
            found.update(line for line in text.splitlines() if line in formatted)
        self.assertTrue(found)


if __name__ == "__main__":
    unittest.main()
