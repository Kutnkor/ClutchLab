"""Finite-horizon dynamic programming and seeded Monte Carlo.

Both solvers consume the very same possession schedule and point distributions.
All margins and outcomes are from home's ("our team's") perspective.
"""
from dataclasses import dataclass
from math import isfinite, sqrt, log
from numbers import Integral, Real
from typing import Literal

import numpy as np

Team = Literal["home", "away"]
Shot = Literal[2, 3]


def _integer(value: int, name: str, minimum: int | None = None) -> None:
    if isinstance(value, bool) or not isinstance(value, Integral):
        raise ValueError(f"{name} must be an integer.")
    if minimum is not None and value < minimum:
        raise ValueError(f"{name} must be at least {minimum}.")


def _probability(value: float, name: str) -> None:
    if isinstance(value,bool) or not isinstance(value,Real) or not isfinite(value) or not 0 <= value <= 1:
        raise ValueError(f"{name} must be between 0 and 1.")


@dataclass(frozen=True)
class TeamPolicy:
    two_pct: float
    three_pct: float
    three_share: float
    possession_seconds: int

    def __post_init__(self) -> None:
        for name in ("two_pct", "three_pct", "three_share"):
            _probability(getattr(self, name), name)
        _integer(self.possession_seconds, "Possession duration", 1)


@dataclass(frozen=True)
class GameState:
    seconds_remaining: int
    margin: int
    possession: Team = "home"

    def __post_init__(self) -> None:
        _integer(self.seconds_remaining, "Time remaining", 0)
        _integer(self.margin, "Score margin")
        if self.possession not in ("home", "away"):
            raise ValueError("Possession must be home or away.")


@dataclass(frozen=True)
class Turn:
    team: Team
    forced: bool


@dataclass(frozen=True)
class Outcome:
    win: float
    tie: float
    loss: float
    distribution: dict[int, float]


@dataclass(frozen=True)
class Simulation:
    outcome: Outcome
    win_interval: tuple[float, float]
    trials: int
    seed: int


@dataclass(frozen=True)
class PairedSimulation:
    two: Simulation
    three: Simulation
    win_difference: float
    win_difference_interval: tuple[float,float]


@dataclass(frozen=True)
class Sensitivity:
    probabilities: np.ndarray
    take_two: np.ndarray
    take_three: np.ndarray
    crossing: float | None
    status: str  # crossing, identical, no_crossing


def possession_schedule(state: GameState, home: TeamPolicy, away: TeamPolicy) -> tuple[Turn, ...]:
    """A shot at exactly zero counts; an unfinished possession produces no points."""
    remaining, team, first_home = state.seconds_remaining, state.possession, True
    turns = []
    while remaining >= (home if team == "home" else away).possession_seconds:
        remaining -= (home if team == "home" else away).possession_seconds
        turns.append(Turn(team, team == "home" and first_home))
        if team == "home":
            first_home = False
        team = "away" if team == "home" else "home"
    return tuple(turns)


def point_probabilities(policy: TeamPolicy, forced_shot: Shot | None = None,
                        forced_three_pct: float | None = None) -> np.ndarray:
    """Probability of 0, 1, 2 and 3 points on one completed possession."""
    if forced_shot is not None:
        _integer(forced_shot,"Forced shot")
    if forced_shot not in (None, 2, 3):
        raise ValueError("Forced shot must be 2 or 3.")
    if forced_three_pct is not None:
        _probability(forced_three_pct, "Forced three-point accuracy")
    if forced_shot == 2:
        return np.array([1 - policy.two_pct, 0, policy.two_pct, 0])
    if forced_shot == 3:
        p = policy.three_pct if forced_three_pct is None else forced_three_pct
        return np.array([1 - p, 0, 0, p])
    p2 = (1 - policy.three_share) * policy.two_pct
    p3 = policy.three_share * policy.three_pct
    return np.array([max(0.0, 1 - p2 - p3), 0, p2, p3])


def _transitions(state: GameState, home: TeamPolicy, away: TeamPolicy,
                 forced_shot: Shot | None, forced_three_pct: float | None):
    # Validate even when the game has already ended.
    point_probabilities(home, forced_shot, forced_three_pct)
    for turn in possession_schedule(state, home, away):
        policy = home if turn.team == "home" else away
        yield turn.team, point_probabilities(
            policy, forced_shot if turn.forced else None,
            forced_three_pct if turn.forced else None,
        )


def _outcome(margins: np.ndarray, probabilities: np.ndarray) -> Outcome:
    return Outcome(
        win=float(probabilities[margins > 0].sum()),
        tie=float(probabilities[margins == 0].sum()),
        loss=float(probabilities[margins < 0].sum()),
        distribution={int(m): float(p) for m, p in zip(margins, probabilities) if p > 0},
    )


def exact_outcome(state: GameState, home: TeamPolicy, away: TeamPolicy,
                  forced_shot: Shot | None = None,
                  forced_three_pct: float | None = None) -> Outcome:
    """Forward DP: merge paths with the same score margin after each possession."""
    mass = np.array([1.0])
    offset = state.margin
    for team, probabilities in _transitions(state, home, away, forced_shot, forced_three_pct):
        if team == "away":
            probabilities = probabilities[::-1]
            offset -= 3
        # Deterministic and two-only turns need no impossible leading/trailing
        # support. Shift the origin before trimming, including away's negatives.
        support=np.flatnonzero(probabilities)
        first,last=int(support[0]),int(support[-1])+1
        offset += first
        mass = np.convolve(mass, probabilities[first:last])
    return _outcome(np.arange(offset, offset + len(mass)), mass)


def wilson_interval(successes: int, trials: int) -> tuple[float, float]:
    """Two-sided 95% Wilson score interval for a binomial sample."""
    _integer(trials, "Trials", 1)
    _integer(successes, "Successes", 0)
    if successes > trials:
        raise ValueError("Successes cannot exceed trials.")
    z = 1.959963984540054
    p = successes / trials
    divisor = 1 + z * z / trials
    center = (p + z * z / (2 * trials)) / divisor
    half = z * sqrt(p * (1 - p) / trials + z * z / (4 * trials**2)) / divisor
    return max(0.0, center - half), min(1.0, center + half)


def _sample_margins(state, home, away, forced_shot, trials, seed, forced_three_pct):
    _integer(trials, "Trials", 1)
    _integer(seed, "Seed", 0)
    rng = np.random.default_rng(seed)
    margins = np.full(trials, state.margin, dtype=np.int64)
    for team, probabilities in _transitions(state, home, away, forced_shot, forced_three_pct):
        # Inverse CDF uses the same outcome law as DP, including misses.
        cumulative = np.cumsum(probabilities)
        cumulative[-1] = 1.0  # Prevent roundoff from creating a nonexistent 4-point outcome.
        points = np.searchsorted(cumulative, rng.random(trials), side="right")
        margins += points if team == "home" else -points
    return margins


def _summarize_sample(margins, trials, seed):
    values, counts = np.unique(margins, return_counts=True)
    result = _outcome(values, counts / trials)
    return Simulation(result, wilson_interval(int(np.count_nonzero(margins > 0)), trials), trials, seed)


def simulate(state: GameState, home: TeamPolicy, away: TeamPolicy,
             forced_shot: Shot | None = None, *, trials: int = 20_000,
             seed: int = 42, forced_three_pct: float | None = None) -> Simulation:
    margins=_sample_margins(state,home,away,forced_shot,trials,seed,forced_three_pct)
    return _summarize_sample(margins,trials,seed)


def simulate_pair(state,home,away,*,trials=20_000,seed=42,forced_three_pct=None):
    """Paired trials with a conservative 95% Hoeffding bound on E[I3-I2].

    Each independent trial difference lies in [-1,1]. Unlike a normal
    approximation, this bound remains non-degenerate when no discordance is seen.
    """
    two=_sample_margins(state,home,away,2,trials,seed,None)
    three=_sample_margins(state,home,away,3,trials,seed,forced_three_pct)
    difference=float(np.mean((three>0).astype(float)-(two>0).astype(float)))
    half=sqrt(2*log(40)/trials)
    interval=(max(-1.,difference-half),min(1.,difference+half))
    return PairedSimulation(_summarize_sample(two,trials,seed),_summarize_sample(three,trials,seed),difference,interval)


def sensitivity(state: GameState, home: TeamPolicy, away: TeamPolicy) -> Sensitivity:
    """Only one Bernoulli event varies, so its exact win probability is affine."""
    fixed = exact_outcome(state, home, away, 2).win
    low = exact_outcome(state, home, away, 3, 0.0).win
    high = exact_outcome(state, home, away, 3, 1.0).win
    slope = high - low
    probabilities = np.linspace(0, 1, 101)
    crossing = None
    if abs(slope) < 1e-12:
        status = "identical" if abs(low - fixed) < 1e-12 else "no_crossing"
    else:
        candidate = (fixed - low) / slope
        if -1e-12 <= candidate <= 1 + 1e-12:
            crossing, status = min(1.0, max(0.0, candidate)), "crossing"
        else:
            status = "no_crossing"
    return Sensitivity(probabilities, np.full(101, fixed), low + slope * probabilities, crossing, status)


def decision_message(two: Outcome, three: Outcome, threshold_pp: float = 0.1) -> tuple[str, str]:
    """The near-tie threshold is a UI convention, never a statistical test."""
    delta_pp = (three.win - two.win) * 100
    if abs(delta_pp) < 1e-9:
        return "Equal win probability", "Both choices have the same exact regulation-win probability."
    better = "Take a 3" if delta_pp > 0 else "Take a 2"
    if abs(delta_pp) < threshold_pp:
        return "Very close decision", f"{better} leads by only {abs(delta_pp):.4f} percentage points (under {threshold_pp:.1f} pp)."
    return better, f"{abs(delta_pp):.2f} percentage points higher exact regulation-win probability."
