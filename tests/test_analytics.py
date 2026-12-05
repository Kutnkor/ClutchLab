import pytest
from clutchlab.analytics import possession_timeline, margin_statistics
from clutchlab.engine import Outcome
from clutchlab.engine import GameState, TeamPolicy


def test_timeline_reports_away_first_forced_home_and_buzzer():
    policy=TeamPolicy(.5,.3,.4,10)
    rows=possession_timeline(GameState(20,-1,"away"),policy,policy)
    assert [r["Team"] for r in rows]==["away","home"]
    assert [r["Clock left (s)"] for r in rows]==[10,0]
    assert [r["Shot policy"] for r in rows]==["Normal play","Forced decision"]
    assert possession_timeline(GameState(9,0),policy,policy)==[]


def test_exact_margin_moments_and_discrete_quantiles():
    stats=margin_statistics(Outcome(.6,.4,0,{0:.4,2:.6}))
    assert stats["mean"]==pytest.approx(1.2)
    assert stats["standard_deviation"]==pytest.approx(.96**.5)
    assert (stats["p05"],stats["p95"])==(0,2)
    assert margin_statistics(Outcome(0,0,1,{-4:1}))["standard_deviation"]==0


def test_distribution_distance_accounts_for_nonoverlapping_support():
    from clutchlab.analytics import distribution_distance
    a=Outcome(1,0,0,{1:1})
    b=Outcome(0,1,0,{0:1})
    assert distribution_distance(a,b)=={"total_variation":1,"max_pointwise_error":1}
    assert distribution_distance(a,a)=={"total_variation":0,"max_pointwise_error":0}
