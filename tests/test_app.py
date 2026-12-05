from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


def make_app():
    return AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()


def test_default_demo_renders_exact_result_and_charts():
    app = make_app()
    assert not app.exception
    assert app.title[0].value == "ClutchLab"
    assert len(app.get("plotly_chart")) == 3
    assert len(app.metric) == 6
    assert app.number_input(key="seconds").value == 84
    assert app.number_input(key="trials").value == 20_000
    assert [t.label for t in app.tabs] == ["Decision lab", "Your data", "Model & assumptions"]


def test_setting_change_zero_clock_and_reset():
    app = make_app()
    initial = app.metric[0].value
    app.number_input(key="seconds").set_value(0).run()
    assert not app.exception
    assert app.metric[0].value == "0.00%"
    assert app.metric[2].value == "100.00%"
    assert any("No home possession" in x.value for x in app.info)
    next(b for b in app.button if b.label == "Reset to demo").click().run()
    assert not app.exception
    assert app.metric[0].value == initial
    assert app.number_input(key="seconds").value == 84


def test_opponent_possession_and_simulation_controls():
    app = make_app()
    app.selectbox(key="possession").select("away").run()
    assert not app.exception
    assert any("AWAY · OPPONENT" in x.value for x in app.markdown)
    app.number_input(key="seed").set_value(123).run()
    assert not app.exception
    assert any("seed 123" in x.value for x in app.caption)


def test_csv_preview_apply_and_reset_flow():
    app = make_app()
    initial = app.metric[0].value
    app.radio(key="data_source").set_value("Synthetic example").run()
    assert not app.exception
    assert any("Validated 120" in x.value for x in app.success)
    assert len(app.dataframe) == 2
    next(b for b in app.button if b.label == "Apply CSV estimates to model").click().run()
    assert not app.exception
    assert app.number_input(key="home_two").value == pytest.approx(22/38*100)
    assert app.number_input(key="home_three").value == pytest.approx(10/26*100)
    assert app.metric[0].value != initial
    assert "applied_provenance" in app.session_state
    next(b for b in app.button if b.label == "Reset to demo").click().run()
    assert not app.exception
    assert app.radio(key="data_source").value == "Upload CSV"
    assert app.number_input(key="home_two").value == pytest.approx(55)


def test_the_ui_can_prefer_two_or_label_a_near_tie():
    app = make_app()
    app.number_input(key="seconds").set_value(12)
    app.number_input(key="home_score").set_value(75)
    app.number_input(key="home_two").set_value(90.0)
    app.number_input(key="home_three").set_value(0.0).run()
    assert not app.exception
    assert any('<strong>Take a 2</strong>' in x.value for x in app.markdown)
    app.number_input(key="home_two").set_value(50.0)
    app.number_input(key="home_three").set_value(50.01).run()
    assert not app.exception
    assert any("Very close decision" in x.value for x in app.markdown)


@pytest.mark.parametrize("content,valid", [
    (b"", False),
    (b"team,shot_type,made,possession_seconds\nwrong,3,1,nan\n", False),
    (b"team,shot_type,made,possession_seconds\n" + b"home,2,1,10\n" * 5, True),
])
def test_uploaded_bytes_validation_and_missing_category_fallback(monkeypatch, content, valid):
    # AppTest does not expose a native uploader setter. Inject only its byte stream;
    # the app's real parser, preview, apply callback and model all still run.
    from io import BytesIO
    import streamlit as st
    monkeypatch.setattr(st, "file_uploader", lambda *args, **kwargs: BytesIO(content))
    app = make_app()
    assert not app.exception
    if not valid:
        assert any("CSV rejected" in x.value for x in app.error)
        assert app.dataframe[0].value["CSV line"].tolist() == [1 if not content else 2]
        assert app.number_input(key="home_two").value == pytest.approx(55)
        assert not any(b.label == "Apply CSV estimates to model" for b in app.button)
    else:
        next(b for b in app.button if b.label == "Apply CSV estimates to model").click().run()
        assert not app.exception
        assert app.number_input(key="home_two").value == pytest.approx(6/7*100)
        assert app.number_input(key="home_three").value == 36
        assert app.number_input(key="away_two").value == 52
