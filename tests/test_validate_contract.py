"""Offline tests for the validator's schema lookup and error reporting."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "skills" / "odcs-data-contracts" / "scripts" / "validate_contract.py"
spec = importlib.util.spec_from_file_location("validate_contract", SCRIPT)
vc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vc)

SCHEMA = {
    "$schema": "https://json-schema.org/draft/2019-09/schema",
    "type": "object",
    "properties": {"apiVersion": {"enum": ["v3.2.0"]}, "id": {"type": "string"}},
    "required": ["apiVersion", "id"],
    "unevaluatedProperties": False,
}
NAME = "odcs-json-schema-v3.2.0.json"


def run(*args, cwd):
    out = subprocess.run(
        [sys.executable, str(SCRIPT), "--json", *map(str, args)], capture_output=True, text=True, cwd=cwd
    )
    return out.returncode, json.loads(out.stdout) if out.stdout else None


def test_search_stops_at_the_repository_root(tmp_path):
    repo = tmp_path / "home" / "repo"
    (repo / ".git").mkdir(parents=True)
    (repo / "contracts").mkdir()
    assert vc.project_folders(repo / "contracts") == [repo / "contracts", repo]


def test_outside_a_repository_only_the_folder_is_searched(tmp_path):
    folder = tmp_path / "a" / "b"
    folder.mkdir(parents=True)
    assert vc.project_folders(folder) == [folder]


def test_a_vendored_schema_in_the_repository_is_found_and_a_neighbours_is_not(tmp_path):
    mine, other = tmp_path / "mine", tmp_path / "other"
    for repo in (mine, other):
        (repo / ".git").mkdir(parents=True)
        (repo / "contracts" / "schemas").mkdir(parents=True)
    (other / "contracts" / "schemas" / NAME).write_text(json.dumps(SCHEMA))
    starts = [mine / "contracts"]
    assert not [f for s in starts for f in vc.project_folders(s) if list(f.glob("*/*/" + NAME))]
    (mine / "contracts" / "schemas" / NAME).write_text(json.dumps(SCHEMA))
    assert vc.find_schema("v3.2.0", starts, "main") == mine / "contracts" / "schemas" / NAME


def test_reports_the_cause_and_the_exit_status(tmp_path):
    (tmp_path / NAME).write_text(json.dumps(SCHEMA))
    good, bad = tmp_path / "good.odcs.yaml", tmp_path / "bad.odcs.yaml"
    good.write_text("apiVersion: v3.2.0\nid: a\n")
    bad.write_text("apiVersion: v3.2.0\nid: a\ncolumns: []\n")
    assert run(good, cwd=tmp_path)[0] == 0
    status, report = run(good, bad, cwd=tmp_path)
    assert status == 1
    assert [r["valid"] for r in report] == [True, False]
    assert report[1]["errors"] == [
        {
            "path": "$.columns",
            "message": "`columns` is not an ODCS field here: use `properties` under a schema object.",
        }
    ]


def test_a_missing_file_is_a_usage_error(tmp_path):
    assert run(tmp_path / "nope.odcs.yaml", cwd=tmp_path)[0] == 2
