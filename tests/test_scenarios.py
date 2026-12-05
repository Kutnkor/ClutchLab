import json
from dataclasses import replace
import pytest
from clutchlab.scenarios import DEMO_SCENARIO, Scenario, from_controls


def test_scenario_roundtrip_keeps_all_team_and_simulation_inputs():
    example = replace(DEMO_SCENARIO, possession="away", seed=123, seconds=2)
    assert Scenario.from_json(example.to_json()) == example
    assert from_controls(example.controls()) == example
    assert example.state.margin == -4


@pytest.mark.parametrize("content", [b"bad", b"[]", b"{}", b'{"schema_version":2}',
                                      b'{"schema_version":1,"schema_version":1}', b"\xff", b" "*64001])
def test_invalid_scenario_is_rejected(content):
    with pytest.raises(ValueError, match="Invalid scenario"):
        Scenario.from_json(content)


@pytest.mark.parametrize("field,value", [("seconds",601),("home_score",True),("trials",1),("seed",-1),("possession","unknown")])
def test_import_does_not_bypass_ui_ranges(field,value):
    payload=DEMO_SCENARIO.to_dict()
    payload[field]=value
    with pytest.raises(ValueError):
        Scenario.from_json(json.dumps(payload))


def test_next_three_override_survives_json_and_control_roundtrips():
    scenario=replace(DEMO_SCENARIO,forced_three_pct=.8)
    assert Scenario.from_json(scenario.to_json())==scenario
    assert from_controls(scenario.controls())==scenario
    assert scenario.home.three_pct==.36


def test_boolean_version_does_not_masquerade_as_schema_one():
    payload=DEMO_SCENARIO.to_dict()
    payload["schema_version"]=True
    with pytest.raises(ValueError,match="schema_version"):
        Scenario.from_json(json.dumps(payload))
