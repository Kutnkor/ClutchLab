import csv
import io
import pytest
from clutchlab.engine import exact_outcome, simulate
from clutchlab.scenarios import DEMO_SCENARIO as DEMO
from clutchlab.reports import distribution_csv


def results():
    return [exact_outcome(DEMO.state,DEMO.home,DEMO.away,s) for s in (2,3)]+[simulate(DEMO.state,DEMO.home,DEMO.away,s) for s in (2,3)]


def test_distribution_csv_preserves_each_choice_probability_mass():
    rows=list(csv.DictReader(io.StringIO(distribution_csv(*results()))))
    for choice in ("take_2","take_3"):
        selected=[r for r in rows if r["choice"]==choice]
        assert sum(float(r["exact_probability"]) for r in selected)==pytest.approx(1)
        assert sum(float(r["simulated_probability"]) for r in selected)==pytest.approx(1)
        assert any(int(r["margin_points"])==0 for r in selected)
