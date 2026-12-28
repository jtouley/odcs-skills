"""What the guides say about the standard, checked against its schema."""

import json
import re
from pathlib import Path

SKILL = Path(__file__).parents[1] / "skills" / "odcs-data-contracts"
SCHEMA = json.loads((SKILL / "assets" / "packaged-odcs-json-schema-v3.2.0.json").read_text())


def test_the_required_top_level_fields_are_the_schemas():
    guide = (SKILL / "references" / "authoring.md").read_text()
    said = re.search(r"Required at the top level: (.*?)\. ", guide).group(1)
    assert set(re.findall(r"`(\w+)`", said)) == set(SCHEMA["required"])
