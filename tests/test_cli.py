import json
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def test_cli_demo_report_and_seed_override():
    result=subprocess.run([sys.executable,"-m","clutchlab","--trials","1000","--seed","7"],cwd=ROOT,capture_output=True,text=True)
    assert result.returncode==0,result.stderr
    report=json.loads(result.stdout)
    assert report["choices"]["take_3"]["exact"]["win"]>report["choices"]["take_2"]["exact"]["win"]
    assert report["scenario"]["seed"]==7


def test_cli_reports_bad_inputs_without_traceback(tmp_path):
    bad=tmp_path/"bad.json"
    bad.write_text("{}")
    result=subprocess.run([sys.executable,"-m","clutchlab","--scenario",str(bad)],cwd=ROOT,capture_output=True,text=True)
    assert result.returncode==2
    assert "Invalid scenario" in result.stderr
    assert "Traceback" not in result.stderr
