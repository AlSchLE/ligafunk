"""Pure playoff-race analysis and bilingual narration decks.

The analysis uses only cached league data: standings, the recap week's
matchups and (optionally) the remaining regular-season schedule. When the
schedule is missing, the still-open weeks are paired deterministically so the
Monte-Carlo simulation still produces playoff odds.

Narration decks follow the same contract as style/theme decks: the ``Deck``
draws lines without replacement and templates only use the placeholders the
narrator supplies.
"""

from __future__ import annotations

import math
import random
from typing import Any

from recapcore.analyze import (
    bench_blunders,
    pair_matchups,
    standings,
    transaction_regrets,
)

CLOSE_GAME_MARGIN = 8.0
PLAYOFF_SIGMA = 18.0

STATUS_KEYS = ("clinched", "in_control", "bubble", "fringe", "eliminated")


# ---------------------------------------------------------------------------
# Pure analysis
# ---------------------------------------------------------------------------


def _setting(block: dict[str, Any], key: str, default: Any) -> Any:
    """Read a league setting from slim snapshots or raw Sleeper payloads."""
    league = block.get("league") or {}
    nested = league.get("settings") if isinstance(league.get("settings"), dict) else {}
    for source in (league, nested):
        value = source.get(key)
        if value not in (None, ""):
            return value
    return default


def _name(block: dict[str, Any], rid: Any) -> str:
    return (block.get("team_names") or {}).get(str(rid), f"Team {rid}")


def _record(wins: int, losses: int, ties: int) -> str:
    if ties:
        return f"{wins}-{losses}-{ties}"
    return f"{wins}-{losses}"


def _win_pct(wins: int, losses: int, ties: int) -> float:
    games = wins + losses + ties
    return (wins + 0.5 * ties) / games if games else 0.0


def _win_probability(strength_a: float, strength_b: float, sigma: float = PLAYOFF_SIGMA) -> float:
    """Normal approximation of P(team A beats team B), used for context only."""
    if sigma <= 0:
        return 1.0 if strength_a >= strength_b else 0.0
    diff = (strength_a - strength_b) / (sigma * math.sqrt(2.0))
    return 0.5 * (1.0 + math.erf(diff))


def _against(settings: dict[str, Any]) -> float:
    whole = float(settings.get("fpts_against") or 0)
    frac = float(settings.get("fpts_against_decimal") or 0)
    if frac >= 1:
        frac = frac / 100.0
    return whole + frac


def _resolve_schedule(
    team_ids: list[str],
    remaining_weeks: list[int],
    supplied: list[Any] | None,
    seed: str,
) -> tuple[dict[int, list[tuple[str, str]]], list[int]]:
    """Use real remaining matchups where available, pair the rest deterministically."""
    allowed = set(remaining_weeks)
    valid_teams = set(team_ids)
    by_week: dict[int, list[tuple[str, str]]] = {}
    for entry in supplied or []:
        if isinstance(entry, dict):
            raw = (entry.get("week"), entry.get("a"), entry.get("b"))
        else:
            try:
                raw = (entry[0], entry[1], entry[2])
            except (TypeError, KeyError, IndexError):
                continue
        try:
            week = int(raw[0])
        except (TypeError, ValueError):
            continue
        if week not in allowed:
            continue
        a, b = str(raw[1]), str(raw[2])
        if a == b or a not in valid_teams or b not in valid_teams:
            continue
        by_week.setdefault(week, []).append((a, b))

    rng = random.Random(f"{seed}:pairings")
    resolved: dict[int, list[tuple[str, str]]] = {}
    estimated: list[int] = []
    for week in remaining_weeks:
        games = by_week.get(week) or []
        if not games:
            shuffled = list(team_ids)
            rng.shuffle(shuffled)
            games = [
                (shuffled[i], shuffled[i + 1])
                for i in range(0, len(shuffled) - 1, 2)
            ]
            estimated.append(week)
        resolved[week] = games
    return resolved, estimated


def _status_key(
    prob: float,
    *,
    season_complete: bool,
    rank: int,
    playoff_teams: int,
) -> str:
    if season_complete:
        return "clinched" if rank <= playoff_teams else "eliminated"
    if prob >= 0.999:
        return "clinched"
    if prob <= 0.001:
        return "eliminated"
    if prob >= 0.75:
        return "in_control"
    if prob >= 0.25:
        return "bubble"
    return "fringe"


def _simulate(
    base: dict[str, dict[str, Any]],
    strength: dict[str, float],
    schedule_by_week: dict[int, list[tuple[str, str]]],
    playoff_teams: int,
    *,
    simulations: int,
    rng: random.Random,
) -> dict[str, dict[str, Any]]:
    teams = list(base)
    results = {
        rid: {
            "playoff": 0,
            "seeds": {index: 0 for index in range(1, len(teams) + 1)},
            "seed_sum": 0,
            "wins_sum": 0,
        }
        for rid in teams
    }
    games_flat = [
        (a, b)
        for week in sorted(schedule_by_week)
        for a, b in schedule_by_week[week]
    ]
    for _ in range(simulations):
        state = {rid: dict(values) for rid, values in base.items()}
        for a, b in games_flat:
            score_a = strength[a] + rng.gauss(0, PLAYOFF_SIGMA)
            score_b = strength[b] + rng.gauss(0, PLAYOFF_SIGMA)
            state[a]["pf"] += score_a
            state[b]["pf"] += score_b
            if score_a > score_b:
                state[a]["wins"] += 1
                state[b]["losses"] += 1
            elif score_b > score_a:
                state[b]["wins"] += 1
                state[a]["losses"] += 1
            else:
                state[a]["ties"] += 1
                state[b]["ties"] += 1
        ranked = sorted(
            teams,
            key=lambda rid: (
                _win_pct(state[rid]["wins"], state[rid]["losses"], state[rid]["ties"]),
                state[rid]["pf"],
            ),
            reverse=True,
        )
        for index, rid in enumerate(ranked, start=1):
            results[rid]["seeds"][index] += 1
            results[rid]["seed_sum"] += index
            results[rid]["wins_sum"] += state[rid]["wins"]
            if index <= playoff_teams:
                results[rid]["playoff"] += 1
    return results


def _decision_analysis(
    block: dict[str, Any],
    players: dict[str, dict[str, str]],
    week: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Close games of the recap week and decisions that would have flipped them."""
    matchups = [m for m in (block.get("matchups") or []) if isinstance(m, dict)]
    row_by_roster = {str(m.get("roster_id")): m for m in matchups}
    positions = (block.get("league") or {}).get("roster_positions") or []
    close_games: list[dict[str, Any]] = []
    flips: list[dict[str, Any]] = []

    for a, b in pair_matchups(matchups):
        if b is None:
            continue
        an, bn = _name(block, a.get("roster_id")), _name(block, b.get("roster_id"))
        ap = float(a.get("points") or 0)
        bp = float(b.get("points") or 0)
        if ap == bp:
            continue
        if ap > bp:
            winner_row, loser_row, winner, loser, wp, lp = a, b, an, bn, ap, bp
        else:
            winner_row, loser_row, winner, loser, wp, lp = b, a, bn, an, bp, ap
        margin = wp - lp
        if margin <= CLOSE_GAME_MARGIN:
            close_games.append(
                {
                    "week": week,
                    "winner": winner,
                    "loser": loser,
                    "wp": wp,
                    "lp": lp,
                    "margin": margin,
                }
            )
        blunders = bench_blunders(loser_row, positions, players)
        if blunders and blunders[0]["delta"] >= margin:
            best = blunders[0]
            flips.append(
                {
                    "kind": "bench",
                    "week": week,
                    "team": loser,
                    "opponent": winner,
                    "margin": margin,
                    **best,
                }
            )

    close_games.sort(key=lambda item: item["margin"])

    if players:
        for regret in transaction_regrets(block, players):
            rid = str(regret.get("roster_id"))
            team_row = row_by_roster.get(rid)
            if team_row is None:
                continue
            team_pts = float(team_row.get("points") or 0)
            opponent_row = None
            for other in matchups:
                if str(other.get("roster_id")) == rid:
                    continue
                if other.get("matchup_id") == team_row.get("matchup_id"):
                    opponent_row = other
                    break
            if opponent_row is None:
                continue
            opp_pts = float(opponent_row.get("points") or 0)
            if team_pts >= opp_pts:
                continue
            margin = opp_pts - team_pts
            opponent = _name(block, opponent_row.get("roster_id"))
            if regret.get("kind") == "drop":
                delta = float(regret.get("points") or 0)
                if delta >= margin:
                    flips.append(
                        {
                            "kind": "drop",
                            "week": week,
                            "team": regret.get("team") or _name(block, rid),
                            "opponent": opponent,
                            "margin": margin,
                            "delta": delta,
                            "points": delta,
                            "player": regret.get("player") or "Unknown",
                        }
                    )
            elif regret.get("kind") == "trade":
                delta = float(regret.get("delta") or 0)
                if delta > 0 and delta >= margin:
                    flips.append(
                        {
                            "kind": "trade",
                            "week": week,
                            "team": regret.get("team") or _name(block, rid),
                            "opponent": opponent,
                            "margin": margin,
                            "delta": delta,
                            "gave": regret.get("gave") or "—",
                            "got": regret.get("got") or "—",
                        }
                    )

    flips.sort(key=lambda item: float(item.get("delta") or 0) - float(item.get("margin") or 0), reverse=True)
    return close_games, flips[:6]


def playoff_analysis(
    block: dict[str, Any],
    players: dict[str, dict[str, str]] | None = None,
    *,
    week: int,
    remaining_schedule: list[Any] | None = None,
    simulations: int = 2000,
    seed: Any | None = None,
) -> dict[str, Any]:
    """Playoff odds, statuses, key games and pivotal decisions for one recap week."""
    players = players or {}
    week = int(week)
    base_seed = str(seed) if seed is not None else f"ligafunk:{week}"
    table = standings(block)
    roster_settings = {
        str(r.get("roster_id")): (r.get("settings") or {})
        for r in (block.get("rosters") or [])
        if isinstance(r, dict)
    }
    playoff_start = int(_setting(block, "playoff_week_start", 15) or 15)
    team_count = max(2, len(table))
    raw_playoff_teams = int(_setting(block, "playoff_teams", 6) or 6)
    playoff_teams = max(2, min(raw_playoff_teams, team_count))

    # Weeks that are still open after this recap week.
    remaining_weeks = (
        [w for w in range(week + 1, playoff_start)]
        if week < playoff_start
        else []
    )
    team_ids = [str(row["roster_id"]) for row in table]
    schedule_by_week, estimated_weeks = _resolve_schedule(
        team_ids, remaining_weeks, remaining_schedule, base_seed
    )

    base: dict[str, dict[str, Any]] = {}
    strength: dict[str, float] = {}
    for row in table:
        rid = str(row["roster_id"])
        settings = roster_settings.get(rid, {})
        games = int(row["wins"]) + int(row["losses"]) + int(row["ties"])
        ppg = float(row["pf"]) / games if games else 0.0
        base[rid] = {
            "wins": int(row["wins"]),
            "losses": int(row["losses"]),
            "ties": int(row["ties"]),
            "pf": float(row["pf"]),
        }
        strength[rid] = max(1.0, ppg) if games else 100.0

    sim_rng = random.Random(f"{base_seed}:sim:{week}:{playoff_start}")
    sim = _simulate(
        base,
        strength,
        schedule_by_week,
        playoff_teams,
        simulations=simulations,
        rng=sim_rng,
    )
    season_complete = not remaining_weeks
    games_left_by_team = {rid: 0 for rid in team_ids}
    for games in schedule_by_week.values():
        for a, b in games:
            games_left_by_team[a] = games_left_by_team.get(a, 0) + 1
            games_left_by_team[b] = games_left_by_team.get(b, 0) + 1

    rows: list[dict[str, Any]] = []
    for row in table:
        rid = str(row["roster_id"])
        result = sim[rid]
        prob = result["playoff"] / simulations if simulations else 0.0
        avg_seed = result["seed_sum"] / simulations if simulations else float(row["rank"])
        settings = roster_settings.get(rid, {})
        rows.append(
            {
                **row,
                "pa": _against(settings),
                "ppg": strength[rid],
                "games_played": int(row["wins"]) + int(row["losses"]) + int(row["ties"]),
                "games_left": games_left_by_team.get(rid, 0),
                "playoff_prob": prob,
                "avg_seed": avg_seed,
                "seed_distribution": [
                    {
                        "seed": index,
                        "count": count,
                        "pct": count / simulations if simulations else 0.0,
                    }
                    for index, count in sorted(result["seeds"].items())
                ],
                "status": _status_key(
                    prob,
                    season_complete=season_complete,
                    rank=int(row["rank"]),
                    playoff_teams=playoff_teams,
                ),
            }
        )

    by_team = {str(row["roster_id"]): row for row in rows}
    bubble = [
        row for row in rows
        if (not season_complete) and 0.05 < row["playoff_prob"] < 0.95
    ]

    # Remaining games ranked by how much they can swing the race.
    key_games: list[dict[str, Any]] = []
    for week_no in sorted(schedule_by_week):
        for a, b in schedule_by_week[week_no]:
            row_a, row_b = by_team.get(a), by_team.get(b)
            if not row_a or not row_b:
                continue
            pa, pb = row_a["playoff_prob"], row_b["playoff_prob"]
            factor_a, factor_b = 4 * pa * (1 - pa), 4 * pb * (1 - pb)
            stake = factor_a + factor_b
            # The "team" side is the one with more left to lose or gain.
            if factor_a > factor_b or (factor_a == factor_b and pa <= pb):
                team_row, opp_row = row_a, row_b
            else:
                team_row, opp_row = row_b, row_a
            key_games.append(
                {
                    "week": week_no,
                    "team": team_row["name"],
                    "opponent": opp_row["name"],
                    "team_id": str(team_row["roster_id"]),
                    "opponent_id": str(opp_row["roster_id"]),
                    "team_prob": team_row["playoff_prob"],
                    "opp_prob": opp_row["playoff_prob"],
                    "team_odds": f"{team_row['playoff_prob'] * 100:.1f}",
                    "opp_odds": f"{opp_row['playoff_prob'] * 100:.1f}",
                    "win_prob": _win_probability(
                        strength.get(str(team_row["roster_id"]), 100.0),
                        strength.get(str(opp_row["roster_id"]), 100.0),
                    ),
                    "stake": stake,
                }
            )
    key_games.sort(
        key=lambda g: (g["stake"], -abs(g["team_prob"] - g["opp_prob"])),
        reverse=True,
    )
    key_games = key_games[:3]

    close_games, flips = _decision_analysis(block, players, week)

    schedule_flat = [
        {"week": week_no, "a": a, "b": b, "estimated": week_no in estimated_weeks}
        for week_no in sorted(schedule_by_week)
        for a, b in schedule_by_week[week_no]
    ]

    return {
        "week": week,
        "season": (block.get("league") or {}).get("season"),
        "playoff_week_start": playoff_start,
        "playoff_teams": playoff_teams,
        "remaining_weeks": remaining_weeks,
        "season_complete": season_complete,
        "schedule": schedule_flat,
        "schedule_estimated": bool(estimated_weeks),
        "estimated_weeks": estimated_weeks,
        "simulations": simulations,
        "rows": rows,
        "bubble": bubble,
        "key_games": key_games,
        "close_games": close_games,
        "flips": flips,
    }


# ---------------------------------------------------------------------------
# Narration decks
# ---------------------------------------------------------------------------

PLAYOFF_DECKS: dict[str, dict[str, Any]] = {
    "nfl_reporter": {
        "headings": {
            "playoff_picture": "### Playoff picture",
            "playoff_tension": "### Race tension & must-watch games",
            "playoff_decisions": "### Pivotal decisions",
            "playoff_outlook": "### Playoff outlook",
        },
        "status_labels": {
            "clinched": "clinched",
            "in_control": "controls own destiny",
            "bubble": "on the bubble",
            "fringe": "needs help",
            "eliminated": "eliminated",
        },
        "openers": [
            "Week {week} is in the books, and the playoff race just got loud.",
            "Forget the box score for a second: Week {week} reshaped the entire playoff picture.",
            "The regular season is entering its heavyweight rounds. Here is the Week {week} playoff pulse.",
            "Week {week} had standings, scoreboard and playoff leverage all in one package.",
            "Some weeks are about bragging rights. Week {week} was about January football.",
        ],
        "closers": [
            "The math is getting louder every week. Sleep on the race and you wake up eliminated.",
            "That is the playoff board after Week {week}. Next week, somebody's season is on the clock.",
            "No moral victories from here on out. Only seeds, odds and scoreboard-watching.",
            "Week {week} is history. The race is not.",
        ],
        "status": {
            "clinched": [
                "{team} has locked it up: seed #{seed}, {record} and a {odds}% playoff probability with {games_left} game(s) left.",
                "Book the ticket. {team} is through at {odds}% — currently the #{seed} seed at {record}.",
                "{team} can breathe: {record}, #{seed} seed, {odds}% and nothing left to prove in the regular season.",
            ],
            "in_control": [
                "{team} controls its own fate: {record}, seed #{seed}, {odds}% playoff odds and {games_left} game(s) to protect it.",
                "Win and in belongs to {team}. At {odds}% and #{seed} in the table, the path is right in front of them.",
                "{team} sits at {odds}% for a reason: {record}, #{seed} seed, {pf} PF and the tiebreaker math on their side.",
            ],
            "bubble": [
                "{team} is right on the bubble: {record}, seed #{seed}, {odds}% playoff odds with {games_left} game(s) remaining.",
                "This is the definition of bubble football: {team} at {odds}%, #{seed} in the table, every snap now swings a season.",
                "{team} lives in the danger zone at {odds}% — {record}, #{seed} seed and zero room for a lineup mistake.",
            ],
            "fringe": [
                "{team} needs help: {record}, seed #{seed}, just {odds}% playoff odds with {games_left} game(s) left.",
                "{team} is still mathematically alive at {odds}%, but the scoreboard operators are not doing them any favors.",
                "At {odds}%, {team} needs a winning streak and a few favors from the teams above them.",
            ],
            "eliminated": [
                "{team}'s playoff hopes are gone: {odds}%, seed #{seed} and a {record} record that ran out of runway.",
                "The door is closed for {team}. {odds}% odds and #{seed} in the table means next stop is the consolation bracket.",
                "Mathematically done: {team} at {odds}% with {record} and no path back into the playoff field.",
            ],
        },
        "tension": [
            "The tension meter is red: {count} team(s) are still alive on the bubble with {games_left} week(s) of regular-season football left.",
            "Welcome to the pressure cooker. {top} leads the field, but {count} team(s) are still fighting for their playoff lives.",
            "Every remaining week is a referendum now. {count} team(s) sit in the bubble zone behind {top}.",
            "The race is tight enough that scoreboard-watching is now a fantasy position. {count} team(s) are in the danger zone.",
        ],
        "must_win": [
            "Must-watch: Week {week} — {team} ({team_odds}%) vs. {opponent} ({opp_odds}%). One result moves the whole bracket.",
            "Circle Week {week}: {team} vs. {opponent}. {team} is at {team_odds}%; {opponent} sits at {opp_odds}%.",
            "Highest-leverage game on the board: {team} ({team_odds}%) meets {opponent} ({opp_odds}%).",
            "Swing game alert for Week {week}: {team} and {opponent} both need it, and the seeding math knows it.",
        ],
        "no_games": [
            "The regular-season schedule is finished, so the bracket is locked and the odds are final.",
            "No regular-season games remain: the seed list is official.",
            "That is the final board: every seed is set, every tiebreaker has spoken.",
        ],
        "schedule_note": [
            "No remaining matchups were available from Sleeper, so the projection pairs teams for Week(s) {weeks}.",
            "Remaining schedule projected for Week(s) {weeks}; actual matchups were not available.",
            "Schedule caveat: Week(s) {weeks} are projected pairings, not confirmed Sleeper matchups.",
        ],
        "decisions": [
            "Week {week} produced {close_count} close game(s) and {flip_count} decision(s) that could have flipped the result.",
            "Zoom in on the margins: {close_count} game(s) finished within one score, and {flip_count} lineup or roster call(s) changed the outcome.",
            "The fine print matters this time of year: {close_count} close finish(es) and {flip_count} pivotal what-if(s) in Week {week}.",
        ],
        "close_game": [
            "Final margin {margin:.2f}: {winner} edged {loser}, {wp:.2f} to {lp:.2f}.",
            "{winner} survives {loser} by {margin:.2f} — a single lineup switch from changing the standings.",
            "Photo finish: {winner} {wp:.2f}, {loser} {lp:.2f}.",
        ],
        "flip_bench": [
            "What-if: {team} left {bench} ({bpts:.2f}) on the bench over {starter} ({spts:.2f}) at {slot}. That {delta:.2f}-point edge would have flipped a {margin:.2f}-point loss to {opponent}.",
            "{team} lost to {opponent} by {margin:.2f}, but benched {bench} ({bpts:.2f}) behind {starter} ({spts:.2f}). Swap it and the result flips.",
            "Painful bench call for {team}: {bench} outscored {starter} by {delta:.2f} at {slot}. The {margin:.2f}-point margin says it mattered.",
        ],
        "flip_drop": [
            "What-if for {team}: dropped {player} scored {points:.2f} this week — enough to flip the {margin:.2f}-point loss to {opponent}.",
            "{team} cut {player}, who then put up {points:.2f}. That would have covered the {margin:.2f}-point gap against {opponent}.",
            "Waiver regret for {team}: {player} went off for {points:.2f} after the drop, more than the {margin:.2f} points separating them from {opponent}.",
        ],
        "flip_trade": [
            "{team} gained {delta:.2f} in the {gave} for {got} trade, which would have flipped the {margin:.2f}-point loss to {opponent}.",
            "Trade regret for {team}: {got} outscored {gave} by {delta:.2f}, enough to erase the {margin:.2f}-point deficit to {opponent}.",
            "The {gave} for {got} deal gave {team} a {delta:.2f}-point edge this week, just more than the {margin:.2f}-point margin against {opponent}.",
        ],
        "no_flip": [
            "No bench or roster decision in Week {week} would have flipped a result. Coaches, enjoy the rare quiet week.",
            "The close games stayed close, but the lineup cards held up: no what-if flips in Week {week}.",
            "Zero regret audits came back dirty in Week {week}: the right players started when it mattered.",
        ],
        "no_decisions": [
            "No close finishes or result-flipping decisions in Week {week}. The scoreboard kept its distance.",
            "Week {week} was short on drama at the buzzer: no close games, no what-if lineup calls.",
            "No buzzer-beaters and no hindsight regrets from Week {week} — a rare clean sheet for the decision desk.",
        ],
        "outlook": [
            "{top} holds the #{top_seed} seed with {top_odds}% playoff odds, but {bubble_team} ({bubble_odds}%) is lurking in the race.",
            "The road from here: {top} leads the field at {top_odds}%, while {bubble_team} and {count} bubble team(s) keep scoreboard-watching.",
            "Next up: Week {next_week}, {top} vs. {next_opponent}. After that, the margin for error is gone.",
            "The top seed is {top}'s to lose at {top_odds}%. Watch {bubble_team} ({bubble_odds}%) as the danger team nobody wants to face.",
        ],
    },
    "bromance": {
        "headings": {
            "playoff_picture": "### Playoff-Rennen",
            "playoff_tension": "### Nervenkitzel & Schicksalsspiele",
            "playoff_decisions": "### Entscheidende Momente",
            "playoff_outlook": "### Ausblick auf die Playoffs",
        },
        "status_labels": {
            "clinched": "sicher qualifiziert",
            "in_control": "hat alles in eigener Hand",
            "bubble": "auf der Kippe",
            "fringe": "braucht Hilfe",
            "eliminated": "raus",
        },
        "openers": [
            "Week {week} ist durch, und das Playoff-Rennen hat gerade laut geräuspert.",
            "Kurz den Box Score beiseite: Week {week} hat die komplette Playoff-Landschaft umsortiert.",
            "Der Regular Season geht in die Schwergewichtsrunden. Hier ist der Playoff-Puls zu Week {week}.",
            "Week {week} hatte Tabelle, Scoreboard und Playoff-Hebel in einem Paket.",
            "Manche Wochen sind fürs Prahlen. Week {week} war fürs Januar-Football.",
        ],
        "closers": [
            "Die Rechnung wird jede Woche lauter. Wer das Rennen verschläft, wacht eliminiert auf.",
            "Das ist das Playoff-Board nach Week {week}. Nächste Woche tickt für jemanden die Saison-Uhr.",
            "Ab jetzt gibt es keine moralischen Siege mehr. Nur Seeds, Quoten und Scoreboard-Schauen.",
            "Week {week} ist Geschichte. Das Rennen nicht.",
        ],
        "status": {
            "clinched": [
                "{team} hat's eingetütet: Seed #{seed}, {record} und {odds}% Playoff-Chance bei noch {games_left} Spiel(en).",
                "Ticket gebucht. {team} steht bei {odds}% — aktuell Seed #{seed} mit {record}.",
                "{team} kann durchatmen: {record}, Seed #{seed}, {odds}% und im Regular Season nichts mehr zu beweisen.",
            ],
            "in_control": [
                "{team} hat es selbst in der Hand: {record}, Seed #{seed}, {odds}% Playoff-Chance und noch {games_left} Spiel(e).",
                "Sieg-und-dabei ist bei {team} angesagt: {odds}% und #{seed} — der Weg liegt direkt vor ihnen.",
                "{team} steht bei {odds}%: {record}, Seed #{seed}, {pf} PF und die Tiebreaker-Rechnung spricht für sie.",
            ],
            "bubble": [
                "{team} steht auf der Kippe: {record}, Seed #{seed}, {odds}% Playoff-Chance bei noch {games_left} Spiel(en).",
                "Bubble-Football pur: {team} bei {odds}%, #{seed} in der Tabelle — jeder Snap entscheidet jetzt über die Saison.",
                "{team} lebt in der Gefahrenzone: {odds}%, {record}, Seed #{seed} und null Platz für einen Lineup-Fehler.",
            ],
            "fringe": [
                "{team} braucht Hilfe: {record}, Seed #{seed}, nur {odds}% Playoff-Chance bei noch {games_left} Spiel(en).",
                "{team} ist rechnerisch noch am Leben bei {odds}%, aber die Teams darüber machen keine Geschenke.",
                "Bei {odds}% braucht {team} eine Siegesserie und ein paar Gefallen von oben.",
            ],
            "eliminated": [
                "Für {team} ist es vorbei: {odds}%, Seed #{seed} und {record} mit leerem Tank.",
                "Die Tür ist zu für {team}. {odds}% und #{seed} bedeuten: Willkommen im Trost-Bracket.",
                "Rechnerisch erledigt: {team} bei {odds}% mit {record} und kein Weg zurück ins Playoff-Feld.",
            ],
        },
        "tension": [
            "Das Spannungsbarometer schlägt aus: {count} Team(s) zittern noch auf der Bubble, {games_left} Regular-Season-Woche(n) stehen noch aus.",
            "Willkommen im Druckkessel. {top} führt das Feld, aber {count} Team(s) kämpfen noch ums Überleben.",
            "Jede verbleibende Woche ist jetzt ein Referendum. {count} Team(s) hängen hinter {top} in der Bubble-Zone.",
            "Das Rennen ist so eng, dass Scoreboard-Schauen zur Fantasy-Position wird. {count} Team(s) stehen in der Gefahrenzone.",
        ],
        "must_win": [
            "Pflichttermin: Week {week} — {team} ({team_odds}%) gegen {opponent} ({opp_odds}%). Ein Ergebnis verschiebt das ganze Bracket.",
            "Kreuz im Kalender bei Week {week}: {team} gegen {opponent}. {team} bei {team_odds}%, {opponent} bei {opp_odds}%.",
            "Das Spiel mit dem meisten Playoff-Hebel: {team} ({team_odds}%) trifft {opponent} ({opp_odds}%).",
            "Swing-Spiel-Alarm für Week {week}: {team} und {opponent} brauchen es beide, und die Seed-Mathematik weiß das.",
        ],
        "no_games": [
            "Die Regular Season ist durch — das Bracket steht und die Quoten sind final.",
            "Keine Regular-Season-Spiele mehr: Die Seed-Liste ist offiziell.",
            "Das ist das finale Board: Alle Seeds stehen, alle Tiebreaker haben gesprochen.",
        ],
        "schedule_note": [
            "Von Sleeper waren keine Restspiele verfügbar, deshalb werden die Paarungen für Week(s) {weeks} projiziert.",
            "Restprogramm für Week(s) {weeks} projiziert; echte Matchups waren nicht verfügbar.",
            "Schedule-Hinweis: Week(s) {weeks} sind projizierte Paarungen, keine bestätigten Sleeper-Matchups.",
        ],
        "decisions": [
            "Week {week} brachte {close_count} knappe(s) Spiel(e) und {flip_count} Entscheidung(en), die das Ergebnis hätten kippen können.",
            "Ran an die Details: {close_count} Spiel(e) endeten innerhalb eines Scores, und {flip_count} Lineup- oder Kader-Call(s) hätten alles gedreht.",
            "Im Kleingedruckten steckt die Wahrheit: {close_count} enge Finishes und {flip_count} entscheidende What-ifs in Week {week}.",
        ],
        "close_game": [
            "Endstand {margin:.2f}: {winner} zieht gegen {loser} mit {wp:.2f} zu {lp:.2f} knapp den Kopf aus der Schlinge.",
            "{winner} überlebt {loser} mit {margin:.2f} — ein Lineup-Wechsel und die Tabelle sähe anders aus.",
            "Fotofinish: {winner} {wp:.2f}, {loser} {lp:.2f}.",
        ],
        "flip_bench": [
            "What-if: {team} ließ {bench} ({bpts:.2f}) für {starter} ({spts:.2f}) auf der Bank — auf {slot}. Diese {delta:.2f} Punkte hätten die {margin:.2f}-Punkte-Niederlage gegen {opponent} gedreht.",
            "{team} verlor mit {margin:.2f} gegen {opponent}, parkte aber {bench} ({bpts:.2f}) hinter {starter} ({spts:.2f}). Tausch die beiden und das Ergebnis kippt.",
            "Schmerzhafte Bank-Entscheidung für {team}: {bench} übertraf {starter} um {delta:.2f} auf {slot}. Bei {margin:.2f} Punkten Differenz sagt die Rechnung: das war wichtig.",
        ],
        "flip_drop": [
            "What-if für {team}: Der gedroppte {player} scored {points:.2f} — genug, um die {margin:.2f}-Punkte-Niederlage gegen {opponent} zu kippen.",
            "{team} entließ {player}, der dann {points:.2f} auflegte. Das hätte die {margin:.2f}-Punkte-Lücke gegen {opponent} geschlossen.",
            "Waiver-Reue für {team}: {player} legte nach dem Drop {points:.2f} hin — mehr als die {margin:.2f} Punkte, die gegen {opponent} fehlten.",
        ],
        "flip_trade": [
            "{team} gewann {delta:.2f} im {gave}-für-{got}-Trade — genug, um die {margin:.2f}-Punkte-Niederlage gegen {opponent} zu drehen.",
            "Trade-Reue für {team}: {got} übertraf {gave} um {delta:.2f} und hätte das {margin:.2f}-Punkte-Defizit gegen {opponent} ausradiert.",
            "Der {gave}-für-{got}-Deal brachte {team} {delta:.2f} Punkte Vorsprung — knapp mehr als die {margin:.2f} Punkte Rückstand gegen {opponent}.",
        ],
        "no_flip": [
            "Keine Bank- oder Kader-Entscheidung in Week {week} hätte ein Ergebnis gedreht. Trainer, genießt die seltene Ruhewoche.",
            "Die knappen Spiele blieben knapp, aber die Lineup-Karten hielten: keine What-if-Flips in Week {week}.",
            "Null dreckige Reue-Audits in Week {week}: Die richtigen Spieler standen, wenn es zählte.",
        ],
        "no_decisions": [
            "Keine knappen Finishes und keine ergebnisdrehenden Entscheidungen in Week {week}. Das Scoreboard hielt Abstand.",
            "Week {week} war arm an Drama in der Schlusssekunde: keine engen Spiele, keine What-if-Lineup-Calls.",
            "Keine Buzzer-Beater und keine Hindsight-Reue aus Week {week} — ein seltener sauberer Sheet für den Entscheidungs-Tisch.",
        ],
        "outlook": [
            "{top} hält Seed #{top_seed} mit {top_odds}% Playoff-Chance, aber {bubble_team} ({bubble_odds}%) lauert im Rennen.",
            "Der Weg von hier: {top} führt bei {top_odds}%, während {bubble_team} und {count} Bubble-Team(s) weiter Scoreboard schauen.",
            "Als Nächstes: Week {next_week}, {top} gegen {next_opponent}. Danach gibt es keinen Fehlerspielraum mehr.",
            "Der Top-Seed gehört {top} — bei {top_odds}%. Watch out vor {bubble_team} ({bubble_odds}%) als Gefahrenteam, gegen das niemand spielen will.",
        ],
    },
}
