"""What the guides say about the standard, checked against its schema."""

import json
import re
import textwrap
from pathlib import Path

import jsonschema
import pytest
import yaml

SKILLS = Path(__file__).parents[1] / "skills"
SKILL = SKILLS / "odcs-data-contracts"
# An unchanged copy of schema/odcs-json-schema-v3.2.0.json from the commit in .github/odcs-reviewed
SCHEMA = json.loads(Path(__file__).with_name("odcs-json-schema-v3.2.0.json").read_text())
GUIDES = [p for p in sorted(SKILLS.rglob("*.md")) if "odcs-docs" not in p.parts]
SNIPPETS = [
    pytest.param(text, id=f"{guide.stem}-{n}")
    for guide in GUIDES
    for n, text in enumerate(re.findall(r"```yaml\n(.*?)```", guide.read_text(), re.S), 1)
]


def test_the_required_top_level_fields_are_the_schemas():
    guide = (SKILL / "references" / "schema.md").read_text()
    said = re.search(r"Required at the top level: (.*?)\. ", guide).group(1)
    assert set(re.findall(r"`(\w+)`", said)) == set(SCHEMA["required"])


def test_the_lint_notes_are_for_the_pinned_cli():
    pyproject, notes = SKILLS.parent / "pyproject.toml", SKILL / "references" / "lint.md"
    pinned = re.search(r"datacontract-cli==([\d.]+\d)", pyproject.read_text()).group(1)
    checked = re.search(r"against version ([\d.]+\d)", notes.read_text()).group(1)
    assert checked == pinned


@pytest.mark.parametrize("snippet", SNIPPETS)
def test_the_yaml_in_the_guides_is_valid(snippet):
    part = yaml.safe_load(textwrap.dedent(snippet))
    if isinstance(part, list):
        part = {"schema": [{"name": "t", "properties": part}]}
    elif "quality" in part:
        part = {"schema": [{"name": "t", **part}]}
    whole = {"apiVersion": "v3.2.0", "kind": "DataContract", "id": "x", "version": "1.0.0", **part}
    validator = jsonschema.Draft201909Validator(SCHEMA)
    assert [e.message for e in validator.iter_errors(whole)] == []


def anchors(page):
    return {
        re.sub(r"[^\w\- ]", "", heading.lower()).strip().replace(" ", "-")
        for heading in re.findall(r"(?m)^#+ (.*)$", page.read_text())
    }


@pytest.mark.parametrize("guide", GUIDES, ids=lambda p: str(p.relative_to(SKILLS)))
def test_the_links_in_the_guides_work(guide):
    for target in re.findall(r"\]\((?!https?:)([^)\s]+)\)", guide.read_text()):
        path, _, anchor = target.partition("#")
        page = (guide.parent / path).resolve() if path else guide
        assert page.exists(), target
        assert not anchor or anchor in anchors(page), target
