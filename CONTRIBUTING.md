# Contributing to ClutchLab

ClutchLab compares regulation-win probability from home's perspective. Keep the model auditable and distinguish implementation fixes from changes to basketball assumptions.

## Development setup

```bash
git clone https://github.com/Kutnkor/ClutchLab.git
cd ClutchLab
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-lock.txt
python -m streamlit run app.py
```

Use Python 3.11 or 3.12. To develop against compatible dependency ranges, install `requirements-dev.txt` instead. Runtime dependencies are in `requirements.txt`. Update the lock file deliberately from an isolated environment, after the full suite passes.

## Module ownership

| Change | Owner |
| --- | --- |
| Clock, possession, outcomes, exact DP, sampling | `clutchlab/engine.py` |
| Scenario validation, presets, portable inputs | `clutchlab/scenarios.py` |
| CSV validation and input estimation | `clutchlab/data.py` |
| Timeline, moments, distribution diagnostics | `clutchlab/analytics.py` |
| JSON/CSV exports | `clutchlab/reports.py` |
| Command-line entry point | `clutchlab/__main__.py` |
| Controls and charts | `app.py`, `clutchlab/charts.py` |

The engine must work without importing Streamlit. Every solver must reuse the same possession schedule and point distributions.

## Checks before a pull request

```bash
python -m pytest -q
python -m pytest -q --cov=clutchlab --cov-branch --cov-report=term-missing --cov-fail-under=80
python -m pip check
python -m clutchlab --trials 1000 --seed 7 --output report.json
git diff --check
```

Do not commit generated reports unless they are deliberate example fixtures. CI tests Python 3.11 and 3.12, enforces coverage and retains coverage/JUnit XML. CLI tests also run child processes; the current coverage configuration does not measure those subprocess lines.

For UI changes, check the demo, a changed setting, reset and the affected import/export flow in the browser. AppTest has no native uploader setter: integration tests inject only uploaded bytes and execute the real parser and apply callback. Check the native file chooser when changing the uploader itself.

## Probability contracts

- Count shots finishing exactly at zero; unfinished possessions cannot score.
- Switch teams after every completed attempt, including misses; force only the first completed home attempt.
- A next-three override must leave later shots unchanged.
- Keep wins, ties and losses separate. Do not silently add a value for overtime.
- Internal/exported probabilities are fractions; UI rates are percentages; differences use percentage points.
- Exact results have floating-point rounding, not sampling uncertainty. Wilson intervals apply to individual simulated win rates; paired differences use a separate conservative Hoeffding bound.
- Beta intervals estimate shooting accuracy. They are not win-probability intervals, and the current model does not propagate them.
- Do not change seeds, trial counts or sample thresholds just to strengthen a recommendation.

Use independent hand calculations, rational path enumeration and behavioral regressions. Avoid tests that reproduce implementation steps or assert fragile wall-clock thresholds. The long deterministic-horizon test protects DP performance while checking its exact answer.

## Data, formats and review

Scenario files use `schema_version: 1`. Validate before changing state; retain compatibility when adding optional fields and reject unknown fields. CSVs use the documented four-column schema. Reject an invalid file as a whole and report physical line numbers. Use synthetic public fixtures and keep personal data, credentials, private uploads and local environments out of commits.

Submit a focused branch and describe the trigger/problem, resulting behavior and checks in the pull request. Include a reproducible scenario for probability fixes. Free throws, rebounds, overtime, random durations or score-dependent policies need a documented model revision and matching tests.

The repository has no selected open-source license. Public visibility alone does not grant a reuse license; discuss licensing with the owner before redistribution.
