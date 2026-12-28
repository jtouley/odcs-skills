"""Offline tests for the validator's schema lookup and error reporting."""

import importlib.util
import io
import json
import os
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


EXAMPLE = Path(__file__).parents[1] / "examples" / "sales" / "sales.odcs.yaml"
PACKAGED = SCRIPT.parents[1] / "assets" / f"packaged-{NAME}"


def run(*args, cwd, env=None):
    out = subprocess.run(
        [sys.executable, str(SCRIPT), "--json", *map(str, args)],
        capture_output=True,
        text=True,
        cwd=cwd,
        env={**os.environ, **(env or {})},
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
    assert vc.find_schema("v3.2.0", starts) == mine / "contracts" / "schemas" / NAME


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


def offline(cache):
    """No network, as in an agent's sandbox: every download goes to a proxy that isn't there."""
    dead = "http://127.0.0.1:9"
    return {
        "https_proxy": dead,
        "HTTPS_PROXY": dead,
        "no_proxy": "",
        "NO_PROXY": "",
        "XDG_CACHE_HOME": str(cache),
    }


def example_in(folder):
    contract = folder / "sales.odcs.yaml"
    contract.write_text(EXAMPLE.read_text())
    return contract


def test_offline_with_an_unwritable_cache_it_uses_the_packaged_schema(tmp_path):
    (tmp_path / "file").write_text("")  # a cache folder under a file can't be created, even by root
    status, report = run(example_in(tmp_path), cwd=tmp_path, env=offline(tmp_path / "file" / "cache"))
    assert status == 0
    assert report[0]["valid"]
    assert Path(report[0]["schema"]) == PACKAGED


def test_a_download_is_used_when_the_cache_cannot_be_written(tmp_path, monkeypatch):
    (tmp_path / "file").write_text("")
    monkeypatch.setattr(vc, "CACHE", tmp_path / "file" / "cache")
    monkeypatch.setattr(vc.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b"{}"))
    source, data = vc.fetch_schema("v3.2.0", "main")
    assert (str(source).startswith("https://"), data) == (True, b"{}")


def test_a_download_is_cached_and_used_again(tmp_path, monkeypatch):
    monkeypatch.setattr(vc, "CACHE", tmp_path)
    monkeypatch.setattr(vc.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b"{}"))
    vc.fetch_schema("v3.2.0", "main")
    assert vc.fetch_schema("v3.2.0", "main") == (tmp_path / "main" / NAME, b"{}")
    assert [p.name for p in (tmp_path / "main").iterdir()] == [NAME]


def test_offline_the_packaged_schema_does_not_stand_in_for_another_ref_or_version(tmp_path):
    contract, env = example_in(tmp_path), offline(tmp_path / "cache")
    assert run("--ref", "dev", contract, cwd=tmp_path, env=env)[0] == 2
    contract.write_text(contract.read_text().replace("apiVersion: v3.2.0", "apiVersion: v3.1.0"))
    assert run(contract, cwd=tmp_path, env=env)[0] == 2


def test_the_packaged_schema_is_not_taken_for_the_projects_own(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / PACKAGED.name).write_text("{}")
    assert vc.find_schema("v3.2.0", [tmp_path]) is None


def test_an_unexpected_error_does_not_say_the_contract_is_invalid(tmp_path):
    assert run("--schema", tmp_path / "nope.json", example_in(tmp_path), cwd=tmp_path) == (2, None)


def test_a_bare_enum_or_synonym_is_told_how_to_be_written(tmp_path):
    contract = tmp_path / "x.odcs.yaml"
    contract.write_text(
        "apiVersion: v3.2.0\nkind: DataContract\nid: x\nversion: 1.0.0\nstatus: draft\n"
        "schema:\n- name: t\n  properties:\n  - name: s\n    logicalType: string\n"
        "    enum: [paid]\n    synonyms: [state]\n"
    )
    status, report = run("--schema", PACKAGED, contract, cwd=tmp_path)
    assert status == 1
    assert [e["message"] for e in report[0]["errors"]] == [
        """'paid' is not of type 'object': each `enum` entry is an object, so write `{"value": "paid"}`""",
        """'state' is not of type 'object': each `synonyms` entry is an object, so write `{"synonym": "state"}`""",
    ]


def test_offline_a_missing_or_mistyped_version_is_explained(tmp_path):
    contract, env = example_in(tmp_path), offline(tmp_path / "cache")
    text = contract.read_text()
    contract.write_text(text.replace("apiVersion: v3.2.0", "apiVersion: 3.2.0"))
    status, report = run(contract, cwd=tmp_path, env=env)
    assert (status, report[0]["errors"][0]["path"]) == (1, "$.apiVersion")
    contract.write_text(text.replace("apiVersion: v3.2.0", ""))
    status, report = run(contract, cwd=tmp_path, env=env)
    assert (status, report[0]["errors"][0]["message"]) == (1, "'apiVersion' is a required property")


def test_a_contract_that_cannot_be_checked_does_not_hide_the_others(tmp_path):
    (tmp_path / NAME).write_text(json.dumps(SCHEMA))
    (tmp_path / "bad.odcs.yaml").write_text("apiVersion: v3.2.0\n")
    (tmp_path / "good.odcs.yaml").write_text("apiVersion: v3.2.0\nid: a\n")
    (tmp_path / "old.odcs.yaml").write_text("apiVersion: v3.1.0\nid: a\n")
    (tmp_path / "broken.odcs.yaml").write_text("a: [\n")
    files = ["nope.odcs.yaml", "broken.odcs.yaml", "old.odcs.yaml", "bad.odcs.yaml", "good.odcs.yaml"]
    status, report = run(*files, cwd=tmp_path, env=offline(tmp_path / "cache"))
    assert status == 2
    assert [r["valid"] for r in report] == [None, None, None, False, True]


def test_each_version_is_fetched_once(tmp_path, monkeypatch, capsys):
    calls = []

    def unreachable(url, timeout):
        calls.append(url)
        raise OSError("no network")

    monkeypatch.setattr(vc, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(vc.urllib.request, "urlopen", unreachable)
    monkeypatch.chdir(tmp_path)
    old = tmp_path / "old.odcs.yaml"
    old.write_text("apiVersion: v3.1.0\n")
    contract = str(example_in(tmp_path))
    assert vc.main([contract, contract, str(old), str(old)]) == 2
    assert len(calls) == 2
    assert capsys.readouterr().err.count("using the copy packaged") == 1


def test_a_page_that_is_not_a_schema_is_not_cached(tmp_path, monkeypatch):
    monkeypatch.setattr(vc, "CACHE", tmp_path)
    monkeypatch.setattr(vc.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b"<html>Sign in</html>"))
    assert vc.fetch_schema("v3.2.0", "main")[0] == PACKAGED
    assert not list(tmp_path.iterdir())


def test_without_its_libraries_it_does_not_say_the_contract_is_invalid(tmp_path):
    out = subprocess.run([sys.executable, "-S", str(SCRIPT), str(EXAMPLE)], capture_output=True, text=True)
    assert (out.returncode, "pip install" in out.stderr) == (2, True)


def test_a_relative_cache_folder_is_left_alone(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # "~/.cache" stays relative when there is no home folder
    vc.save(Path("~/.cache/odcs-schemas/main") / NAME, b"{}")
    assert not list(tmp_path.iterdir())


def test_an_unquoted_no_is_not_turned_into_false(tmp_path):
    contract = example_in(tmp_path)
    contract.write_text(
        "apiVersion: v3.2.0\nkind: DataContract\nid: x\nversion: 1.0.0\nstatus: draft\n"
        "schema:\n- name: t\n  properties:\n  - name: country\n    logicalType: string\n    enum: [NO]\n"
    )
    message = run("--schema", PACKAGED, contract, cwd=tmp_path)[1][0]["errors"][0]["message"]
    assert "quote it" in message
    assert "false}" not in message
