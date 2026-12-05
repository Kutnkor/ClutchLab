from clutchlab.charts import posterior_chart
from clutchlab.data import shot_summary
from clutchlab.engine import TeamPolicy


def test_posterior_chart_uses_percentage_units_and_prior_only_interval():
    policy=TeamPolicy(.55,.36,.4,12)
    chart=posterior_chart(shot_summary([]),policy,policy)
    assert list(chart.data[0].x)==[50]*4
    assert list(chart.data[0].error_x.array)==[45]*4
    assert list(chart.data[0].error_x.arrayminus)==[45]*4
    assert chart.data[1].x[1]==36
