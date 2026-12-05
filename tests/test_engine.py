from dataclasses import replace
from fractions import Fraction
from itertools import product

import pytest

from clutchlab.engine import (GameState, TeamPolicy, decision_message, exact_outcome,
                             possession_schedule, sensitivity, simulate, wilson_interval)


@pytest.fixture
def policy():
    return TeamPolicy(0.6, 0.3, 0.4, 10)


@pytest.mark.parametrize("margin,expected", [(1, (1, 0, 0)), (-1, (0, 0, 1)), (0, (0, 1, 0))])
def test_expired_clock(margin, expected, policy):
    state = GameState(0, margin)
    result = exact_outcome(state, policy, policy, 3)
    mc = simulate(state, policy, policy, 3, trials=1000)
    assert (result.win, result.tie, result.loss) == expected
    assert mc.outcome == result
    assert result.distribution == {margin: 1.0}


@pytest.mark.parametrize("shot,win", [(2, 0.6), (3, 0.3)])
def test_one_possession_matches_hand_calculation(shot, win, policy):
    result = exact_outcome(GameState(10, -1), policy, policy, shot)
    assert result.win == pytest.approx(win)
    assert result.tie == 0
    assert result.loss == pytest.approx(1 - win)


def test_tie_is_not_counted_as_win(policy):
    result = exact_outcome(GameState(10, -2), policy, policy, 2)
    assert (result.win, result.tie, result.loss) == pytest.approx((0, 0.6, 0.4))


def test_buzzer_shot_counts_and_unfinished_shot_does_not(policy):
    certain = replace(policy, two_pct=1)
    buzzer = GameState(10, -1)
    unfinished = GameState(9, -1)
    for solver in (exact_outcome, lambda *args: simulate(*args, trials=1000).outcome):
        assert solver(buzzer, certain, policy, 2).win == 1
        assert solver(unfinished, certain, policy, 2).loss == 1
    assert possession_schedule(unfinished, certain, policy) == ()


def test_same_seed_same_sample(policy):
    state = GameState(84, -4)
    assert simulate(state, policy, policy, 3, seed=123) == simulate(state, policy, policy, 3, seed=123)


def test_monte_carlo_converges_to_exact(policy):
    state = GameState(80, -2, "away")
    exact = exact_outcome(state, policy, policy, 3)
    sample = simulate(state, policy, policy, 3, trials=150_000, seed=2026)
    assert sample.outcome.win == pytest.approx(exact.win, abs=0.004)
    assert sample.outcome.tie == pytest.approx(exact.tie, abs=0.004)
    assert sample.outcome.loss == pytest.approx(exact.loss, abs=0.004)
    assert sum(sample.outcome.distribution.values()) == pytest.approx(1)


def test_away_first_then_force_home_once():
    # Away always scores 2; home's normal play always scores 2.
    # A forced home 3 is certain and must be applied exactly once.
    policy = TeamPolicy(1, 1, 0, 10)
    state = GameState(40, 0, "away")
    assert [t.forced for t in possession_schedule(state, policy, policy)] == [False, True, False, False]
    for solver in (exact_outcome, lambda *args: simulate(*args, trials=1000).outcome):
        assert solver(state, policy, policy, 2).distribution == {0: 1}
        assert solver(state, policy, policy, 3).distribution == {1: 1}


def test_away_uses_own_policy():
    home = TeamPolicy(0, 0, 0, 10)
    away = TeamPolicy(1, 0, 0, 10)
    assert exact_outcome(GameState(10, 1, "away"), home, away, 3).distribution == {-1: 1}


def test_forced_three_override_keeps_later_three_accuracy_fixed():
    home = TeamPolicy(0, 0.2, 1, 10)
    away = TeamPolicy(0, 0, 0, 10)
    state = GameState(30, -3)
    # Need both 3s to win: first succeeds with 0.8, next with fixed 0.2.
    result = exact_outcome(state, home, away, 3, forced_three_pct=0.8)
    assert result.win == pytest.approx(0.16)
    assert result.tie == pytest.approx(0.8 * 0.8 + 0.2 * 0.2)
    sweep = sensitivity(state, home, away)
    assert sweep.take_three[-1] == pytest.approx(0.2)
    assert sweep.take_three[50] == pytest.approx(0.1)


def test_sensitivity_interior_crossing_and_affine_curve(policy):
    # Trailing by one: either made shot wins; break-even is p2 = 60%.
    state = GameState(10, -1)
    sweep = sensitivity(state, policy, policy)
    assert sweep.status == "crossing"
    assert sweep.crossing == pytest.approx(0.6)
    for index in (0, 19, 57, 100):
        assert sweep.take_three[index] == pytest.approx(exact_outcome(state, policy, policy, 3, index / 100).win)


def test_sensitivity_identical_when_no_home_shot_can_change_the_outcome():
    policy = TeamPolicy(0.6, 0.3, 0.4, 10)
    assert sensitivity(GameState(0, 0), policy, policy).status == "identical"
    assert sensitivity(GameState(10, 10), policy, policy).status == "identical"


def test_sensitivity_endpoint_crossing(policy):
    sweep = sensitivity(GameState(10, -2), policy, policy)
    assert sweep.status == "crossing"
    assert sweep.crossing == 0  # A 2 can only tie; a made 3 wins.


def test_equal_and_near_equal_decision_messages(policy):
    from clutchlab.engine import Outcome
    outcome = exact_outcome(GameState(0, 0), policy, policy)
    assert decision_message(outcome, outcome)[0] == "Equal win probability"
    close = Outcome(0.0005, 0, 0.9995, {})
    assert decision_message(outcome, close)[0] == "Very close decision"
    assert "0.0500" in decision_message(outcome, close)[1]


def test_probability_mass_and_wilson_endpoints(policy):
    result = exact_outcome(GameState(600, -4), policy, policy, 2)
    assert result.win + result.tie + result.loss == pytest.approx(1)
    assert sum(result.distribution.values()) == pytest.approx(1)
    assert all(p >= 0 for p in result.distribution.values())
    assert wilson_interval(0, 100)[0] == pytest.approx(0)
    assert wilson_interval(100, 100)[1] == pytest.approx(1)
    assert wilson_interval(50, 100) == pytest.approx((0.4038315304, 0.5961684696))


@pytest.mark.parametrize("kwargs", [dict(two_pct=-0.1), dict(three_pct=float("nan")),
                                   dict(three_share=1.1), dict(possession_seconds=0), dict(possession_seconds=1.5)])
def test_invalid_policy_rejected(kwargs, policy):
    with pytest.raises(ValueError):
        replace(policy, **kwargs)


@pytest.mark.parametrize("args", [(-1, 0), (1.2, 0), (1, 1.1), (0, 0, "invalid")])
def test_invalid_state_rejected(args):
    with pytest.raises(ValueError):
        GameState(*args)


def test_invalid_simulation_arguments(policy):
    with pytest.raises(ValueError):
        simulate(GameState(1, 0), policy, policy, trials=0)
    with pytest.raises(ValueError):
        simulate(GameState(1, 0), policy, policy, seed=-1)
    with pytest.raises(ValueError):
        exact_outcome(GameState(0, 0), policy, policy, 3, 1.1)


def test_demo_matches_independent_rational_path_enumeration():
    # Independent reference: explicitly enumerate the 2 * 3**5 shot paths.
    # No engine transition, schedule or convolution helper is used here.
    home_normal = [(0, Fraction("0.526")), (2, Fraction("0.330")), (3, Fraction("0.144"))]
    away_normal = [(0, Fraction("0.543")), (-2, Fraction("0.338")), (-3, Fraction("0.119"))]
    state = GameState(84, -4)
    home = TeamPolicy(.55, .36, .40, 12)
    away = TeamPolicy(.52, .34, .35, 14)
    for shot, make in ((2, Fraction("0.55")), (3, Fraction("0.36"))):
        first = [(0, 1 - make), (shot, make)]
        reference = [Fraction(0), Fraction(0), Fraction(0)]
        for path in product(first, away_normal, home_normal, away_normal, home_normal, away_normal):
            margin = -4 + sum(points for points, _ in path)
            probability = Fraction(1)
            for _, mass in path:
                probability *= mass
            reference[0 if margin > 0 else 1 if margin == 0 else 2] += probability
        result = exact_outcome(state, home, away, shot)
        assert (result.win, result.tie, result.loss) == pytest.approx([float(x) for x in reference], abs=1e-14)


def test_paired_simulation_matches_individual_samples_and_uses_correct_sign(policy):
    from clutchlab.engine import simulate_pair
    state=GameState(10,-1)
    paired=simulate_pair(state,policy,policy,trials=2000,seed=7)
    assert paired.two==simulate(state,policy,policy,2,trials=2000,seed=7)
    assert paired.three==simulate(state,policy,policy,3,trials=2000,seed=7)
    assert paired.win_difference==pytest.approx(paired.three.outcome.win-paired.two.outcome.win)
    assert paired.win_difference_interval[0] <= -.3 <= paired.win_difference_interval[1]


def test_paired_interval_does_not_claim_certainty_from_identical_sample(policy):
    from clutchlab.engine import simulate_pair
    paired=simulate_pair(GameState(0,0),policy,policy,trials=1000)
    assert paired.win_difference==0
    assert paired.win_difference_interval[0]<0<paired.win_difference_interval[1]


@pytest.mark.parametrize("value",[True,False,"0.5",None,complex(.5,0)])
def test_probability_contract_rejects_wrong_numeric_types(value,policy):
    with pytest.raises(ValueError,match="between 0 and 1"):
        replace(policy,two_pct=value)


@pytest.mark.parametrize("shot",[2.0,True,"3"])
def test_forced_shot_is_a_whole_integer_choice_even_at_zero_clock(shot,policy):
    with pytest.raises(ValueError):
        exact_outcome(GameState(0,0),policy,policy,shot)


def test_long_deterministic_horizon_keeps_exact_margin_without_padding():
    home=TeamPolicy(1,1,0,1)
    away=TeamPolicy(0,0,0,1)
    state=GameState(6000,5)
    assert exact_outcome(state,home,away,2).distribution=={6005:1}
    assert exact_outcome(state,home,away,3).distribution=={6006:1}
