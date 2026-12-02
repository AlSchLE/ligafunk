"""Regression test for the homepage team-login anchor."""

import os
import secrets
import tempfile
import unittest
from pathlib import Path

_TMP = tempfile.TemporaryDirectory()
os.environ["DATABASE_PATH"] = os.path.join(_TMP.name, "test_home_page.db")
os.environ["SECRET_KEY"] = secrets.token_hex(32)
os.environ.pop("RENDER", None)
os.environ.pop("FORCE_HTTPS", None)

from jinja2 import FileSystemLoader  # noqa: E402

import app as app_module  # noqa: E402
import config  # noqa: E402
import database  # noqa: E402
from database import init_db  # noqa: E402

config.DATABASE_PATH = os.environ["DATABASE_PATH"]
database.config.DATABASE_PATH = os.environ["DATABASE_PATH"]


class HomePageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        app_module.app.config.update(TESTING=True)
        # Test the bundled template even when /opt/data provides an override.
        cls._previous_loader = app_module.app.jinja_env.loader
        app_module.app.jinja_env.loader = FileSystemLoader(
            str(Path(app_module.__file__).resolve().parent / "templates")
        )

    @classmethod
    def tearDownClass(cls):
        app_module.app.jinja_env.loader = cls._previous_loader

    def test_team_login_cta_has_anchor_target(self):
        html = app_module.app.test_client().get("/").get_data(as_text=True)

        self.assertIn('href="#team-login"', html)
        self.assertIn('id="team-login"', html)


if __name__ == "__main__":
    unittest.main()
