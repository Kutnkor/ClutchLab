"""Auditable model diagnostics, with no UI dependency."""
from clutchlab.engine import GameState, TeamPolicy, possession_schedule


def possession_timeline(state: GameState, home: TeamPolicy, away: TeamPolicy):
    remaining, elapsed, rows = state.seconds_remaining, 0, []
    for index, turn in enumerate(possession_schedule(state, home, away), start=1):
        duration = (home if turn.team == "home" else away).possession_seconds
        elapsed += duration
        remaining -= duration
        rows.append({"Possession": index, "Team": turn.team, "Ends after (s)": elapsed,
                     "Clock left (s)": remaining,
                     "Shot policy": "Forced decision" if turn.forced else "Normal play"})
    return rows
