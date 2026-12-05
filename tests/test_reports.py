import csv
import io
import pytest
import json
from clutchlab.engine import exact_outcome, simulate
from clutchlab.scenarios import DEMO_SCENARIO as DEMO
from clutchlab.reports import distribution_csv, analysis_report
from clutchlab.engine import sensitivity
from clutchlab.scenarios import Scenario


def results():
    return [exact_outcome(DEMO.state,DEMO.home,DEMO.away,s) for s in (2,3)]+[simulate(DEMO.state,DEMO.home,DEMO.away,s) for s in (2,3)]


def test_distribution_csv_preserves_each_choice_probability_mass():
    rows=list(csv.DictReader(io.StringIO(distribution_csv(*results()))))
    for choice in ("take_2","take_3"):
        selected=[r for r in rows if r["choice"]==choice]
        assert sum(float(r["exact_probability"]) for r in selected)==pytest.approx(1)
        assert sum(float(r["simulated_probability"]) for r in selected)==pytest.approx(1)
        assert any(int(r["margin_points"])==0 for r in selected)


def test_full_report_can_reconstruct_inputs_and_exact_results():
    values=results()
    report=json.loads(analysis_report(DEMO,*values,sensitivity(DEMO.state,DEMO.home,DEMO.away)))
    restored=Scenario.from_json(json.dumps(report["scenario"]))
    assert restored==DEMO
    assert report["probability_unit"]=="fraction"
    assert report["choices"]["take_2"]["exact"]["win"]==values[0].win
    assert report["choices"]["take_3"]["monte_carlo"]["seed"]==42


def test_validation_export_quotes_messages_and_keeps_physical_line_numbers():
    from clutchlab.data import CsvIssue
    from clutchlab.reports import validation_errors_csv
    rows=list(csv.DictReader(io.StringIO(validation_errors_csv([CsvIssue(3,"Wrong team, shot or value.")]))))
    assert rows==[{"csv_line":"3","problem":"Wrong team, shot or value."}]
