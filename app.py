"""Run with: python -m streamlit run app.py"""
from pathlib import Path
from dataclasses import asdict

import streamlit as st
from clutchlab.scenarios import DEMO_SCENARIO, PRESETS, Scenario, from_controls
from clutchlab.analytics import possession_timeline, margin_statistics, distribution_distance
from clutchlab.reports import distribution_csv, analysis_report, validation_errors_csv

from clutchlab.charts import BLUE, LIME, distribution_chart, sensitivity_chart, posterior_chart
from clutchlab.data import (CsvValidationError, MAX_DURATION_SECONDS, MIN_SAMPLES,
                            derive_policies, duration_audit, parse_csv, shot_summary)
from clutchlab.engine import (GameState, TeamPolicy, decision_message, exact_outcome,
                             possession_schedule, sensitivity, simulate_pair)

ROOT = Path(__file__).resolve().parent
DEMO = DEMO_SCENARIO.controls()

st.set_page_config(page_title="ClutchLab · The next possession", page_icon="🏀", layout="wide")
st.markdown("""<style>
    .block-container {max-width: 1450px; padding-top: 4.5rem; padding-bottom: 3rem;}
    h1 {letter-spacing: -.055em; font-weight: 800 !important; font-size: 3.4rem !important;}
    h2 {letter-spacing: -.025em;}
    p, li, label {font-size: 1rem;}
    .eyebrow {color:#b9f65d; letter-spacing:.18em; font-size:.85rem; font-weight:700; margin-bottom:.3rem;}
    .subline {color:#9caec4; margin-bottom:1.6rem;}
    .scoreboard {display:flex; align-items:center; justify-content:space-between; gap:1rem;
        background:linear-gradient(110deg,#172433,#141d2a); border:1px solid #2d3c50;
        border-radius:16px; padding:1.3rem 1.8rem; margin:.8rem 0 1.8rem;}
    .score {font-size:2.6rem; font-weight:800; letter-spacing:-.04em; white-space:nowrap;}
    .board-label {color:#a8bad0; font-size:.9rem; margin-bottom:.15rem;}
    .clock {font-size:2.2rem; font-weight:700; font-variant-numeric:tabular-nums;}
    .decision {border-left:4px solid #b9f65d; background:#182526; padding:1rem 1.3rem; border-radius:0 12px 12px 0; margin-bottom:1.4rem;}
    .decision strong {font-size:1.4rem;}
    .decision p {color:#d5e4d2; margin:.3rem 0 0;}
    [data-testid="stMetricValue"] {font-variant-numeric:tabular-nums;}
    [data-testid="stSidebar"] {border-right:1px solid #263244;}
    @media(max-width:650px) { .scoreboard {padding:1rem; flex-wrap:wrap;} .score {font-size:2rem;} h1 {font-size:2.7rem !important;} }
</style>""", unsafe_allow_html=True)

for key, value in DEMO.items():
    st.session_state.setdefault(key, value)
st.session_state.setdefault("data_source", "Upload CSV")
st.session_state.setdefault("upload_generation", 0)


def reset_demo():
    st.session_state.update(DEMO)
    st.session_state["workspace_tab"] = "Decision lab"
    st.session_state["data_source"] = "Upload CSV"
    st.session_state["upload_generation"] += 1
    st.session_state.pop("applied_provenance", None)
    st.session_state.pop("applied_values", None)


def restore_scenario(scenario):
    st.session_state.update(scenario.controls())
    st.session_state["workspace_tab"] = "Decision lab"
    st.session_state.pop("applied_provenance", None)
    st.session_state.pop("applied_values", None)


def swap_policies():
    restore_scenario(from_controls(st.session_state).swap_policies())


def apply_csv(policies, provenance):
    imported = {}
    for team, policy in policies.items():
        imported.update({f"{team}_two": policy.two_pct * 100,
                         f"{team}_three": policy.three_pct * 100,
                         f"{team}_share": policy.three_share * 100,
                         f"{team}_duration": policy.possession_seconds})
    st.session_state.update(imported)
    st.session_state["applied_values"] = imported
    st.session_state["applied_provenance"] = provenance
    st.session_state["workspace_tab"] = "Decision lab"


def policy_controls(team, label):
    with st.expander(label, expanded=True):
        st.number_input("2P make probability (%)", min_value=0.0, max_value=100.0, step=1.0,
                        format="%.2f", key=f"{team}_two")
        st.number_input("3P make probability (%)", min_value=0.0, max_value=100.0, step=1.0,
                        format="%.2f", key=f"{team}_three")
        st.slider("Normal-play 3P attempt share (%)", 0.0, 100.0, step=1.0, format="%.2f", key=f"{team}_share")
        st.number_input("Fixed possession duration (s)", min_value=1, max_value=MAX_DURATION_SECONDS, step=1, key=f"{team}_duration")


def current_policy(team):
    return TeamPolicy(st.session_state[f"{team}_two"] / 100,
                      st.session_state[f"{team}_three"] / 100,
                      st.session_state[f"{team}_share"] / 100,
                      st.session_state[f"{team}_duration"])


@st.cache_data(show_spinner=False,max_entries=64)
def calculate(state, home, away, trials, seed, forced_three_pct=None):
    paired=simulate_pair(state,home,away,trials=trials,seed=seed,forced_three_pct=forced_three_pct)
    return (exact_outcome(state, home, away, 2), exact_outcome(state, home, away, 3,forced_three_pct),
            paired.two,paired.three,sensitivity(state, home, away),paired)


with st.sidebar:
    st.markdown("### Set the situation")
    st.button("Reset to demo", on_click=reset_demo, use_container_width=True)
    st.caption("Demo assumptions: 72–76, 84 seconds, home ball. All example settings can be changed here.")
    with st.expander("Practice scenarios"):
        preset = st.selectbox("Starting situation", list(PRESETS), key="preset_choice")
        st.button("Load practice scenario", on_click=restore_scenario, args=(PRESETS[preset],))
        st.caption("Illustrative assumptions, ready for you to edit. Choosing a name alone does not change the match.")
    with st.expander("Game state", expanded=True):
        left, right = st.columns(2)
        left.number_input("Home score", 0, 300, key="home_score")
        right.number_input("Away score", 0, 300, key="away_score")
        st.number_input("Time remaining (s)", 0, 600, key="seconds")
        st.selectbox("Possession", ["home", "away"], format_func=lambda x: "Home · our team" if x == "home" else "Away · opponent", key="possession")
    policy_controls("home", "Home · our team")
    with st.expander("Override only the next home three"):
        st.checkbox("Use a different next-three accuracy",key="override_next_three")
        st.number_input("Forced next 3P accuracy (%)",0.0,100.0,step=1.0,key="next_three_accuracy",
                        disabled=not st.session_state.override_next_three)
        st.caption("Optional: changes the forced shot only. Later home threes keep the home team setting.")
    policy_controls("away", "Away · opponent")
    st.button("Swap team policies",on_click=swap_policies,use_container_width=True)
    st.caption("Swap shooting rates, shot mix and durations. Scores, clock and possession stay as entered.")
    with st.expander("Monte Carlo settings"):
        st.number_input("Simulation trials", 1000, 200_000, step=1000, key="trials")
        st.number_input("Random seed", 0, 2_147_483_647, key="seed")
        st.caption("The main result uses exact DP. Trial count changes only the Monte Carlo check.")

home, away = current_policy("home"), current_policy("away")
state = GameState(st.session_state.seconds, st.session_state.home_score - st.session_state.away_score, st.session_state.possession)
forced_three_pct=st.session_state.next_three_accuracy/100 if st.session_state.override_next_three else None
effective_next_three=home.three_pct if forced_three_pct is None else forced_three_pct
two, three, mc_two, mc_three, sweep, paired = calculate(state, home, away, st.session_state.trials, st.session_state.seed,forced_three_pct)
turns = possession_schedule(state, home, away)

st.markdown('<div class="eyebrow">THE NEXT POSSESSION</div>', unsafe_allow_html=True)
st.title("ClutchLab")
st.markdown('<div class="subline">Two points or three? Put the late-game decision to the test.</div>', unsafe_allow_html=True)
mins, secs = divmod(state.seconds_remaining, 60)
possessor = "HOME · OUR TEAM" if state.possession == "home" else "AWAY · OPPONENT"
st.markdown(f'''<div class="scoreboard">
    <div><div class="board-label">HOME / AWAY</div><div class="score">{st.session_state.home_score} <span style="color:#62748b">–</span> {st.session_state.away_score}</div></div>
    <div><div class="board-label">REGULATION LEFT</div><div class="clock">{mins}:{secs:02d}</div></div>
    <div><div class="board-label">POSSESSION</div><strong>{possessor}</strong><div class="board-label">Home margin: {state.margin:+d} points</div></div>
    </div>''', unsafe_allow_html=True)

is_demo = all(st.session_state[k] == v for k, v in DEMO.items())
if is_demo:
    st.caption("DEMO ASSUMPTIONS · Home: 55% 2P / 36% 3P / 40% threes / 12 s. Away: 52% / 34% / 35% / 14 s. Edit in the sidebar.")
else:
    st.caption("CUSTOM SITUATION · Results recalculate automatically from the sidebar settings. All outcomes are for home / our team.")
if "applied_values" in st.session_state:
    unchanged = all(st.session_state[k] == v for k, v in st.session_state.applied_values.items())
    st.caption("CSV estimates applied to the team settings." if unchanged else "CSV estimates were applied; some team settings have since been edited.")

lab, data_tab, model_tab = st.tabs(["Decision lab", "Your data", "Model & assumptions"], key="workspace_tab", on_change="rerun")
with lab:
    title, detail = decision_message(two, three)
    st.markdown(f'<div class="decision"><strong>{title}</strong><p>{detail}</p></div>', unsafe_allow_html=True)
    if not any(t.forced for t in turns):
        st.info("No home possession finishes before the buzzer. Neither forced shot can be taken, so both choices produce the same result.")
    st.caption("MAIN RESULT · Exact dynamic programming · Regulation only · Ties stay separate")
    for col, label, result, color in zip(st.columns(2), ("Take a 2", "Take a 3"), (two, three), (BLUE, LIME)):
        with col, st.container(border=True):
            st.markdown(f'<h3 style="color:{color};margin-top:0">{label}</h3>', unsafe_allow_html=True)
            st.metric("Win at the final buzzer", f"{result.win:.2%}")
            c1, c2 = st.columns(2)
            c1.metric("Tie", f"{result.tie:.2%}")
            c2.metric("Loss", f"{result.loss:.2%}")
            stats = margin_statistics(result)
            st.caption(f"Expected final margin: {stats['mean']:+.2f} points. 5th–95th percentile: {stats['p05']:+d} to {stats['p95']:+d} points.")
            st.caption("The percentile range describes game outcomes under fixed inputs; it is not a confidence interval.")
    delta = (three.win - two.win) * 100
    st.caption(f"Take a 3 − Take a 2: {delta:+.4f} percentage points. Differences below 0.1 pp are labelled ‘very close’; this is a display threshold, not a significance test.")
    st.subheader("Where does the decision change?")
    st.caption("Vary only the make probability of the next forced three. Every later possession keeps the current team settings.")
    st.plotly_chart(sensitivity_chart(sweep, effective_next_three, two, three), width="stretch", key="sensitivity_chart")
    if sweep.status == "crossing":
        st.info(f"Break-even next-three accuracy: {sweep.crossing:.2%}. Both decisions have the same exact win probability at this point.")
    elif sweep.status == "identical":
        st.info("Equal throughout: both choices have the same win probability for every next-three accuracy from 0% to 100%.")
    else:
        leader = "Take a 3" if sweep.take_three[0] > sweep.take_two[0] else "Take a 2"
        st.info(f"No crossing in the 0–100% range. {leader} has the higher win probability throughout.")
    st.subheader("The final-margin picture")
    st.caption("Bars: exact probability. White circles: Monte Carlo sample. Positive margins mean home wins; zero means a tie.")
    for col, label, result, sample, color in zip(st.columns(2), ("Take a 2", "Take a 3"), (two, three), (mc_two, mc_three), (BLUE, LIME)):
        with col:
            st.markdown(f"**{label} · final score margin**")
            st.plotly_chart(distribution_chart(result, sample, color), width="stretch", key=f"distribution_{label}")
            lo, hi = sample.win_interval
            st.write(f"Monte Carlo win: **{sample.outcome.win:.2%}** · Exact: **{result.win:.2%}**")
            st.caption(f"95% Wilson interval: {lo:.2%}–{hi:.2%} · Simulation sampling uncertainty")
            st.caption(f"Simulation − exact: {(sample.outcome.win-result.win)*100:+.3f} pp · {sample.trials:,} trials · seed {sample.seed}")
            distance=distribution_distance(result,sample.outcome)
            st.caption(f"Full-distribution distance (total variation): {distance['total_variation']:.2%} probability mass. Largest single-margin error: {distance['max_pointwise_error']*100:.3f} pp. Zero means identical distributions.")
    st.caption("Wilson intervals describe simulated win-rate sampling error under fixed inputs. They do not measure how well this simplified model matches real basketball.")
    lo,hi=paired.win_difference_interval
    st.write(f"Paired Monte Carlo win difference (3 − 2): **{paired.win_difference*100:+.3f} pp**.")
    st.caption(f"95% Hoeffding interval for the difference: {lo*100:+.3f} to {hi*100:+.3f} pp. This conservative sampling bound uses paired trials; it is separate from each choice's Wilson interval.")
    st.download_button("Download final-margin distributions", distribution_csv(two,three,mc_two,mc_three),
                       "clutchlab_distributions.csv", "text/csv")
    st.download_button("Download full analysis JSON", analysis_report(from_controls(st.session_state),two,three,mc_two,mc_three,sweep),
                       "clutchlab_analysis.json", "application/json")

with data_tab:
    st.subheader("Bring your own possessions")
    st.write("Use one row per completed shot possession. Home always means your team.")
    st.code("team,shot_type,made,possession_seconds\nhome,2,1,12\naway,3,0,15", language="csv")
    sample_bytes = (ROOT / "data" / "synthetic_shots.csv").read_bytes()
    st.download_button("Download synthetic example CSV", sample_bytes, "clutchlab_synthetic.csv", "text/csv")
    st.caption("Entirely synthetic practice data; no real game observations.")
    source = st.radio("Data source", ["Upload CSV", "Synthetic example"], horizontal=True, key="data_source")
    uploaded = st.file_uploader("Upload shot possessions (UTF-8 CSV, up to 5 MB)", type=["csv"], key=f"upload_{st.session_state.upload_generation}") if source == "Upload CSV" else None
    content = uploaded.getvalue() if uploaded is not None else sample_bytes if source == "Synthetic example" else None
    if content is not None:
        try:
            records = parse_csv(content)
        except CsvValidationError as error:
            st.error("CSV rejected. Fix the rows below and upload again. No team settings were changed.")
            for issue in error.issues[:5]:
                st.write(f"Line {issue.line}: {issue.message}")
            if len(error.issues)>5:
                st.caption(f"Showing the first 5 of {len(error.issues):,} issues in text; the table and download include every issue.")
            st.dataframe([{"CSV line": issue.line, "Problem": issue.message} for issue in error.issues], hide_index=True, width="stretch")
            st.download_button("Download CSV validation errors",validation_errors_csv(error.issues),"clutchlab_csv_errors.csv","text/csv")
        else:
            st.success(f"Validated {len(records):,} shot possessions.")
            with st.expander("Inspect uploaded records and possession durations"):
                st.caption(f"First {min(50,len(records))} records shown in original order. These are observations; the model uses a rounded team median.")
                st.table([asdict(record) for record in records[:50]])
                st.table(duration_audit(records))
            st.markdown("**Shot accuracy · Beta(1,1) prior**")
            st.caption("Posterior mean = (makes + 1) / (attempts + 2). Intervals below are equal-tailed 90% posterior credible intervals for the unknown shooting rate.")
            st.plotly_chart(posterior_chart(shot_summary(records),home,away),width="stretch",key="posterior_chart")
            st.caption("Green intervals: 90% posterior uncertainty about accuracy. Blue diamonds: current model inputs. Zero-attempt intervals show only the prior.")
            st.dataframe(shot_summary(records), hide_index=True, width="stretch",
                         column_config={name: st.column_config.NumberColumn(format="%.2f%%") for name in ("Posterior mean (%)", "90% posterior low (%)", "90% posterior high (%)")})
            st.info(f"Few shots leave more uncertainty about the true make rate. At least {MIN_SAMPLES} attempts per shot category are required to apply that accuracy; this minimum is a product rule, not a guarantee of precision. A zero-attempt category shows the prior only.")
            policies, provenance = derive_policies(records, home, away)
            st.markdown("**Settings preview · including fallbacks**")
            st.dataframe(provenance, hide_index=True, width="stretch")
            eligible = any(row["Use for accuracy"] for row in shot_summary(records)) or any(sum(r.team == t for r in records) >= MIN_SAMPLES for t in ("home", "away"))
            st.button("Apply CSV estimates to model", type="primary", disabled=not eligible,
                      on_click=apply_csv, args=(policies, provenance))
            st.caption("3P share uses the team's observed shot mix; possession duration uses its median, rounded half up to at least one second. Each requires at least five team records. Missing or sparse categories keep the current setting.")
            st.caption("The engine plugs in posterior means. The 90% posterior intervals are input-estimation uncertainty; they are separate from the 95% Monte Carlo Wilson intervals and are not propagated into win probabilities.")
    if "applied_provenance" in st.session_state:
        with st.expander("Last applied CSV settings"):
            st.dataframe(st.session_state.applied_provenance, hide_index=True, width="stretch")

with model_tab:
    with st.expander("Save or restore a scenario"):
        st.download_button("Download scenario JSON", from_controls(st.session_state).to_json(),
                           "clutchlab_scenario.json", "application/json")
        saved = st.file_uploader("Restore a scenario JSON", type=["json"], key="scenario_upload")
        if saved is not None:
            try:
                restored = Scenario.from_json(saved.getvalue())
            except ValueError as error:
                st.error(str(error))
            else:
                st.caption(f"Ready: {restored.home_score}–{restored.away_score}, {restored.seconds} s. Settings change only when you click Load.")
                st.button("Load scenario", on_click=restore_scenario, args=(restored,))
    st.subheader("A small model, explicit rules")
    st.markdown("""
    - **Clock:** each team has a fixed, positive whole-second possession duration. A shot finishing exactly at the buzzer counts. An unfinished possession scores zero.
    - **Possession:** the ball switches teams after every completed possession, whether the shot is made or missed.
    - **Decision:** force a two or a three on home's first completed possession. If away has the ball, away goes first. Later possessions use the same normal-play shot mix in both scenarios.
    - **Scoring:** shots are independent Bernoulli outcomes with fixed make probabilities. Only 0, 2 or 3 points can be scored on a possession.
    - **Outcome:** final home − away margin greater than zero is a win; zero is a tie; less than zero is a loss. Ties receive no assumed overtime value.
    - **Outside this model:** free throws, offensive rebounds, turnovers, intentional fouls, timeouts and overtime. The model has no shot clock, fatigue or score-dependent strategy.
    - **Exact DP:** move probability mass through every completed possession, combining paths with the same margin. Both decisions and the sensitivity chart use these exact probabilities, up to floating-point precision.
    - **Monte Carlo:** sample those same transitions with a NumPy seed. Its 95% Wilson interval describes simulation sampling uncertainty. The same seed is used for both choices; the two samples are paired, not independent experiments.
    """)
    st.write(f"Current schedule: **{sum(t.team == 'home' for t in turns)} home / {sum(t.team == 'away' for t in turns)} away** completed possessions.")
    with st.expander("Audit the possession timeline"):
        timeline = possession_timeline(state, home, away)
        if timeline:
            st.table(timeline)
        else:
            st.write("No shot completes before the final buzzer.")
    st.caption("Home possession duration is used for both forced shot types. The break-even curve is straight because only one shot probability changes. These are conditional model results, not calibrated real-world win forecasts.")
