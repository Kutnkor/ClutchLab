# ClutchLab

Down four with 84 seconds left. Which shot gives you the best chance to win?

ClutchLab is a local basketball decision lab. Compare forcing a two or a three on your team's next possession using exact dynamic programming, then check the result with reproducible Monte Carlo simulation. The English Streamlit interface includes a next-three sensitivity chart, both final-margin distributions, and optional CSV-based team estimates. No API keys, accounts or external data services are required at runtime.

Source: [Kutnkor/ClutchLab](https://github.com/Kutnkor/ClutchLab). See [CHANGELOG.md](CHANGELOG.md) for the twenty v0.4 improvements and [CONTRIBUTING.md](CONTRIBUTING.md) for development instructions.

## Quick start

Requires Python 3.11 or newer. From this repository:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-lock.txt
python -m streamlit run app.py
```

Open the local URL printed by Streamlit (normally `http://localhost:8501`). On Windows, activate with `.venv\Scripts\activate`. `requirements-lock.txt` pins the packages used for local verification; `requirements.txt` lists compatible runtime dependency ranges; `requirements-dev.txt` adds test and coverage tools. The lock file includes the locally tested development environment. Internet access is needed to install packages, but the running app works locally without network data access. SciPy supplies the Beta posterior quantiles.

## Demo assumptions and calculated result

The app opens with **home 72, away 76, 1:24 remaining, home possession**. Home is always our team; all outcome probabilities and margins use home's perspective.

| Demo assumption | Home / our team | Away / opponent |
| --- | ---: | ---: |
| Two-point make probability | 55% | 52% |
| Three-point make probability | 36% | 34% |
| Normal-play three-point attempt share | 40% | 35% |
| Fixed possession duration | 12 s | 14 s |

These are illustrative assumptions, not measured team statistics. Edit them in the sidebar; use **Reset to demo** to restore all game/team/simulation settings and clear the CSV source. Results appear automatically and update when an input is committed. The UI supports 0–600 remaining seconds and 1,000–200,000 simulation trials; the default is **20,000 trials, seed 42**.

Exact DP results for this demo:

| First home shot | Regulation win | Regulation tie | Regulation loss |
| --- | ---: | ---: | ---: |
| Take a 2 | 6.170335% | 6.673731% | 87.155933% |
| Take a 3 | 8.351211% | 4.290349% | 87.358441% |

The three leads by **2.180875 percentage points** in regulation-win probability. Its break-even next-three accuracy is **23.916850%**, holding all subsequent possessions fixed. A tie has its own probability and is never treated as half a win. The three can simultaneously increase win probability and loss probability by reducing ties.

With the pinned NumPy environment and the default seed, the Monte Carlo win estimates are **6.190%** for the two (95% Wilson interval **5.864%–6.532%**) and **8.515%** for the three (**8.136%–8.910%**). These intervals measure **simulation sampling uncertainty** under fixed inputs, not real-world model accuracy.

## How the model works

`clutchlab/engine.py` has no Streamlit dependency. A `GameState` holds remaining whole seconds, home minus away margin, and possession. Each immutable `TeamPolicy` holds two/three make probabilities, normal-play three share, and a positive whole-second possession duration.

1. Build the deterministic possession schedule from the remaining time and the two durations. Count a shot completing **exactly** at zero; an unfinished possession produces no points. After each completed possession, switch the ball to the other team, including after a miss.
2. Force the selected shot only on home's **first completed possession**. If away starts, play its normal possession first. Every later possession uses that team's normal shot mix in both scenarios. Durations are the same for forced twos and threes.
3. For normal play with three share `q`, use `P(2) = (1-q) × p2`, `P(3) = q × p3`, and `P(0) = 1 − P(2) − P(3)`. Forced shots use only their own make probability. Away points subtract from the margin.
4. Forward dynamic programming carries a probability distribution over margins through the schedule. Each turn convolves the current distribution with the scoring distribution, merging all paths reaching the same margin. Positive, zero and negative final margins give win, tie and loss probabilities. This is exact for the model up to floating-point precision.
5. Monte Carlo consumes the **same possession schedule and point probabilities**, sampling each transition with a local `numpy.random.Generator`. The seed is reproducible in the pinned environment. Both decisions use the same seed, giving paired random samples. The Wilson intervals apply to each win estimate individually; they are not an interval for the paired difference.

For the demo, shots complete at 12, 26, 38, 52, 64 and 78 seconds: three home and three away possessions. The last six seconds cannot finish another home possession.

### Sensitivity and close decisions

Only the make probability of the **one forced home three** varies from 0% to 100%. Later home threes retain the sidebar's original make probability. The Take a 2 curve is fixed. Because only one Bernoulli event varies, Take a 3's exact win probability is affine in that probability: `W(p) = (1-p) W(0) + p W(1)`. The graph uses exact endpoint calculations and solves the intersection analytically; it does not estimate it from a Monte Carlo grid.

The UI handles a unique intersection (including 0% or 100%), identical curves, and no crossing. Under this fixed-schedule, score-independent model, scoring more cannot reduce win probability; the forced two's value lies between a guaranteed missed three and a guaranteed made three. Consequently, a crossing or equal curves is expected over the full 0–100% range. No unique break-even is invented for identical curves.

Equal win probabilities are labelled explicitly. A nonzero difference below **0.1 percentage points** is labelled **Very close decision** and the numerically better choice is still shown. This is a product display threshold, not a statistical significance claim. No choice is hard-coded as best.

### Model assumptions

- Fixed, positive whole-second possession durations; independent shots with fixed probabilities.
- Every completed possession ends in one shot attempt and a possession change.
- No free throws, offensive rebounds, turnovers, intentional fouls, timeouts or overtime.
- No shot-clock enforcement, fatigue, substitutions, dynamic coaching policy or score-dependent play.
- Results are conditional on the supplied parameters. This simplified model has **not been calibrated or validated against real games**.

## Prepare your own CSV from game video

In a spreadsheet, make four columns, exactly as below, and export as UTF-8 CSV:

```csv
team,shot_type,made,possession_seconds
home,2,1,12
away,3,0,15
home,3,1,9.5
```

- Call your team `home`, even if it was the visiting team in the real game; use `away` for the opponent.
- Pause at the start of each possession and note the game clock. Record the elapsed game-clock seconds until the shot completes. Use elapsed seconds, not the remaining clock reading. Decimal durations are accepted in observations.
- Record `shot_type` as `2` or `3` and `made` as `0` (miss) or `1` (make). Use one row per completed shot possession.
- For example: your team gains possession at 1:24 and completes a made two at 1:12 → `home,2,1,12`.
- Since this model omits free throws, rebounds and turnovers, document a consistent sampling rule. For an initial practice dataset, select possessions ending in a single field-goal attempt without those events. Do not encode a turnover as a missed shot. Such filtering can bias your sample; it does not make the model representative of the entire game.

**Your data** lets you upload a CSV, download the entirely synthetic [`data/synthetic_shots.csv`](data/synthetic_shots.csv), or preview that same synthetic file without uploading. Nothing is written to a database or sent to an external data service. Uploaded observations are processed in the local app session. Only derived numerical inputs/results are held in Streamlit's local calculation cache.

### Validation and estimation

- Header order may vary, but the file must have exactly the four required columns, without duplicates or extras. Values are case-sensitive; whitespace around values is ignored.
- Reject invalid team, shot or make codes; non-finite/non-positive duration; malformed quoting; wrong column counts; empty datasets; non-UTF-8 files. Blank physical lines are ignored. Error messages name the **physical CSV line**, including the header as line 1. An invalid file is rejected as a whole, so valid rows are never silently applied from it.
- Limits: 5 MB per upload, 50,000 data rows. Durations must fit the browser's safe integer range (at most 9,007,199,254,740,991 seconds). No incomplete or invalid dataset is applied automatically.
- Every home/away × two/three category displays attempts, makes, the **Beta(1,1) posterior mean**, and its **equal-tailed 90% posterior credible interval**. With `m` makes in `n` attempts, the posterior is `Beta(m+1, n-m+1)` and the mean is `(m+1)/(n+2)`. A category with no observations displays the prior only, marked ineligible for applying accuracy.
- Apply a category's posterior mean only with **at least five attempts in that category**. Otherwise keep the current accuracy. Five is an explicit minimum product rule, not a claim that five shots are precise.
- Apply the team's observed three-attempt share and median possession duration only with **at least five total team records**. Round the median half up to whole seconds, with a minimum of one second. Sparse/missing teams keep current share and duration.
- The settings preview names each imported value and every fallback before you click **Apply CSV estimates to model**. Last-applied provenance remains available, and the app marks when team settings have subsequently been edited.
- Sparse data produce wider posterior intervals. These intervals describe **input-estimation uncertainty** and are distinct from the **95% Wilson simulation sampling intervals**. Win probabilities use plug-in posterior means; the app does **not** propagate posterior uncertainty through the game model.

## Tests

```bash
python -m pytest -q
```

The suite tests terminal win/tie/loss states, hand-computed one-possession probabilities, buzzer/unfinished shots, switching/forcing rules with away possession, seed reproducibility, Monte Carlo convergence, mass conservation, Wilson intervals, sensitivity intersections, posterior estimates, CSV validation/fallbacks, and Streamlit flows for demo/settings/reset/import. AppTest uploader tests inject only the uploaded byte stream because AppTest does not offer a native uploader setter; the real CSV parser, preview and apply callback still run. The native browser uploader was also exercised locally with the synthetic file.

GitHub Actions is configured to run the suite on Python 3.11 and 3.12. Local verification uses Python 3.11 on macOS; current remote CI results are on the repository’s Actions page. See [`VALIDATION.md`](VALIDATION.md) for the actual local results.

## Repository map

```text
app.py                       English Streamlit UI and state callbacks
clutchlab/engine.py           Shared transitions, exact DP, seeded Monte Carlo
clutchlab/data.py             CSV validation, posterior estimates, fallbacks
clutchlab/charts.py           Interactive Plotly charts
data/synthetic_shots.csv      Entirely synthetic example observations
tests/                       Engine, CSV and Streamlit integration tests
.streamlit/config.toml        Dark theme, local upload limit, telemetry disabled
.github/workflows/tests.yml   CI test matrix
requirements.txt             Direct dependency ranges
requirements-lock.txt        Locally tested pinned dependency set
```

## Upload to GitHub

The public source repository is [Kutnkor/ClutchLab](https://github.com/Kutnkor/ClutchLab). The app itself never creates repositories or publishes observations. The source archive excludes `.venv`, caches, logs and work files. After extracting it, create an empty GitHub repository, then run from the extracted folder:

```bash
git init
git add .
git commit -m "Build ClutchLab decision lab"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/clutchlab.git
git push -u origin main
```

If using the already initialized workspace checkout, skip `git init` if appropriate and review `git status` before committing. The project has no chosen open-source license; choose and add one before granting reuse rights.

Implementation references: [Streamlit AppTest](https://docs.streamlit.io/develop/api-reference/app-testing/st.testing.v1.apptest) for app integration checks, and [SciPy's Beta distribution](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.beta.html) for posterior quantiles.

## Working with the v0.4 tools

- **Practice scenarios** in the sidebar offers one-shot, away-ball and need-three situations. Select one, then click **Load practice scenario**; selecting its name alone changes nothing.
- **Model & assumptions → Save or restore a scenario** downloads all game, team, seed and trial settings as versioned JSON. Upload the file and click **Load scenario** to restore it. Values are validated before settings change.
- **Override only the next home three** sets an optional accuracy for that one shot. Later home threes keep their team accuracy; the chart's Current marker uses the override when enabled.
- **Swap team policies** exchanges shooting rates, shot mix and durations while preserving scores, clock and possession.
- **Audit the possession timeline** lists each completed attempt's end time, remaining clock and forced/normal policy.
- Each choice now shows the expected final margin and 5th–95th outcome percentiles. These describe game outcomes under fixed inputs, not confidence intervals. Mean margin and win probability are different objectives and can rank shots differently.
- **Download final-margin distributions** exports exact and sampled probabilities as fractions. **Download full analysis JSON** contains the input scenario, outcomes, seed, Wilson intervals and distribution diagnostics, with explicit units.
- The CSV tab previews records and duration ranges, plots posterior accuracy intervals and provides downloadable validation errors. Semicolon/tab separators and binary/NUL encodings have specific correction guidance.

### Paired Monte Carlo diagnostics

Both choices use matched random trials. For each trial, the difference between the two win indicators is in [-1,1]. The displayed 95% Hoeffding interval bounds its mean with half-width `sqrt(2 * log(40) / trials)`, clipped to [-1,1] and displayed in percentage points. It is deliberately conservative and remains nonzero even when the sampled indicators are identical. It is separate from the individual Wilson intervals and from posterior shooting uncertainty. Exact DP remains the decision's main result.

Total-variation distance is half the sum of absolute probability errors across all final margins. The maximum pointwise error is the largest discrepancy for any single margin. Both are zero for identical distributions.

### Command-line use

```bash
python -m clutchlab --trials 20000 --seed 42
python -m clutchlab --scenario my_scenario.json --output analysis.json
```

The first command writes the demo report to stdout; the second reads a saved scenario and writes a report file. Invalid input exits with code 2 and an actionable error. The CLI and app share the same probability engine, including next-three overrides.
