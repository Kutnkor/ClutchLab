"""Auditable model diagnostics, with no UI dependency."""
from math import sqrt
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


def margin_statistics(outcome):
    mean = sum(m*p for m,p in outcome.distribution.items())
    variance = sum((m-mean)**2*p for m,p in outcome.distribution.items())
    def quantile(q):
        cumulative=0.0
        for margin, probability in sorted(outcome.distribution.items()):
            cumulative += probability
            if cumulative >= q-1e-14:
                return margin
        return max(outcome.distribution)
    return {"mean": mean, "standard_deviation": sqrt(max(0,variance)),
            "p05": quantile(.05), "p95": quantile(.95)}


def distribution_distance(exact,sampled):
    """Total variation and largest pointwise error, both in fraction units."""
    errors=[abs(exact.distribution.get(m,0)-sampled.distribution.get(m,0))
            for m in set(exact.distribution)|set(sampled.distribution)]
    return {"total_variation":.5*sum(errors),"max_pointwise_error":max(errors,default=0.)}
