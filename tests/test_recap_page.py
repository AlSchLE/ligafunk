"""Regression tests for opening recap pages (public and logged in)."""

import os
import re
import secrets
import tempfile
import unittest
from pathlib import Path

_TMP = tempfile.TemporaryDirectory()
os.environ["DATABASE_PATH"] = os.path.join(_TMP.name, "test_recap_page.db")
os.environ["SECRET_KEY"] = secrets.token_hex(32)
os.environ.pop("RENDER", None)
os.environ.pop("FORCE_HTTPS", None)

from jinja2 import FileSystemLoader  # noqa: E402

import app as app_module  # noqa: E402
import config  # noqa: E402
import database  # noqa: E402
from database import create_session, get_db, hash_password, init_db  # noqa: E402

config.DATABASE_PATH = os.environ["DATABASE_PATH"]
database.config.DATABASE_PATH = os.environ["DATABASE_PATH"]

PASSWORD_HASH = hash_password(secrets.token_urlsafe(24))
LEAGUE_CODE = "RECAP01"


class RecapPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO leagues (name, sleeper_league_id, league_code) VALUES (?, ?, ?)",
                ("Recap League", "555555555555555555", LEAGUE_CODE),
            )
            league_id = conn.execute(
                "SELECT id FROM leagues WHERE league_code = ?", (LEAGUE_CODE,)
            ).fetchone()["id"]
            conn.execute(
                "INSERT INTO teams (league_id, name, owner_name, sleeper_roster_id, username, password_hash) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (league_id, "Recap Team", "Robin", "1", "robin-recap", PASSWORD_HASH),
            )
            team_id = conn.execute(
                "SELECT id FROM teams WHERE league_id = ?", (league_id,)
            ).fetchone()["id"]
            conn.execute(
                "INSERT INTO recaps (league_id, week, content) VALUES (?, ?, ?)",
                (league_id, 12, "Recap body for the regression test."),
            )
            recap_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
            conn.commit()
        finally:
            conn.close()

        cls.team_id = team_id
        cls.recap_id = recap_id
        app_module.app.config.update(TESTING=True)
        # Test the bundled template even when /opt/data provides an override.
        cls._previous_loader = app_module.app.jinja_env.loader
        app_module.app.jinja_env.loader = FileSystemLoader(
            str(Path(app_module.__file__).resolve().parent / "templates")
        )

    @classmethod
    def tearDownClass(cls):
        app_module.app.jinja_env.loader = cls._previous_loader

    def _client(self, logged_in):
        client = app_module.app.test_client()
        if logged_in:
            with client.session_transaction() as sess:
                sess["session_id"] = create_session(self.team_id)
        return client

    def _url(self):
        return f"/l/{LEAGUE_CODE}/recap/{self.recap_id}"

    def test_public_recap_opens(self):
        response = self._client(False).get(self._url())

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("Recap body for the regression test.", html)
        self.assertIn(f"/l/{LEAGUE_CODE}", html)

    def test_logged_in_recap_opens_and_links_dashboard(self):
        response = self._client(True).get(self._url())

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("Recap body for the regression test.", html)
        self.assertIn(f"/l/{LEAGUE_CODE}/dashboard", html)

    def test_template_url_for_endpoints_exist(self):
        endpoints = set(app_module.app.view_functions)
        missing = []
        for path in (Path(app_module.__file__).resolve().parent / "templates").glob("*.html"):
            text = path.read_text(encoding="utf-8")
            for name in re.findall(
                r"url_for\(\s*['\"]([A-Za-z_][A-Za-z0-9_]*)['\"]", text
            ):
                if name not in endpoints:
                    missing.append(f"{path.name}: {name}")

        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
