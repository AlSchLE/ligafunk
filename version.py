"""Ligafunk version and release notes."""

__version__ = "1.4.0"

# Changelog — latest first. Maintained in the repo for the /info page.
CHANGELOG = [
    {
        "version": "1.4.0",
        "date": "2026-12-18",
        "changes": [
            "Added a distinct playoff recap type (weekly or playoff) with selectable type in the dashboard generator and manual recap form.",
            "Playoff recaps add Monte-Carlo playoff odds, seeds, status labels, race tension, must-watch games and pivotal decisions to the usual weekly recap.",
            "Missing remaining schedules fall back to deterministic projected pairings and are labelled as projected.",
            "Recap type is stored per recap, migrated automatically for existing databases, included in backups/imports and shown as badge/title in recap, league, history, dashboard, share and RSS views.",
            "Added English and German playoff narration decks for both voices, compatible with all seasonal themes.",
        ],
    },
    {
        "version": "1.3.2",
        "date": "2026-12-02",
        "changes": [
            "Fixed a 500 error when logged-in users opened a recap page (wrong dashboard endpoint in the template).",
            "Fixed the homepage 'Log in to your team' button by adding the missing #team-login anchor target.",
            "Added regression tests for recap pages, homepage anchors and template endpoints.",
        ],
    },
    {
        "version": "1.3.1",
        "date": "2026-11-30",
        "changes": [
            "Template overrides under /opt/data now fall back to the bundled templates, so all pages and tests render when the override folder contains only a subset.",
            "Verified the app and test suite on Python 3.15.",
        ],
    },
    {
        "version": "1.3.0",
        "date": "2026-11-30",
        "changes": [
            "Expanded the weekly recap phrase decks in English and German to 228 and 233 building blocks.",
            "Added context-aware recap decks for shootouts, low-scoring grinds and steady top scorers.",
            "Recap decks no longer repeat a phrase back-to-back when a deck wraps around.",
        ],
    },
    {
        "version": "1.2.0",
        "date": "2026-11-27",
        "changes": [
            "Added a selectable Thanksgiving recap theme with turkey-day openers, closers, section headings and flavor lines.",
            "The Thanksgiving theme works with both recap voices (NFL Reporter and Football Bromance).",
        ],
    },
    {
        "version": "1.1.0",
        "date": "2026-11-18",
        "changes": [
            "Added team standings, matchup and record book with playoff tools.",
            "Added a trade advisor with offer checks and gap proposals.",
            "Added persistent dark / light theme toggle.",
            "Added a re-designed Sleeper-inspired UI (records, recap pages).",
            "Added direct team login on the homepage (no league code entry).",
            "Added recap style packs with seasonal themes.",
            "Hardened auth, sessions, webhooks, CSP and backups (secrets to env vars, CSRF on all forms).",
            "Improved layout legibility (primary button, recap separators, placeholdifiers).",
            "Added local-first SQLite persistence with Litestream.",
            "Waiver recommendations filtered to the positions the team actually uses (no kicker for DQDPV-FU).",
            "Team login now requires team code first, then username + password (two login cycles).",
        ],
    },
    {
        "version": "1.0.0",
        "date": "2026-11-18",
        "changes": [
            "Waiver recommendations filtered to the positions the team actually uses (no kicker for DQDPV-FU).",
            "Team login now requires team code first, then username + password (two login cycles).",
        ],
    },
]

VERSION = __version__
