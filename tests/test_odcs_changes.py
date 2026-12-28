"""The weekly check for changes to the standard."""

import importlib.util
import re
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / ".github" / "odcs_changes.py"
spec = importlib.util.spec_from_file_location("odcs_changes", SCRIPT)
changes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(changes)


@pytest.fixture
def odcs(tmp_path):
    """A stand-in for the standard. Call it with files to commit them; it returns the commit."""

    def git(*args):
        who = ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false"]
        command = ["git", "-C", str(tmp_path), *who, *args]
        return subprocess.run(command, check=True, capture_output=True, text=True).stdout.strip()

    def commit(message="change", **files):
        for name, text in files.items():
            path = (
                tmp_path
                / {
                    "doc": "docs/schema.md",
                    "readme": "README.md",
                    "example": "docs/examples/README.md",
                    "contract": "docs/examples/sla/a.odcs.yaml",
                }[name]
            )
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        git("add", "-A")
        git("commit", "-qm", message)
        return git("rev-parse", "HEAD")

    git("init", "-q")
    commit.path = tmp_path
    return commit


def test_nothing_is_reported_when_main_has_not_moved(odcs):
    assert changes.report(odcs.path, odcs(doc="status is required\n")) == ""


def test_a_change_the_skills_do_not_depend_on_is_not_reported(odcs):
    reviewed = odcs(doc="status is required\n", readme="a\n", example="a\n")
    odcs(readme="b\n", example="b\n")
    assert changes.report(odcs.path, reviewed) == ""


def test_a_docs_change_is_reported_with_its_diff_and_the_new_commit(odcs):
    reviewed = odcs(doc="status is required\n")
    head = odcs("Make status optional", doc="status is optional\n")
    body = changes.report(odcs.path, reviewed)
    for text in ("-status is required", "+status is optional", "Make status optional", f"Put `{head}` in"):
        assert text in body


def test_a_change_to_an_example_contract_is_reported(odcs):
    reviewed = odcs(doc="a\n", contract="a: 1\n")
    odcs(contract="a: 2\n")
    assert "+a: 2" in changes.report(odcs.path, reviewed)


def test_text_from_the_standard_stays_inside_its_code_block(odcs):
    reviewed = odcs(doc="a\n")
    odcs("Thanks @someone ``` @everyone", doc="```yaml\na: 1\n```\n@someone\n````\n")
    outside = re.sub(r"(?ms)^(`{3,})[a-z]*\n.*?^\1$", "", changes.report(odcs.path, reviewed))
    assert "@" not in outside


def test_a_long_diff_fits_in_an_issue(odcs):
    reviewed = odcs(doc="a\n")
    odcs(doc="a long line of text\n" * 10_000)
    body = changes.report(odcs.path, reviewed)
    assert len(body) < 65_536
    assert "only the start is here" in body


def test_many_changed_files_fit_in_an_issue(odcs):
    reviewed = odcs(doc="a\n")
    for n in range(900):
        (odcs.path / "docs" / f"{n:03}-{'long-name-' * 9}.md").write_text("a long line of text\n" * 10)
    body = changes.report(odcs.path, (odcs(doc="b\n"), reviewed)[1])
    assert len(body) < 65_536


def test_a_reviewed_commit_that_is_gone_is_an_error(odcs):
    odcs(doc="a\n")
    with pytest.raises(subprocess.CalledProcessError):
        changes.report(odcs.path, "0" * 40)


def test_it_lists_the_guide_lines_that_point_to_a_changed_page(odcs):
    reviewed = odcs(doc="a\n")
    odcs(doc="b\n")
    assert "odcs-data-contracts/references/schema.md:" in changes.report(odcs.path, reviewed)


def test_the_copied_docs_are_not_listed_as_guides(tmp_path):
    (tmp_path / "s" / "odcs-docs").mkdir(parents=True)
    (tmp_path / "s" / "odcs-docs" / "team.md").write_text("see odcs-docs/schema.md")
    (tmp_path / "s" / "SKILL.md").write_text("intro\n[docs](references/odcs-docs/schema.md)\n")
    assert changes.citing("schema.md", tmp_path) == ["  s/SKILL.md:2: [docs](references/odcs-docs/schema.md)"]
