from dataclasses import replace
from io import BytesIO
from pathlib import Path
import streamlit as st
from streamlit.testing.v1 import AppTest
from clutchlab.scenarios import DEMO_SCENARIO


def test_restore_scenario_is_explicit_and_updates_results(monkeypatch):
    payload=replace(DEMO_SCENARIO, home_score=90, away_score=70, seconds=0).to_json().encode()
    monkeypatch.setattr(st,"file_uploader",lambda label,**kwargs: BytesIO(payload) if "scenario" in label else None)
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py")).run()
    assert not app.exception
    assert app.number_input(key="home_score").value==72
    next(b for b in app.button if b.label=="Load scenario").click().run()
    assert not app.exception
    assert app.number_input(key="home_score").value==90
    assert app.metric[0].value=="100.00%"


def test_practice_scenario_loads_only_on_button():
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py")).run()
    app.selectbox(key="preset_choice").select("One shot · down one").run()
    assert app.number_input(key="seconds").value==84
    next(b for b in app.button if b.label=="Load practice scenario").click().run()
    assert not app.exception
    assert app.number_input(key="seconds").value==12
    assert app.metric[0].value=="55.00%"
    assert app.metric[3].value=="36.00%"


def test_next_three_override_changes_the_forced_shot_only():
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py")).run()
    app.number_input(key="seconds").set_value(12)
    app.number_input(key="home_score").set_value(75)
    app.checkbox(key="override_next_three").check().run()
    app.number_input(key="next_three_accuracy").set_value(100.0).run()
    assert not app.exception
    assert app.metric[3].value=="100.00%"
    assert app.number_input(key="home_three").value==36


def test_swap_policies_keeps_the_match_situation():
    import pytest
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py")).run()
    next(b for b in app.button if b.label=="Swap team policies").click().run()
    assert not app.exception
    assert app.number_input(key="home_two").value==52
    assert app.number_input(key="away_two").value==pytest.approx(55)
    assert app.number_input(key="home_duration").value==14
    assert app.number_input(key="home_score").value==72
    assert app.selectbox(key="possession").value=="home"
