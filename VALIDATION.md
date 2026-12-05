# Local validation — v0.4

Verified on 5 December 2026 (Europe/Istanbul).

- Python: 3.11.1
- Platform: macOS-26.7.3-arm64-arm-64bit
- streamlit: 1.68.0
- numpy: 2.4.6
- plotly: 6.9.0
- scipy: 1.17.1
- pytest: 9.2.0

## Automated checks

- `python -m pytest -q`: **104 passed**.
- `python -m pip check`: **No broken requirements found**.
- An independent reference test enumerates all 486 scoring paths with rational arithmetic and agrees with both demo DP results to 1e-14.
- Release archive is extracted into a fresh folder and the same suite is run against that source before delivery.

## Running-app checks

- Started Streamlit on loopback port 8501; the page and `/_stcore/health` both returned HTTP 200.
- Browser verified the initial 72–76 / 1:24 demo and exact output.
- Changing remaining seconds to zero displayed equal choices, 0% win, 0% tie, 100% loss; Reset to demo restored 84 seconds and the original results.
- Native browser file chooser uploaded `data/synthetic_shots.csv`; 120 rows were accepted and Apply updated the team settings and results.
- Native browser upload of a malformed CSV was rejected without changing settings.
- Native browser upload of five home two-point records applied the posterior mean 6/7, kept home three-point accuracy at 36%, and kept away settings.
- Synthetic preview, applying estimates, and reset were checked again in the final UI; apply/reset select the Decision lab tab.
- Responsive rendering checked at the default narrow panel and a 1440 × 1000 desktop viewport; the desktop view shows the decisions side by side.
- Final inspected browser console had no captured errors.
- The temporary QA tab and server are closed after verification; start the app with the README command.

## Reproduced demo

| Choice | Exact win | Exact tie | Exact loss | MC win | 95% Wilson interval |
| --- | ---: | ---: | ---: | ---: | --- |
| Take a 2 | 6.170335481% | 6.673731029% | 87.155933490% | 6.19000% | 5.864373%–6.532454% |
| Take a 3 | 8.351210504% | 4.290348864% | 87.358440631% | 8.51500% | 8.136109%–8.909824% |

Break-even forced-three accuracy: **23.916849680%**. Trials: 20,000; seed: 42.

## Verification limits

- The repository is public at https://github.com/Kutnkor/ClutchLab. Current remote CI status is shown on its Actions page.
- No live-game dataset or empirical calibration was supplied. Results validate the specified mathematical model, not real-world forecasting accuracy.
- Posterior input uncertainty is displayed but not propagated into win probabilities.

## v0.4 follow-up verification

- 104 tests pass locally, including scenario/preset flows, imports, exports, CLI behavior, numeric guards and a 6,000-second deterministic DP horizon.
- Branch-aware coverage: 92.14% across `clutchlab`; CI enforces a minimum of 80%. CLI child-process execution is tested but not included in the measured coverage.
- Native browser checks verified unchanged demo results, a JSON report download, the synthetic dataset's posterior chart, practice preset loading, a forced-next-three override reaching 100% win in the one-shot-down-one case, and demo reset.
- The final inspected browser console had no captured errors.
- Twenty nonempty improvement commits follow the original implementation. No contribution timestamps were backdated.
