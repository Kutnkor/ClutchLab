from pathlib import Path

import pytest

from clutchlab.data import CsvValidationError, derive_policies, parse_csv, shot_summary
from clutchlab.engine import TeamPolicy

HEADER = "team,shot_type,made,possession_seconds\n"
ROOT = Path(__file__).resolve().parents[1]


def test_synthetic_csv_valid_and_all_categories_present():
    records = parse_csv((ROOT / "data/synthetic_shots.csv").read_bytes())
    assert len(records) == 120
    summary = shot_summary(records)
    assert [r["Attempts"] for r in summary] == [36, 24, 36, 24]
    assert [r["Makes"] for r in summary] == [21, 9, 19, 8]
    assert all(r["Use for accuracy"] for r in summary)


@pytest.mark.parametrize("row", ["other,2,1,12", "home,4,0,12", "home,2,2,12", "home,2,1,0",
                                "home,2,1,-1", "home,2,1,nan", "home,2,1,inf", "home,2,1,no", "home,2,1,1e308",
                                "home,2,1", "home,2,1,12,extra"])
def test_bad_values_report_physical_csv_line(row):
    with pytest.raises(CsvValidationError) as info:
        parse_csv(HEADER + "home,2,1,10\n" + row + "\n")
    assert info.value.issues[0].line == 3


def test_all_bad_rows_reported_no_partial_acceptance():
    with pytest.raises(CsvValidationError) as info:
        parse_csv(HEADER + "home,2,1,12\nwrong,4,2,nan\naway,3,1,-1\n")
    assert [i.line for i in info.value.issues] == [3, 4]
    assert "team" in info.value.issues[0].message


@pytest.mark.parametrize("content", ["", "a,b,c,d\nhome,2,1,12", HEADER,
                                     "team,shot_type,made,made\nhome,2,1,1",
                                     HEADER + 'home,2,1,"unterminated'])
def test_empty_missing_duplicate_and_malformed_csv(content):
    with pytest.raises(CsvValidationError):
        parse_csv(content)


def test_utf8_bom_and_reordered_schema_and_fractional_duration():
    records = parse_csv(b'\xef\xbb\xbfmade,team,possession_seconds,shot_type\n1,home,12.5,2\n')
    assert records[0].possession_seconds == 12.5


def test_missing_categories_keep_current_settings_and_posterior_is_labelled():
    home, away = TeamPolicy(0.6, 0.35, 0.4, 12), TeamPolicy(0.5, 0.3, 0.5, 15)
    records = parse_csv(HEADER + "home,2,1,8.5\n" * 5)
    policies, sources = derive_policies(records, home, away)
    assert policies["home"] == TeamPolicy(6/7, 0.35, 0, 9)
    assert policies["away"] == away
    assert any(r["Setting"] == "3P accuracy" and "kept" in r["Source"] for r in sources)
    missing = shot_summary(records)[1]
    assert missing["Attempts"] == 0
    assert missing["Posterior mean (%)"] == 50
    assert missing["90% posterior low (%)"] == pytest.approx(5)
    assert missing["90% posterior high (%)"] == pytest.approx(95)
    assert not missing["Use for accuracy"]


def test_sparse_category_keeps_accuracy_but_team_mix_can_apply():
    current = TeamPolicy(0.5, 0.3, 0.4, 12)
    records = parse_csv(HEADER + "home,2,1,10\n"*3 + "home,3,0,20\n"*2)
    policies, _ = derive_policies(records, current, current)
    assert policies["home"] == TeamPolicy(0.5, 0.3, 0.4, 10)


def test_posterior_interval_narrows_with_more_observations():
    small = shot_summary(parse_csv(HEADER + "home,2,1,10\nhome,2,0,10\n"))[0]
    large = shot_summary(parse_csv(HEADER + ("home,2,1,10\nhome,2,0,10\n" * 100)))[0]
    width = lambda row: row["90% posterior high (%)"] - row["90% posterior low (%)"]
    assert width(large) < width(small)
    assert small["Posterior mean (%)"] == large["Posterior mean (%)"] == 50


@pytest.mark.parametrize("as_bytes",[False,True])
def test_byte_limit_applies_outside_the_ui(monkeypatch,as_bytes):
    from clutchlab import data
    payload=HEADER+"home,2,1,10\n"
    monkeypatch.setattr(data,"MAX_UPLOAD_BYTES",len(payload.encode()))
    assert len(parse_csv(payload.encode() if as_bytes else payload))==1
    oversized=payload+"\n"
    with pytest.raises(CsvValidationError,match="5 MB"):
        parse_csv(oversized.encode() if as_bytes else oversized)


def test_row_limit_rejects_whole_file_at_the_first_excess_line():
    with pytest.raises(CsvValidationError) as info:
        parse_csv(HEADER+"home,2,1,10\n"*50_001)
    assert info.value.issues[0].line==50_002


@pytest.mark.parametrize("separator",[";","\t"])
def test_wrong_separator_has_an_actionable_message(separator):
    with pytest.raises(CsvValidationError,match="Use commas"):
        parse_csv(HEADER.replace(",",separator))


def test_nul_byte_has_line_number_and_encoding_guidance():
    with pytest.raises(CsvValidationError) as info:
        parse_csv(HEADER+"home,2,1,10\x00\n")
    assert info.value.issues[0].line==2
    assert "UTF-8" in str(info.value)


def test_duration_audit_shows_raw_median_range_and_missing_team():
    from clutchlab.data import duration_audit
    records=parse_csv(HEADER+"home,2,1,8.5\nhome,3,0,20\n")
    home,away=duration_audit(records)
    assert home=={"Team":"home","Possessions":2,"Minimum (s)":8.5,"Median (s)":14.25,"Maximum (s)":20}
    assert away["Possessions"]==0
    assert away["Median (s)"] is None
