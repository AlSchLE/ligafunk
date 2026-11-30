"""English recap phrases, ESPN / fantasy-blog register.

Drawn without replacement inside one recap so catchphrases do not echo.
Templates are filled with real scores, names, and margins.
"""

from __future__ import annotations

import random
from typing import Any


class Deck:
    """Draw phrases without replacement so one recap never repeats a line."""

    def __init__(self, lines: list[str], rng: random.Random | None = None) -> None:
        self._src = [x for x in lines if x]
        self._bag: list[str] = []
        self._last: str | None = None
        self._rng = rng or random

    def _refill(self) -> None:
        self._bag = self._src[:]
        self._rng.shuffle(self._bag)
        # Avoid the same phrase twice in a row when a deck wraps around.
        if len(self._bag) > 1 and self._bag[-1] == self._last:
            swap = self._rng.randrange(len(self._bag) - 1)
            self._bag[-1], self._bag[swap] = self._bag[swap], self._bag[-1]

    def draw(self, **kwargs: Any) -> str:
        if not self._src:
            return ""
        if not self._bag:
            self._refill()
        text = self._bag.pop()
        self._last = text
        if kwargs:
            return text.format(**kwargs)
        return text


LEAGUE_OPENERS = [
    "Week {week} is in the books. The box scores are final; the group chat is not.",
    "Sunday's over, the waiver wire is loading, and somebody locked the wrong flex.",
    "Week {week} recap: eight managers, one scoreboard, zero alibis until Tuesday.",
    "From the early window to the late slate — here's how Week {week} actually shook out.",
    "No national TV truck in this league. Still plenty of scoreboard watching.",
    "The pads are off. The points stay. Welcome to the Week {week} film session.",
    "Fantasy football, unfiltered. Week {week} without the benefit of the doubt.",
    "If you muted notifications, this is what you missed in Week {week}.",
    "Another Sunday in the books. Let's go to the film, then to the standings.",
    "Week {week}: smash spots, busts, and at least one lineup that belongs in a museum.",
    "The slate is closed, the receipts are public, and Week {week} has thoughts.",
    "Week {week} delivered a little bit of everything — except mercy for the team that forgot to set a lineup.",
    "Pull up a chair. Week {week} has highlights, lowlights, and a few decisions to appeal.",
    "The scoreboard has spoken for Week {week}. The group chat is still filing motions.",
    "Week {week}: contenders took care of business, and somebody else took a nap on the flex.",
    "Another week of fake football, real emotions. Here's the Week {week} tape.",
]

MATCH_LEADS = [
    "{away} and {home} spent the weekend in the same scoreboard. Only one left happy.",
    "Next on the slate: {away} vs {home}. The box score does the talking.",
    "{home} drew {away}. On paper it was a game. In the app it was a verdict.",
    "Matchup watch: {away} against {home}, with no bye-week excuses available.",
    "{away} wanted a shootout. {home} wanted a win. The numbers picked a side.",
    "Set your lineups, live with them: {away} vs {home}.",
    "A full slate later, {away} and {home} finally have a result.",
    "This one was circled. {away} vs {home} is no longer theoretical.",
    "{away} walked in with a plan. {home} walked in with points.",
    "Fantasy's version of a 1 p.m. window: {away} and {home}, no commercial break.",
    "The projection models had opinions. {away} and {home} had actual football.",
    "Call it a measuring-stick game if you want. {away} vs {home} still had to play it.",
    "{away} and {home} put their seasons on the same Sunday. The scoreboard kept the receipts.",
    "Two lineups, one result: {away} vs {home}, no replay available.",
    "{away} brought the roster. {home} brought the receipts. Let's see which one cashed.",
    "The tale of the tape: {away} and {home}, with the standings watching.",
    "{home} hosted {away} in the only way fantasy allows — through a box score and a group chat.",
    "Week {week} pairing: {away} and {home}, both convinced they had the better build.",
]

BLOWOUT = [
    "{margin:.0f}-point gap. That's not a game, that's a statement win.",
    "{winner} dropped {wp:.1f} and sent {loser} home early. Final margin: {margin:.1f}.",
    "Blowout. {loser} never reached the red zone of this matchup.",
    "{winner} put {wp:.1f} on the board; {loser} answered with {lp:.1f}. Microphone drop.",
    "This one was over before the late window. {winner} by {margin:.1f}.",
    "{loser} is still looking for the reset button. {winner} does not need one.",
    "If this were the NFL, the backups would have been in. Margin: {margin:.1f}.",
    "{winner} won in cruise control. {loser} won a very expensive lesson.",
    "Put a fork in it: {winner} by {margin:.1f}, {loser} searching for a pulse.",
    "{winner} smashed. {loser} busted. The standings will remember.",
    "No comeback script in the drawer. {winner} slammed the door.",
    "League-winning vibe from {winner}. League-hurting afternoon for {loser}.",
    "The kind of score that makes you hide the app. {winner} +{margin:.1f}.",
    "Trash-time points could not save {loser}. {winner} had already cashed.",
    "{winner} turned this into a laugher. {loser} provided the laugh track.",
    "No suspense, no late-window hope. {winner} by {margin:.1f}.",
    "{loser} needed a miracle. The box score sent it to voicemail.",
    "{winner} won the matchup and probably the waiver priority argument too.",
    "This was less a matchup and more a public service announcement from {winner}.",
    "{loser} got the full {margin:.1f}-point tour of the woodshed.",
]

CLOSE = [
    "{margin:.2f} points. That's a drop, an extra point, a wrong flex.",
    "One-possession game, fantasy edition: {winner} {wp:.2f}, {loser} {lp:.2f}.",
    "Photo finish. Replay booth gives it to {winner} by {margin:.2f}.",
    "{loser} had this on a string until the last score trickled in. Short by {margin:.2f}.",
    "Monday-morning heartburn. {winner} tripped over the goal line.",
    "If {loser} starts the bench piece, this chat is a different color tonight.",
    "{margin:.2f} points — an NFL field goal, a fantasy friendship on probation.",
    "Walk-off energy. {winner} survives, {loser} stares at the bench.",
    "Too tight for trash talk. Barely enough for a W: {winner} by {margin:.2f}.",
    "This is why you don't punch out at 1:05. {winner} needed every leftover point.",
    "Coin-flip matchup, ugly landing: {winner} over {loser} by a rounding error.",
    "Start/sit decided this more than the skill players. Margin {margin:.2f} to {winner}.",
    "A single stat correction could flip this. {winner} survives by {margin:.2f}.",
    "{loser} loses by {margin:.2f}, which is fantasy for 'check the bench, then cry'.",
    "This one came down to the last kneel-down. {winner} by {margin:.2f}.",
    "{winner} and {loser} traded punches until the final box score. Margin: {margin:.2f}.",
    "The gap was {margin:.2f}. The emotional damage was considerably larger.",
    "{loser} can blame the kicker, the weather, or the app. {margin:.2f} is the real answer.",
]

SOLID = [
    "Workmanlike W: {winner} {wp:.1f}, {loser} {lp:.1f}, gap {margin:.1f}.",
    "{winner} controlled the matchup without turning it into a show. {loser} trails by {margin:.1f}.",
    "Not a blowout, not a thriller — {winner} did the job, {loser} never found a boom game.",
    "{wp:.1f} to {lp:.1f}. {winner} won the middle of the box score.",
    "Business trip. {winner} takes what the slate gives; {loser} left too much on the pine.",
    "Margin {margin:.1f}: enough to win, not enough to screenshot. {winner} will take it.",
    "{loser} hung around until the bench points never arrived. {winner} cashes anyway.",
    "The kind of win that builds a record in Week {week}. Quiet, then official.",
    "Floor over ceiling this time. {winner} was just more consistent than {loser}.",
    "No league-winning explosion required. {winner} stacked enough good-not-great lines.",
    "{winner} won the start/sit battle as much as the talent battle.",
    "A palatable {margin:.1f}-point cushion. {loser} was in it, never ahead of it.",
    "{winner} handled business: {wp:.1f} to {lp:.1f}, no drama requested.",
    "Not pretty, but professional. {winner} by {margin:.1f}.",
    "{winner} kept {loser} at arm's length all weekend. Final gap: {margin:.1f}.",
    "The matchup never really tilted. {winner} led, {loser} chased, {margin:.1f} was enough.",
    "{winner} found the floor and stayed above it. {loser} never found the ceiling.",
    "A {margin:.1f}-point win with no highlight reel required. {winner} banks it.",
]

SHOOTOUT = [
    "{winner} and {loser} turned the scoreboard into a pinball machine. {wp:.1f} to {lp:.1f}.",
    "Defense was optional: {winner} outlasted {loser} in a {margin:.1f}-point track meet.",
    "This was a shootout, not a matchup. {winner} had the last bucket.",
    "Both lineups showed up to score. Only {winner} showed up to win.",
    "{wp:.1f} vs {lp:.1f} — the kind of week that makes the rest of the league check the scoring settings.",
    "Offense everywhere, answers nowhere for {loser}. {winner} wins the track meet.",
]

GRIND = [
    "Neither lineup made it look easy. {winner} grinds out {wp:.1f} to {lp:.1f}.",
    "Low score, high blood pressure. {winner} survives a {margin:.1f}-point rock fight.",
    "This was not a masterpiece. {winner} simply had one more pulse than {loser}.",
    "The scoreboard looked like a defensive struggle. {winner} will take the ugly W.",
    "{winner} won with {wp:.1f} — not a number you frame, but a number that counts.",
    "Somebody had to win it. {winner} did, by {margin:.1f}, without style points.",
]

STAR_LINES = [
    "Player of the matchup: {name} with {pts:.1f} — the tape had a starring role.",
    "{name} ({pts:.1f}) carried the stack. Everyone else was complementary.",
    "Boom alert: {name} at {pts:.1f} from a starting slot.",
    "Stat of the night: {name} {pts:.1f}. The rest is context.",
    "{name} posted {pts:.1f} and made the projection look shy.",
    "Ceiling unlocked: {name} {pts:.1f}. That's a smash week.",
    "Without {name} ({pts:.1f}) this box score is a different movie.",
    "{name} went nuclear ({pts:.1f}). Set-and-forget paid the bill.",
    "The slate's best line in this game: {name}, {pts:.1f}, no apology.",
    "Volume met efficiency. {name} turned it into {pts:.1f}.",
    "{name} made the box score look edited: {pts:.1f}.",
    "The {pts:.1f} from {name} was the engine, the exhaust, and the stereo.",
    "{name} ({pts:.1f}) was the reason the projection needed a lawyer.",
    "Certified league-winner line: {name}, {pts:.1f}.",
    "{name} spent Sunday deleting doubt: {pts:.1f}.",
    "The matchup had a cheat code and it was {name} ({pts:.1f}).",
]

STAR_STEADY = [
    "{name} led the way with a steady {pts:.1f}.",
    "Top line of the matchup: {name}, {pts:.1f}. Not flashy, just useful.",
    "{name} did the heavy lifting at {pts:.1f}.",
    "The best starter on the board: {name} with {pts:.1f}.",
    "{name} kept the floor high at {pts:.1f}.",
    "Quietly productive: {name}, {pts:.1f}.",
]

QUIET_STAR = [
    "Nobody cleared 28. This one was won with a pile of midrange lines.",
    "No hero ball required — just enough 12-to-18-point outings to get over.",
    "Death by a thousand good-enough starts. Ugly? Effective.",
    "No 30-burger on the menu. Just enough balanced scoring to survive.",
    "The stars stayed human. The lineup won anyway.",
    "A committee win: nobody exploded, everybody contributed.",
]

BLUNDER_INTROS = [
    "{team}'s start/sit desk had a long night:",
    "Lineup crime scene, {team}:",
    "{team} sat the production. The numbers, unblunted:",
    "Bench report, {team} — sit down:",
    "{team} is not a best-ball league. You can tell:",
    "If {team} had flipped one switch:",
    "{team}'s reserves filed a complaint in points:",
    "Classic Sunday problem for {team}:",
    "The flex call will live in infamy for {team}:",
    "{team} left meat on the bone:",
    "Start 'em/sit 'em autopsy, {team}:",
    "{team} discovered the bench can still score:",
    "Bench points, {team}, and the damage report:",
    "The lineup audit for {team} is not going to be comfortable:",
    "{team} left a few points in the lobby:",
    "Someone check {team}'s flex settings:",
    "The could-have-been starting lineup for {team}:",
    "{team} treated the bench like a VIP section:",
]

BLUNDER_BULLETS = [
    "{bench} {bpts:.1f} unused while the {slot} ({starter}) finished at {spts:.1f} (+{delta:.1f}).",
    "Sat {bench} ({bpts:.1f}), started {starter} in the {slot} ({spts:.1f}). That's {delta:.1f} in the wrong column.",
    "Sit: {bench} {bpts:.1f}. Start: {starter} {spts:.1f} ({slot}). Delta {delta:.1f}, unforced.",
    "The {slot} belonged to {bench} ({bpts:.1f}), not {starter} ({spts:.1f}).",
    "+{delta:.1f} parked on the pine: {bench} instead of {starter} at {slot}.",
    "{starter} in the {slot} at {spts:.1f}; {bench} from the bench at {bpts:.1f}. Wrong door.",
    "Would-have-been league-winning swing: {bench} {bpts:.1f} over {starter} ({spts:.1f}, {slot}).",
    "{bench} went off ({bpts:.1f}) in street clothes. {starter} held the {slot} at {spts:.1f}.",
    "That's a fade that backfired: {bench} {bpts:.1f} vs {starter} {spts:.1f} ({slot}).",
    "Projection lost, points won — on the bench. {bench} {bpts:.1f}, {slot} {starter} {spts:.1f}.",
    "You start {starter} ({spts:.1f}) at {slot} and watch {bench} drop {bpts:.1f}. Brutal.",
    "Fill-in production: {bench} {bpts:.1f} should have been in, not {starter} ({spts:.1f}).",
    "The streamer on the bench won: {bench} {bpts:.1f} vs {starter}'s {spts:.1f} in the {slot}.",
    "That's a smashed sit. {bench} {bpts:.1f}; {starter} ghosted the {slot} with {spts:.1f}.",
    "Box-score watching hurts: {bench} {bpts:.1f} idle, {starter} {spts:.1f} active ({slot}).",
    "Matchup-based sit went cold. {starter} {spts:.1f} at {slot}, {bench} cooking for {bpts:.1f}.",
    "Trust-the-talent crowd wins this one: {bench} {bpts:.1f} > {starter} {spts:.1f} ({slot}).",
    "The backup plan scored like a WR1. {bench} {bpts:.1f} from the bench vs {starter} {spts:.1f}.",
    "{delta:.1f} points of stubbornness: {slot} stayed with {starter} ({spts:.1f}) over {bench}.",
    "If this were best ball, {bench} ({bpts:.1f}) is in and {starter} ({spts:.1f}) is a footnote.",
    "Sunday confirmation bias: leaving {bench} at {bpts:.1f} while {starter} posted {spts:.1f} ({slot}).",
    "The waiver add you already had: {bench} {bpts:.1f}, still behind {starter} ({spts:.1f}) on the card.",
    "Coaching decision, challenged, overturned by math: {bench} {bpts:.1f} / {starter} {spts:.1f} ({slot}).",
    "Not a smash spot for {starter} ({spts:.1f}). Was a smash sit for {bench} ({bpts:.1f}).",
    "Bench flex: {bench} {bpts:.1f}; starting {slot} {starter} {spts:.1f}. Delta {delta:.1f}.",
    "The math was on the bench: {bench} {bpts:.1f} over {starter} {spts:.1f} ({slot}).",
    "{slot} call: {starter} {spts:.1f}. Bench call: {bench} {bpts:.1f}. Wrong call.",
    "{bench} scored {bpts:.1f} without a snap. {starter} got {spts:.1f} in the {slot}.",
    "This is a {delta:.1f}-point apology owed to {bench} by the {slot} decision.",
    "You had {bench} ({bpts:.1f}) and started {starter} ({spts:.1f}) at {slot}. That's the whole story.",
    "The bench outperformed the {slot}: {bench} {bpts:.1f} vs {starter} {spts:.1f}.",
]

NO_BLUNDER = [
    "{team}'s lineup had no real bench scandal. Rare, and earned.",
    "{team} nailed start/sit. Small miracle, big detail.",
    "Credit {team}: the starters were the right ones this time.",
    "{team} actually set the right lineup. Screenshot it.",
    "No bench crime for {team} this week. The flex call held up.",
    "{team} gets the start/sit merit badge.",
]

DROP_LINES = [
    "{team} cut {player} — {points:.1f} points later, that's a meme.",
    "Drop regret, {team}: {player} just posted {points:.1f} in a new hoodie.",
    "{player} ({points:.1f}) spent the week scoring against the manager who dumped him ({team}).",
    "Waiver-wire boomerang: {team} said goodbye to {player}, hello to {points:.1f} on someone else's roster.",
    "{team} hit drop. {player} hit {points:.1f}. The wire remembers.",
    "Cut by {team}, haunting them since: {player} with {points:.1f}.",
    "{team} dropped {player}. The box score sent a thank-you note for {points:.1f}.",
    "That {player} drop by {team} is now a {points:.1f}-point inside joke.",
]

TRADE_WIN = [
    "Trade tape, {team}: {delta:+.1f} this week. Sent {gave}, got {got}. Early returns: green.",
    "{team} is winning the swap on a seven-day sample ({delta:+.1f}): out {gave}, in {got}.",
    "First-week trade grade for {team}: plus-{delta:.1f}. {got} showed up; {gave} did not.",
    "{team} won the week of the deal: {delta:+.1f}, {got} over {gave}.",
    "Early trade ROI for {team}: {delta:+.1f}. {got} is earning the roster spot.",
    "The swap is working for {team}: {got} in, {gave} out, {delta:+.1f}.",
]

TRADE_LOSS = [
    "Trade tape, {team}: {delta:+.1f} this week. Sent {gave}, got {got}. Early, already loud.",
    "{team} loses the first progress report ({delta:+.1f}): gone {gave}, here {got}.",
    "Buyer's remorse watch, {team}: {got} vs {gave}, net {delta:+.1f} on the week.",
    "{team} is on the wrong side of the early ledger: {delta:+.1f} with {got} vs {gave}.",
    "Trade paperwork, {team}: {delta:+.1f}. {gave} is outscoring {got} so far.",
    "The deal needs a comeback for {team}: {delta:+.1f} on the week.",
]

NO_MOVES = [
    "No drop or trade boomerangs from last week. Either discipline, or it's still early.",
    "Waiver file is quiet. This week's pain came from lineups, not transactions.",
    "Nobody's ex just went nuclear. The drama was start/sit, not add/drop.",
    "No transaction damage to report. The lineup did enough damage on its own.",
    "Quiet wire, loud bench. That's the Week {week} transaction report.",
    "No drop or trade regrets this week. Refreshing, almost suspicious.",
]

CLOSERS = [
    "Tuesday is waiver day. Ignore the film, inherit the leftovers.",
    "Same league next week. New excuses.",
    "Standings updated. Ego is a self-serve station.",
    "That's a wrap on the broadcast. See you after the waivers process.",
    "Good night from the booth. Lock those lineups before kickoff this time.",
    "That's the tape. Waivers open; excuses close.",
    "See you next week, same league, new bad decisions.",
    "The standings are live. The overreactions are already in the chat.",
    "Good night. Check your flex before the next kickoff.",
    "Recap filed. Appeals go to the group chat, where they always lose.",
]

AVG_NOTE = [
    "This league also plays the league-average score, so one NFL week can yield two results.",
    "Median / league-average matchup is on: two checkmarks in the record, not one.",
]

BYES = [
    "{name} has a bye ({pts:.2f}). No opponent, still no banner.",
    "{name} was on bye ({pts:.2f}). The bench still found a way to be stressful.",
    "{name} sat this one out ({pts:.2f}). No loss, no lessons.",
    "Bye week for {name}. The only opponent was the lineup screen.",
]

NO_MATCHUPS = [
    "No matchup data for this week yet.",
    "No matchup data yet. Either the bye week got everyone or the slate is still loading.",
    "The scoreboard is empty for this week. Check back after the games.",
]
