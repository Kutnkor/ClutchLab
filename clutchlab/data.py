"""Strict CSV validation and explicitly labelled Bayesian shot estimates."""
import csv
import io
from dataclasses import dataclass
from math import floor, isfinite
from statistics import median

from scipy.stats import beta

from clutchlab.engine import TeamPolicy

SCHEMA = ("team", "shot_type", "made", "possession_seconds")
MIN_SAMPLES = 5
MAX_ROWS = 50_000
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_DURATION_SECONDS = (1 << 53) - 1  # Largest safe integer for browser number inputs.


@dataclass(frozen=True)
class ShotRecord:
    team: str
    shot_type: int
    made: int
    possession_seconds: float


@dataclass(frozen=True)
class CsvIssue:
    line: int
    message: str


class CsvValidationError(ValueError):
    def __init__(self, issues: list[CsvIssue]):
        self.issues = issues
        super().__init__("\n".join(f"Line {i.line}: {i.message}" for i in issues))


def parse_csv(content: bytes | str) -> list[ShotRecord]:
    size = len(content) if isinstance(content, bytes) else len(content.encode("utf-8"))
    if size > MAX_UPLOAD_BYTES:
        raise CsvValidationError([CsvIssue(1, "CSV exceeds the 5 MB upload limit.")])
    if isinstance(content, bytes):
        try:
            content = content.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise CsvValidationError([CsvIssue(1, "Use a UTF-8 encoded CSV file.")]) from error
    if "\x00" in content:
        line = content[:content.index("\x00")].count("\n") + 1
        raise CsvValidationError([CsvIssue(line,"NUL byte found; export the file as UTF-8 CSV, not UTF-16 or binary.")])
    reader = csv.reader(io.StringIO(content.lstrip("\ufeff")), strict=True)
    try:
        header = next(reader, None)
        if header is None or len(header) != 4 or set(header) != set(SCHEMA):
            hint = " Use commas, not semicolons or tabs, as separators." if header and len(header)==1 and any(x in header[0] for x in (";","\t")) else ""
            raise CsvValidationError([CsvIssue(1, "Expected exactly these four columns: " + ",".join(SCHEMA) + "." + hint)])
        rows, issues = [], []
        while True:
            line = reader.line_num + 1
            raw = next(reader, None)
            if raw is None:
                break
            if not raw:
                continue
            if len(rows) + len(issues) >= MAX_ROWS:
                issues.append(CsvIssue(line, f"Limit is {MAX_ROWS:,} data rows."))
                break
            if len(raw) != 4:
                issues.append(CsvIssue(line, f"Expected 4 values; found {len(raw)}."))
                continue
            row = dict(zip(header, (v.strip() for v in raw)))
            problems = []
            if row["team"] not in ("home", "away"):
                problems.append("team must be home or away")
            if row["shot_type"] not in ("2", "3"):
                problems.append("shot_type must be 2 or 3")
            if row["made"] not in ("0", "1"):
                problems.append("made must be 0 or 1")
            try:
                duration = float(row["possession_seconds"])
                if not isfinite(duration) or not 0 < duration <= MAX_DURATION_SECONDS:
                    raise ValueError
            except (ValueError, OverflowError):
                problems.append(f"possession_seconds must be a finite, positive number at most {MAX_DURATION_SECONDS}")
            if problems:
                issues.append(CsvIssue(line, "; ".join(problems) + "."))
            else:
                rows.append(ShotRecord(row["team"], int(row["shot_type"]), int(row["made"]), duration))
        if issues:
            raise CsvValidationError(issues)
        if not rows:
            raise CsvValidationError([CsvIssue(2, "No shot records found.")])
        return rows
    except csv.Error as error:
        raise CsvValidationError([CsvIssue(reader.line_num, f"Malformed CSV: {error}")]) from error


def shot_summary(records: list[ShotRecord]) -> list[dict]:
    summary = []
    for team in ("home", "away"):
        for shot in (2, 3):
            selected = [r for r in records if r.team == team and r.shot_type == shot]
            n, made = len(selected), sum(r.made for r in selected)
            alpha, beta_parameter = made + 1, n - made + 1
            lo, hi = beta.ppf([0.05, 0.95], alpha, beta_parameter)
            summary.append({"Team": team, "Shot": shot, "Attempts": n, "Makes": made,
                            "Posterior mean (%)": 100 * alpha / (n + 2),
                            "90% posterior low (%)": 100 * float(lo),
                            "90% posterior high (%)": 100 * float(hi),
                            "Use for accuracy": n >= MIN_SAMPLES})
    return summary


def duration_audit(records: list[ShotRecord]) -> list[dict]:
    rows=[]
    for team in ("home","away"):
        values=[r.possession_seconds for r in records if r.team==team]
        rows.append({"Team":team,"Possessions":len(values),
                     "Minimum (s)":min(values) if values else None,
                     "Median (s)":median(values) if values else None,
                     "Maximum (s)":max(values) if values else None})
    return rows


def derive_policies(records: list[ShotRecord], home: TeamPolicy, away: TeamPolicy
                    ) -> tuple[dict[str, TeamPolicy], list[dict]]:
    """Use >=5 observations per relevant estimate; report every fallback."""
    policies, provenance = {}, []
    for team, current in (("home", home), ("away", away)):
        selected = [r for r in records if r.team == team]
        values = {}
        for shot, field in ((2, "two_pct"), (3, "three_pct")):
            shots = [r for r in selected if r.shot_type == shot]
            enough = len(shots) >= MIN_SAMPLES
            value = (sum(r.made for r in shots) + 1) / (len(shots) + 2) if enough else getattr(current, field)
            values[field] = value
            provenance.append({"Team": team, "Setting": f"{shot}P accuracy", "Value": f"{value:.2%}",
                               "Source": f"CSV posterior mean · n={len(shots)}" if enough else f"Current setting kept · n={len(shots)} < {MIN_SAMPLES}"})
        enough = len(selected) >= MIN_SAMPLES
        share = sum(r.shot_type == 3 for r in selected) / len(selected) if enough else current.three_share
        # Round halves up, clamp tiny positive durations to one whole second.
        duration = min(MAX_DURATION_SECONDS, max(1, floor(median(r.possession_seconds for r in selected) + 0.5))) if enough else current.possession_seconds
        values.update(three_share=share, possession_seconds=duration)
        provenance.extend([
            {"Team": team, "Setting": "3P attempt share", "Value": f"{share:.2%}",
             "Source": f"CSV attempt mix · n={len(selected)}" if enough else f"Current setting kept · n={len(selected)} < {MIN_SAMPLES}"},
            {"Team": team, "Setting": "Possession duration", "Value": f"{duration} s",
             "Source": "CSV median, rounded to whole seconds" if enough else f"Current setting kept · n={len(selected)} < {MIN_SAMPLES}"},
        ])
        policies[team] = TeamPolicy(**values)
    return policies, provenance
