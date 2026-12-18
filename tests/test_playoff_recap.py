"""Playoff recap type: pure analysis, narration, storage and routes."""

import json
import os
import secrets
import sqlite3
import tempfile
import time
import unittest
import uuid
from io import BytesIO
from pathlib import Path
from string import Formatter
from unittest.mock import MagicMock, patch

_TMP = tempfile.TemporaryDirectory()
os.environ["DATABASE_PATH"] = os.path.join(_TMP.name, "test_playoff_recap.db")
os.environ["SECRET_KEY"] = secrets.token_hex(32)
os.environ.pop("RENDER", None)
os.environ.pop("FORCE_HTTPS", None)

from jinja2 import FileSystemLoader  # noqa: E402

import app as app_module  # noqa: E402
import config  # noqa: E402
import database  # noqa: E402
import sleeper_recap  # noqa: E402
from database import create_session, get_db, hash_password, init_db  # noqa: E402
from recapcore.narrate import league_recap  # noqa: E402
from recapcore.options import (  # noqa: E402
    RECAP_TYPE_IDS,
    RECAP_TYPE_META,
    normalize_recap_type,
    recap_type_label,
)
from recapcore.playoff import (  # noqa: E402
    PLAYOFF_DECKS,
    STATUS_KEYS,
    playoff_analysis,
)

config.DATABASE_PATH = os.environ["DATABASE_PATH"]
database.config.DATABASE_PATH = os.environ["DATABASE_PATH"]

CSRF = "b" * 64
PASSWORD_HASH = hash_password(secrets.token_urlsafe(24))


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def _roster(rid, wins, losses, pf, pa):
    return {
        "roster_id": rid,
        "settings": {
            "wins": wins,
            "losses": losses,
            "ties": 0,
            "fpts": pf,
            "fpts_decimal": 0,
            "fpts_against": pa,
            "fpts_against_decimal": 0,
        },
    }


def _player(name, pos):
    return {"n": name, "p": pos, "t": "DAL"}


def _matchup(mid, rid, points, starters, starter_pts, players, extra_points=None):
    points_map = {pid: pts for pid, pts in zip(starters, starter_pts)}
    if extra_points:
        points_map.update(extra_points)
    return {
        "matchup_id": mid,
        "roster_id": rid,
        "points": points,
        "starters": starters,
        "starters_points": starter_pts,
        "players": players,
        "players_points": points_map,
    }


TEAM_NAMES = {
    "1": "Alpha",
    "2": "Beta",
    "3": "Gamma",
    "4": "Delta",
    "5": "Epsilon",
    "6": "Zeta",
}

PLAYERS = {
    "a1": _player("Alpha QB", "QB"),
    "a2": _player("Alpha RB", "RB"),
    "a3": _player("Alpha WR", "WR"),
    "a4": _player("Alpha TE", "TE"),
    "a5": _player("Alpha Flex", "WR"),
    "b1": _player("Beta QB", "QB"),
    "b2": _player("Beta RB", "RB"),
    "b3": _player("Beta WR", "WR"),
    "b4": _player("Beta TE", "TE"),
    "b5": _player("Beta Flex", "WR"),
    "g1": _player("Gamma QB", "QB"),
    "g2": _player("Gamma RB", "RB"),
    "g3": _player("Gamma WR", "WR"),
    "g4": _player("Gamma TE", "TE"),
    "g5": _player("Gamma Flex", "WR"),
    "d1": _player("Delta QB", "QB"),
    "d2": _player("Delta RB", "RB"),
    "d3": _player("Delta Starter", "WR"),
    "d4": _player("Delta TE", "TE"),
    "d5": _player("Delta Flex", "WR"),
    "dbench": _player("Delta Bench", "WR"),
    "drop1": _player("Dropped Star", "RB"),
    "tin1": _player("Trade Arrival", "WR"),
    "tout1": _player("Trade Departure", "TE"),
    "e1": _player("Epsilon QB", "QB"),
    "e2": _player("Epsilon RB", "RB"),
    "e3": _player("Epsilon WR", "WR"),
    "e4": _player("Epsilon TE", "TE"),
    "e5": _player("Epsilon Flex", "WR"),
    "z1": _player("Zeta QB", "QB"),
    "z2": _player("Zeta RB", "RB"),
    "z3": _player("Zeta WR", "WR"),
    "z4": _player("Zeta TE", "TE"),
    "z5": _player("Zeta Flex", "WR"),
}

SCHEDULE = [
    (12, "1", "2"), (12, "3", "4"), (12, "5", "6"),
    (13, "1", "3"), (13, "2", "5"), (13, "4", "6"),
    (14, "1", "6"), (14, "2", "4"), (14, "3", "5"),
]


def make_block():
    matchups = [
        _matchup(
            1, 1, 125.0,
            ["a1", "a2", "a3", "a4", "a5"], [25, 20, 25, 25, 30],
            ["a1", "a2", "a3", "a4", "a5"],
        ),
        _matchup(
            1, 2, 119.5,
            ["b1", "b2", "b3", "b4", "b5"], [20, 20, 20, 20, 39.5],
            ["b1", "b2", "b3", "b4", "b5"],
        ),
        _matchup(
            2, 3, 110.0,
            ["g1", "g2", "g3", "g4", "g5"], [20, 20, 20, 20, 30],
            ["g1", "g2", "g3", "g4", "g5"],
        ),
        _matchup(
            2, 4, 107.5,
            ["d1", "d2", "d3", "d4", "d5"], [20, 20, 10, 20, 37.5],
            ["d1", "d2", "d3", "d4", "d5", "dbench"],
            {"dbench": 20.0, "drop1": 18.0, "tin1": 25.0, "tout1": 5.0},
        ),
        _matchup(
            3, 5, 100.0,
            ["e1", "e2", "e3", "e4", "e5"], [20, 20, 20, 20, 20],
            ["e1", "e2", "e3", "e4", "e5"],
        ),
        _matchup(
            3, 6, 99.0,
            ["z1", "z2", "z3", "z4", "z5"], [20, 20, 20, 20, 19],
            ["z1", "z2", "z3", "z4", "z5"],
        ),
    ]
    return {
        "league": {
            "name": "Playoff Test League",
            "roster_positions": ["QB", "RB", "WR", "TE", "FLEX"],
            "playoff_week_start": 15,
            "playoff_teams": 4,
        },
        "team_names": dict(TEAM_NAMES),
        "rosters": [
            _roster(1, 8, 3, 1450, 1200),
            _roster(2, 7, 4, 1380, 1250),
            _roster(3, 6, 5, 1320, 1280),
            _roster(4, 6, 5, 1280, 1290),
            _roster(5, 5, 6, 1210, 1310),
            _roster(6, 3, 8, 1100, 1400),
        ],
        "matchups": matchups,
        "transactions_prev": [
            {"type": "waiver", "drops": {"drop1": 4}, "adds": {}},
            {
                "type": "trade",
                "drops": {"tout1": 4},
                "adds": {"tin1": 4},
            },
        ],
    }


def extreme_block():
    block = make_block()
    block["rosters"] = [
        _roster(1, 11, 0, 1600, 1000),
        _roster(2, 10, 1, 1550, 1050),
        _roster(3, 9, 2, 1500, 1100),
        _roster(4, 8, 3, 1450, 1150),
        _roster(5, 3, 8, 1150, 1450),
        _roster(6, 1, 10, 1050, 1550),
    ]
    return block


# ---------------------------------------------------------------------------
# Options / pure analysis
# ---------------------------------------------------------------------------

class RecapTypeOptionTests(unittest.TestCase):
    def test_playoff_type_is_selectable(self):
        self.assertEqual(RECAP_TYPE_IDS, ("weekly", "playoff"))
        self.assertIn("weekly", RECAP_TYPE_META)
        self.assertIn("playoff", RECAP_TYPE_META)
        self.assertEqual(normalize_recap_type("playoff"), "playoff")
        self.assertEqual(normalize_recap_type("  PLAYOFF "), "playoff")
        self.assertEqual(normalize_recap_type("bogus"), "weekly")
        self.assertEqual(normalize_recap_type(None), "weekly")
        self.assertIn("Playoff", recap_type_label("playoff"))


class PlayoffAnalysisTests(unittest.TestCase):
    def test_odds_are_deterministic_and_conserve_seeds(self):
        first = playoff_analysis(
            make_block(), PLAYERS, week=11, remaining_schedule=SCHEDULE,
            simulations=300, seed="test",
        )
        second = playoff_analysis(
            make_block(), PLAYERS, week=11, remaining_schedule=SCHEDULE,
            simulations=300, seed="test",
        )
        probs = [row["playoff_prob"] for row in first["rows"]]
        self.assertEqual(probs, [row["playoff_prob"] for row in second["rows"]])
        self.assertAlmostEqual(sum(probs), first["playoff_teams"], places=9)
        for row in first["rows"]:
            self.assertGreaterEqual(row["playoff_prob"], 0.0)
            self.assertLessEqual(row["playoff_prob"], 1.0)
            self.assertIn(row["status"], STATUS_KEYS)
            self.assertEqual(row["seed_distribution"][0]["seed"], 1)
        self.assertFalse(first["schedule_estimated"])
        self.assertEqual(first["remaining_weeks"], [12, 13, 14])
        self.assertFalse(first["season_complete"])
        self.assertEqual(len(first["schedule"]), 9)
        self.assertFalse(any(game["estimated"] for game in first["schedule"]))

    def test_missing_schedule_falls_back_to_projected_pairings(self):
        analysis = playoff_analysis(
            make_block(), PLAYERS, week=11, remaining_schedule=[],
            simulations=100, seed="fallback",
        )
        self.assertTrue(analysis["schedule_estimated"])
        self.assertEqual(analysis["estimated_weeks"], [12, 13, 14])
        self.assertEqual(len(analysis["schedule"]), 9)
        for week in (12, 13, 14):
            teams = [
                rid for game in analysis["schedule"] if game["week"] == week
                for rid in (game["a"], game["b"])
            ]
            self.assertEqual(sorted(teams), ["1", "2", "3", "4", "5", "6"])
        self.assertAlmostEqual(
            sum(row["playoff_prob"] for row in analysis["rows"]),
            analysis["playoff_teams"],
            places=9,
        )
        self.assertTrue(analysis["bubble"])
        self.assertTrue(analysis["key_games"])
        self.assertLessEqual(len(analysis["key_games"]), 3)

    def test_clinched_and_eliminated_statuses(self):
        analysis = playoff_analysis(
            extreme_block(), PLAYERS, week=11, remaining_schedule=SCHEDULE,
            simulations=100, seed="statuses",
        )
        statuses = [row["status"] for row in analysis["rows"]]
        self.assertEqual(statuses, ["clinched"] * 4 + ["eliminated"] * 2)
        self.assertEqual(
            [row["playoff_prob"] for row in analysis["rows"][:4]], [1.0] * 4
        )
        self.assertEqual(
            [row["playoff_prob"] for row in analysis["rows"][4:]], [0.0] * 2
        )

    def test_season_complete_locks_seeds_by_rank(self):
        analysis = playoff_analysis(
            make_block(), PLAYERS, week=15, remaining_schedule=[],
            simulations=100, seed="final",
        )
        self.assertTrue(analysis["season_complete"])
        self.assertEqual(analysis["remaining_weeks"], [])
        self.assertEqual(analysis["key_games"], [])
        self.assertEqual(analysis["estimated_weeks"], [])
        statuses = [row["status"] for row in analysis["rows"]]
        self.assertEqual(statuses, ["clinched"] * 4 + ["eliminated"] * 2)

    def test_pivotal_decisions_cover_bench_drop_and_trade_flips(self):
        analysis = playoff_analysis(
            make_block(), PLAYERS, week=11, remaining_schedule=SCHEDULE,
            simulations=100, seed="decisions",
        )
        close = analysis["close_games"]
        self.assertEqual([game["margin"] for game in close], [1.0, 2.5, 5.5])
        self.assertEqual(close[0]["winner"], "Epsilon")
        self.assertEqual(close[1]["loser"], "Delta")

        flips = analysis["flips"]
        kinds = {flip["kind"] for flip in flips}
        self.assertEqual(kinds, {"bench", "drop", "trade"})
        bench = next(flip for flip in flips if flip["kind"] == "bench")
        self.assertEqual(bench["team"], "Delta")
        self.assertEqual(bench["opponent"], "Gamma")
        self.assertEqual(bench["bench_name"], "Delta Bench (WR/DAL)")
        self.assertEqual(bench["starter_name"], "Delta Starter (WR/DAL)")
        self.assertAlmostEqual(bench["delta"], 10.0)
        self.assertAlmostEqual(bench["margin"], 2.5)
        drop = next(flip for flip in flips if flip["kind"] == "drop")
        self.assertEqual(drop["team"], "Delta")
        self.assertEqual(drop["player"], "Dropped Star (RB/DAL)")
        self.assertAlmostEqual(drop["points"], 18.0)
        trade = next(flip for flip in flips if flip["kind"] == "trade")
        self.assertEqual(trade["team"], "Delta")
        self.assertAlmostEqual(trade["delta"], 20.0)

    def test_winner_bench_points_do_not_count_as_flip(self):
        block = make_block()
        # Delta's bench performance cannot flip Gamma's win in Gamma's favour.
        analysis = playoff_analysis(
            block, PLAYERS, week=11, remaining_schedule=SCHEDULE,
            simulations=50, seed="no-winner-flip",
        )
        self.assertTrue(all(flip["team"] == "Delta" for flip in analysis["flips"]))


# ---------------------------------------------------------------------------
# Narration
# ---------------------------------------------------------------------------

class PlayoffNarrationTests(unittest.TestCase):
    def test_english_playoff_recap_contains_race_and_weekly_sections(self):
        text = league_recap(
            make_block(), PLAYERS, week=11, style="nfl_reporter",
            theme="none", recap_type="playoff",
            playoff_schedule=SCHEDULE, seed=3,
        )
        self.assertIn("WEEK 11 PLAYOFF RECAP", text)
        self.assertIn("### Matchups", text)
        self.assertIn("### Waiver wire & trade desk", text)
        self.assertIn("### Standings", text)
        self.assertIn("### Playoff picture", text)
        self.assertIn("### Race tension & must-watch games", text)
        self.assertIn("### Pivotal decisions", text)
        self.assertIn("### Playoff outlook", text)
        self.assertIn("Alpha", text)
        self.assertIn("Delta Bench", text)
        self.assertIn("Dropped Star", text)
        self.assertTrue(any(
            phrase in text
            for phrase in ("What-if", "bench call", "would have flipped", "cut ")
        ))
        self.assertIn("close game(s)", text)
        self.assertIn("%", text)
        self.assertNotIn("{", text)
        self.assertNotIn("}", text)
        self.assertNotIn("No remaining matchups were available", text)

    def test_german_playoff_recap_is_bilingual_formatting(self):
        text = league_recap(
            make_block(), PLAYERS, week=11, style="bromance",
            theme="none", recap_type="playoff",
            playoff_schedule=[], seed=4,
        )
        self.assertIn("WEEK 11 PLAYOFF RECAP", text)
        self.assertIn("### Die Spiele", text)
        self.assertIn("### Playoff-Rennen", text)
        self.assertIn("### Nervenkitzel & Schicksalsspiele", text)
        self.assertIn("### Entscheidende Momente", text)
        self.assertIn("### Ausblick auf die Playoffs", text)
        self.assertIn("sicher qualifiziert", text)
        self.assertIn("Playoff-Rennen", text)
        self.assertIn("projiziert", text)
        self.assertIn("Delta Bench", text)
        self.assertIn("Trade Arrival", text)
        self.assertNotIn("{", text)
        self.assertNotIn("}", text)

    def test_weekly_recap_remains_default_and_unchanged(self):
        default = league_recap(
            make_block(), PLAYERS, week=11, style="nfl_reporter",
            theme="none", seed=5,
        )
        weekly = league_recap(
            make_block(), PLAYERS, week=11, style="nfl_reporter",
            theme="none", recap_type="weekly", seed=5,
        )
        self.assertEqual(default, weekly)
        self.assertIn("WEEK 11 RECAP", default)
        self.assertNotIn("PLAYOFF RECAP", default)
        self.assertNotIn("### Playoff picture", default)

    def test_playoff_recap_works_with_seasonal_theme(self):
        text = league_recap(
            make_block(), PLAYERS, week=11, style="bromance",
            theme="christmas", recap_type="playoff",
            playoff_schedule=SCHEDULE, seed=6,
        )
        self.assertIn("Playoff-Rennen", text)
        self.assertIn("### Bescherung", text)
        self.assertIn("Weihnachten", text)
        self.assertNotIn("{", text)
        self.assertNotIn("}", text)

    def test_playoff_decks_are_complete(self):
        required = (
            "openers", "closers", "tension", "must_win", "no_games",
            "schedule_note", "decisions", "close_game", "flip_bench",
            "flip_drop", "flip_trade", "no_flip", "no_decisions", "outlook",
        )
        for style, deck in PLAYOFF_DECKS.items():
            for key in required:
                self.assertGreaterEqual(len(deck[key]), 3, f"{style}.{key}")
            self.assertEqual(set(deck["status"]), set(STATUS_KEYS))
            self.assertEqual(set(deck["status_labels"]), set(STATUS_KEYS))
            for status in STATUS_KEYS:
                self.assertGreaterEqual(len(deck["status"][status]), 3)
            for heading in (
                "playoff_picture", "playoff_tension",
                "playoff_decisions", "playoff_outlook",
            ):
                self.assertTrue(deck["headings"][heading].startswith("### "))

    def test_all_playoff_placeholders_are_supported(self):
        ctx = {
            "week": 12,
            "team": "Team A",
            "seed": 3,
            "record": "7-4",
            "odds": "68.4",
            "games_left": 3,
            "pf": "1234.5",
            "count": 4,
            "top": "Team A",
            "top_odds": "90.0",
            "top_seed": 1,
            "team_odds": "31.0",
            "opp_odds": "80.0",
            "opponent": "Team B",
            "close_count": 3,
            "flip_count": 1,
            "winner": "Team A",
            "loser": "Team B",
            "wp": 110.5,
            "lp": 107.5,
            "margin": 3.0,
            "bench": "Bench Guy",
            "bpts": 20.0,
            "starter": "Starter Guy",
            "spts": 10.0,
            "delta": 10.0,
            "slot": "FLEX",
            "player": "Dropped Guy",
            "points": 15.0,
            "gave": "Old",
            "got": "New",
            "bubble_team": "Team C",
            "bubble_odds": "40.0",
            "next_week": 13,
            "next_opponent": "Team D",
            "weeks": "12, 13, 14",
        }
        parsed_fields = set()
        for style, deck in PLAYOFF_DECKS.items():
            lines = []
            for key, value in deck.items():
                if key in ("headings", "status_labels"):
                    continue
                if key == "status":
                    for status_lines in value.values():
                        lines.extend(status_lines)
                else:
                    lines.extend(value)
            for line in lines:
                for _, field, _, _ in Formatter().parse(line):
                    if field:
                        parsed_fields.add(field)
                line.format(**ctx)
        self.assertIn("team", parsed_fields)
        self.assertIn("odds", parsed_fields)
        self.assertIn("margin", parsed_fields)
        self.assertIn("bubble_team", parsed_fields)


# ---------------------------------------------------------------------------
# Generator integration
# ---------------------------------------------------------------------------

class PlayoffGeneratorTests(unittest.TestCase):
    def test_generate_recap_fetches_remaining_schedule_for_playoff_type(self):
        snapshot = {
            "requested_week": 11,
            "leagues": {
                "liga1": {
                    "league": {"name": "Test", "playoff_week_start": 15},
                    "week": 11,
                    "team_names": TEAM_NAMES,
                    "rosters": [],
                    "matchups": [],
                }
            },
        }
        fake_client = MagicMock()
        fake_client.__enter__.return_value = fake_client
        fake_client.matchups.side_effect = lambda league_id, week: [
            {"matchup_id": 1, "roster_id": 1},
            {"matchup_id": 1, "roster_id": 2},
        ] if week == 12 else []
        with patch.object(sleeper_recap, "load_snapshot", return_value=snapshot), \
                patch.object(sleeper_recap, "ensure_player_cache", return_value={}), \
                patch.object(sleeper_recap, "SleeperClient", return_value=fake_client), \
                patch.dict(sleeper_recap.LEAGUES, {"liga1": "123456789"}, clear=True), \
                patch.object(sleeper_recap, "league_recap", return_value="RECAP") as recap:
            result = sleeper_recap.generate_recap(
                "123456789", week=11, style="bromance", theme="none",
                recap_type="playoff",
            )
        self.assertEqual(result, "RECAP")
        kwargs = recap.call_args.kwargs
        self.assertEqual(kwargs["recap_type"], "playoff")
        self.assertEqual(kwargs["style"], "bromance")
        self.assertEqual(kwargs["playoff_schedule"], [(12, "1", "2")])

    def test_weekly_generation_does_not_fetch_extra_schedule(self):
        snapshot = {
            "requested_week": 11,
            "leagues": {
                "liga1": {
                    "league": {"name": "Test"},
                    "week": 11,
                    "team_names": TEAM_NAMES,
                    "rosters": [],
                    "matchups": [],
                }
            },
        }
        fake_client = MagicMock()
        fake_client.__enter__.return_value = fake_client
        with patch.object(sleeper_recap, "load_snapshot", return_value=snapshot), \
                patch.object(sleeper_recap, "ensure_player_cache", return_value={}), \
                patch.object(sleeper_recap, "SleeperClient", return_value=fake_client), \
                patch.dict(sleeper_recap.LEAGUES, {"liga1": "123456789"}, clear=True), \
                patch.object(sleeper_recap, "league_recap", return_value="RECAP") as recap:
            sleeper_recap.generate_recap("123456789", week=11)
        self.assertIsNone(recap.call_args.kwargs["playoff_schedule"])
        self.assertEqual(recap.call_args.kwargs["recap_type"], "weekly")
        fake_client.matchups.assert_not_called()


# ---------------------------------------------------------------------------
# Storage / routes / templates
# ---------------------------------------------------------------------------

class PlayoffRecapRouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        app_module.app.config.update(TESTING=True)
        cls._previous_loader = app_module.app.jinja_env.loader
        app_module.app.jinja_env.loader = FileSystemLoader(
            str(Path(app_module.__file__).resolve().parent / "templates")
        )
        cls.league_code = "PLY" + uuid.uuid4().hex[:9].upper()
        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO leagues (name, sleeper_league_id, league_code) VALUES (?, ?, ?)",
                ("Playoff League", "777777777777777777", cls.league_code),
            )
            cls.league_id = conn.execute(
                "SELECT id FROM leagues WHERE league_code = ?", (cls.league_code,)
            ).fetchone()["id"]
            conn.execute(
                "INSERT INTO teams (league_id, name, owner_name, sleeper_roster_id, "
                "username, password_hash) VALUES (?, ?, ?, ?, ?, ?)",
                (cls.league_id, "Playoff Team", "Owner", "1", "playoff-user", PASSWORD_HASH),
            )
            cls.team_id = conn.execute(
                "SELECT id FROM teams WHERE league_id = ?", (cls.league_id,)
            ).fetchone()["id"]
            conn.commit()
        finally:
            conn.close()

    @classmethod
    def tearDownClass(cls):
        app_module.app.jinja_env.loader = cls._previous_loader
        conn = get_db()
        try:
            conn.execute(
                "DELETE FROM sessions WHERE team_id IN "
                "(SELECT id FROM teams WHERE league_id = ?)",
                (cls.league_id,),
            )
            conn.execute("DELETE FROM recaps WHERE league_id = ?", (cls.league_id,))
            conn.execute("DELETE FROM teams WHERE league_id = ?", (cls.league_id,))
            conn.execute("DELETE FROM leagues WHERE id = ?", (cls.league_id,))
            conn.commit()
        finally:
            conn.close()

    def setUp(self):
        self.client = app_module.app.test_client()
        with self.client.session_transaction() as sess:
            sess["session_id"] = create_session(self.team_id)
            sess["_csrf_token"] = CSRF

    def _recaps(self):
        conn = get_db()
        try:
            return conn.execute(
                "SELECT * FROM recaps WHERE league_id = ? ORDER BY id",
                (self.league_id,),
            ).fetchall()
        finally:
            conn.close()

    def test_forms_offer_playoff_recap_type(self):
        dashboard = self.client.get(f"/l/{self.league_code}/dashboard")
        self.assertEqual(dashboard.status_code, 200)
        html = dashboard.get_data(as_text=True)
        self.assertIn('name="recap_type"', html)
        self.assertIn("Playoff recap", html)
        self.assertIn("data-recap-types", html)

        form = self.client.get(f"/l/{self.league_code}/recap/new")
        self.assertEqual(form.status_code, 200)
        html = form.get_data(as_text=True)
        self.assertIn('id="recap-type"', html)
        self.assertIn('value="playoff"', html)

    def test_manual_playoff_recap_is_stored_with_type(self):
        with patch.object(app_module, "_auto_backup"):
            response = self.client.post(
                f"/l/{self.league_code}/recap/new",
                data={
                    "_csrf_token": CSRF,
                    "week": "12",
                    "content": "Manual playoff recap body",
                    "recap_type": "playoff",
                    "style": "bromance",
                    "theme": "christmas",
                },
            )
        self.assertEqual(response.status_code, 302)
        recaps = self._recaps()
        self.assertTrue(recaps)
        latest = recaps[-1]
        self.assertEqual(latest["recap_type"], "playoff")
        self.assertEqual(latest["style"], "bromance")
        self.assertEqual(latest["theme"], "christmas")

    def test_invalid_or_missing_type_defaults_to_weekly(self):
        with patch.object(app_module, "_auto_backup"):
            for raw in (None, "nonsense"):
                data = {
                    "_csrf_token": CSRF,
                    "week": "12",
                    "content": "Weekly fallback body",
                }
                if raw is not None:
                    data["recap_type"] = raw
                response = self.client.post(
                    f"/l/{self.league_code}/recap/new", data=data
                )
                self.assertEqual(response.status_code, 302)
        types = [row["recap_type"] for row in self._recaps()]
        self.assertEqual(types[-1], "weekly")
        self.assertEqual(types[-2], "weekly")

    def test_generate_route_passes_type_and_saves_it(self):
        with patch("sleeper_recap.generate_recap", return_value="Generated playoff body") as gen, \
                patch.object(app_module, "_auto_backup"):
            response = self.client.post(
                f"/l/{self.league_code}/recap/generate",
                data={
                    "_csrf_token": CSRF,
                    "week": "13",
                    "style": "nfl_reporter",
                    "theme": "none",
                    "recap_type": "playoff",
                },
            )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(gen.call_args.kwargs["recap_type"], "playoff")
        latest = self._recaps()[-1]
        self.assertEqual(latest["recap_type"], "playoff")
        self.assertEqual(latest["content"], "Generated playoff body")
        self.assertEqual(latest["week"], 13)

    def test_playoff_recap_is_labelled_across_pages_and_rss(self):
        with patch.object(app_module, "_auto_backup"):
            self.client.post(
                f"/l/{self.league_code}/recap/new",
                data={
                    "_csrf_token": CSRF,
                    "week": "14",
                    "content": "Playoff view body",
                    "recap_type": "playoff",
                    "style": "nfl_reporter",
                    "theme": "none",
                },
            )
        recap_id = self._recaps()[-1]["id"]

        recap_page = self.client.get(
            f"/l/{self.league_code}/recap/{recap_id}"
        ).get_data(as_text=True)
        self.assertIn("Week 14 Playoff Recap", recap_page)
        self.assertIn("Playoff recap", recap_page)
        self.assertIn("Playoff view body", recap_page)

        league_page = self.client.get(
            f"/l/{self.league_code}"
        ).get_data(as_text=True)
        self.assertIn("Week 14 Playoff Recap", league_page)
        self.assertIn("Playoff recap", league_page)

        history_page = self.client.get(
            f"/l/{self.league_code}/history"
        ).get_data(as_text=True)
        self.assertIn("Playoff", history_page)
        self.assertIn("Playoff recap", history_page)

        dashboard = self.client.get(
            f"/l/{self.league_code}/dashboard"
        ).get_data(as_text=True)
        self.assertIn("Playoff recap", dashboard)

        rss = self.client.get(f"/l/{self.league_code}/feed.rss")
        self.assertEqual(rss.status_code, 200)
        rss_text = rss.get_data(as_text=True)
        self.assertIn("Week 14 Playoff Recap", rss_text)
        self.assertIn("Playoff view body", rss_text)

        share_page = self.client.get(
            f"/l/{self.league_code}/share/{recap_id}"
        ).get_data(as_text=True)
        self.assertIn("Playoff Recap", share_page)
        self.assertIn("Playoff view body", share_page)


class PlayoffStorageTests(unittest.TestCase):
    def test_legacy_recaps_table_migrates_with_weekly_default(self):
        old_path = config.DATABASE_PATH
        with tempfile.TemporaryDirectory() as tmp:
            legacy = os.path.join(tmp, "legacy.db")
            conn = sqlite3.connect(legacy)
            conn.execute(
                "CREATE TABLE recaps (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "league_id INTEGER NOT NULL, week INTEGER NOT NULL, content TEXT NOT NULL, "
                "created_by INTEGER, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"
            )
            conn.execute(
                "INSERT INTO recaps (league_id, week, content) VALUES (1, 5, 'old body')"
            )
            conn.commit()
            conn.close()
            try:
                config.DATABASE_PATH = legacy
                database.config.DATABASE_PATH = legacy
                init_db()
                conn = database.get_db()
                try:
                    columns = {
                        row[1] for row in conn.execute("PRAGMA table_info(recaps)")
                    }
                    row = conn.execute(
                        "SELECT recap_type FROM recaps WHERE week = 5"
                    ).fetchone()
                finally:
                    conn.close()
                self.assertIn("recap_type", columns)
                self.assertEqual(row["recap_type"], "weekly")
            finally:
                config.DATABASE_PATH = old_path
                database.config.DATABASE_PATH = old_path

    def test_backup_import_supports_legacy_and_playoff_recap_types(self):
        admin_client = app_module.app.test_client()
        with admin_client.session_transaction() as sess:
            sess["admin_authenticated"] = True
            sess["admin_authenticated_at"] = int(time.time())
            sess["_csrf_token"] = CSRF
        league_id = 910001
        code = "BKP" + uuid.uuid4().hex[:8].upper()
        payload = {
            "leagues": [{
                "id": league_id, "name": "Backup League",
                "sleeper_league_id": "888888888888888888",
                "league_code": code, "created_at": "2026-12-18 00:00:00",
            }],
            "teams": [],
            "recaps": [
                {
                    "id": 920001, "league_id": league_id, "week": 4,
                    "content": "legacy recap", "created_by": None,
                    "created_at": "2026-12-18 00:00:00",
                    "style": "nfl_reporter", "theme": "none",
                },
                {
                    "id": 920002, "league_id": league_id, "week": 5,
                    "content": "playoff recap", "created_by": None,
                    "created_at": "2026-12-18 00:00:00",
                    "style": "bromance", "theme": "none",
                    "recap_type": "playoff",
                },
            ],
            "webhooks": [],
        }
        try:
            with patch.object(app_module, "_auto_backup"):
                response = admin_client.post(
                    "/admin/import",
                    data={
                        "_csrf_token": CSRF,
                        "backup_file": (
                            BytesIO(json.dumps(payload).encode("utf-8")),
                            "backup.json",
                        ),
                    },
                    content_type="multipart/form-data",
                )
            self.assertEqual(response.status_code, 302)
            conn = get_db()
            try:
                rows = conn.execute(
                    "SELECT week, recap_type FROM recaps WHERE league_id = ? "
                    "ORDER BY week",
                    (league_id,),
                ).fetchall()
            finally:
                conn.close()
            self.assertEqual([(r["week"], r["recap_type"]) for r in rows],
                             [(4, "weekly"), (5, "playoff")])
        finally:
            conn = get_db()
            try:
                conn.execute("DELETE FROM recaps WHERE league_id = ?", (league_id,))
                conn.execute("DELETE FROM leagues WHERE id = ?", (league_id,))
                conn.commit()
            finally:
                conn.close()


if __name__ == "__main__":
    unittest.main()
