from clutchlab.analytics import possession_timeline
from clutchlab.engine import GameState, TeamPolicy


def test_timeline_reports_away_first_forced_home_and_buzzer():
    policy=TeamPolicy(.5,.3,.4,10)
    rows=possession_timeline(GameState(20,-1,"away"),policy,policy)
    assert [r["Team"] for r in rows]==["away","home"]
    assert [r["Clock left (s)"] for r in rows]==[10,0]
    assert [r["Shot policy"] for r in rows]==["Normal play","Forced decision"]
    assert possession_timeline(GameState(9,0),policy,policy)==[]
