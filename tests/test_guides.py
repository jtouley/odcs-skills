"""What the guides say about the standard, checked against its schema."""

import json
import re
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest
import yaml

SKILLS = Path(__file__).parents[1] / "skills"
SKILL = SKILLS / "odcs-data-contracts"
SCHEMA_FILE = SKILL / "assets" / "packaged-odcs-json-schema-v3.2.0.json"
SCHEMA = json.loads(SCHEMA_FILE.read_text())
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


@pytest.mark.parametrize("snippet", SNIPPETS)
def test_the_yaml_in_the_guides_is_valid(tmp_path, snippet):
    part = yaml.safe_load(textwrap.dedent(snippet))
    if isinstance(part, list):
        part = {"schema": [{"name": "t", "properties": part}]}
    elif "quality" in part:
        part = {"schema": [{"name": "t", **part}]}
    whole = {"apiVersion": "v3.2.0", "kind": "DataContract", "id": "x", "version": "1.0.0", **part}
    contract = tmp_path / "x.odcs.yaml"
    contract.write_text(yaml.safe_dump(whole))
    command = [sys.executable, SKILL / "scripts" / "validate_contract.py", "--schema", SCHEMA_FILE, contract]
    out = subprocess.run([str(c) for c in command], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr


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
