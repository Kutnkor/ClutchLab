"""Portable, versioned scenarios shared by the UI and command line."""
import json
from dataclasses import asdict, dataclass, replace

from clutchlab.engine import GameState, TeamPolicy, _integer, _probability


@dataclass(frozen=True)
class Scenario:
    home_score: int
    away_score: int
    seconds: int
    possession: str
    home: TeamPolicy
    away: TeamPolicy
    trials: int = 20_000
    seed: int = 42
    forced_three_pct: float | None = None

    def __post_init__(self):
        for name, maximum in (("home_score", 300), ("away_score", 300), ("seconds", 600),
                              ("trials", 200_000), ("seed", 2_147_483_647)):
            value = getattr(self, name)
            _integer(value, name, 1000 if name == "trials" else 0)
            if value > maximum:
                raise ValueError(f"{name} must be at most {maximum}.")
        if not isinstance(self.home, TeamPolicy) or not isinstance(self.away, TeamPolicy):
            raise ValueError("Both teams require complete policies.")
        if max(self.home.possession_seconds, self.away.possession_seconds) > (1 << 53) - 1:
            raise ValueError("Possession duration exceeds the browser's supported integer range.")
        self.state  # Validate possession using the engine's contract.
        if self.forced_three_pct is not None:
            _probability(self.forced_three_pct,"Next forced three")

    @property
    def state(self):
        return GameState(self.seconds, self.home_score - self.away_score, self.possession)

    def to_dict(self):
        return {"schema_version": 1, **asdict(self)}

    def to_json(self):
        return json.dumps(self.to_dict(), indent=2, allow_nan=False) + "\n"

    @classmethod
    def from_json(cls, content: bytes | str):
        def unique_pairs(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError(f"Duplicate scenario field: {key}.")
                result[key] = value
            return result
        try:
            if len(content) > 64_000:
                raise ValueError("Scenario files must be at most 64 KB.")
            payload = json.loads(content, object_pairs_hook=unique_pairs)
            if not isinstance(payload,dict):
                raise ValueError("Expected a scenario JSON object.")
            version=payload.pop("schema_version",None)
            if type(version) is not int or version != 1:
                raise ValueError("Expected scenario schema_version 1.")
            for team in ("home", "away"):
                payload[team] = TeamPolicy(**payload[team])
            return cls(**payload)
        except (TypeError, KeyError, UnicodeDecodeError, ValueError) as error:
            raise ValueError(f"Invalid scenario: {error}") from error

    def controls(self):
        result = {k: getattr(self, k) for k in ("home_score", "away_score", "seconds", "possession", "trials", "seed")}
        for team in ("home", "away"):
            p = getattr(self, team)
            result.update({f"{team}_two": p.two_pct*100, f"{team}_three": p.three_pct*100,
                           f"{team}_share": p.three_share*100, f"{team}_duration": p.possession_seconds})
        result.update(override_next_three=self.forced_three_pct is not None,
                      next_three_accuracy=100*(self.home.three_pct if self.forced_three_pct is None else self.forced_three_pct))
        return result

    def swap_policies(self):
        """Exchange team assumptions while preserving the match situation."""
        return replace(self,home=self.away,away=self.home)


DEMO_SCENARIO = Scenario(72, 76, 84, "home", TeamPolicy(.55, .36, .4, 12), TeamPolicy(.52, .34, .35, 14))
PRESETS = {
    "Demo · down four": DEMO_SCENARIO,
    "One shot · down one": replace(DEMO_SCENARIO, home_score=75, seconds=12),
    "Tie game · away ball": replace(DEMO_SCENARIO, home_score=76, seconds=27, possession="away"),
    "Need three · last possession": replace(DEMO_SCENARIO, home_score=73, seconds=12),
}


def from_controls(values):
    teams = {team: TeamPolicy(values[f"{team}_two"]/100, values[f"{team}_three"]/100,
                              values[f"{team}_share"]/100, values[f"{team}_duration"]) for team in ("home", "away")}
    forced=values["next_three_accuracy"]/100 if values.get("override_next_three",False) else None
    return Scenario(**{k: values[k] for k in ("home_score", "away_score", "seconds", "possession", "trials", "seed")}, **teams,forced_three_pct=forced)
