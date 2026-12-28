# Copyright 2026 Jason Touleyrou
# SPDX-License-Identifier: Apache-2.0
"""Print an issue body if ODCS changed since the commit in .github/odcs-reviewed, else nothing.

    python .github/odcs_changes.py /path/to/open-data-contract-standard

Only what the skills are written from counts: the docs, the changelog and the schema. The checkout needs
its history back to the reviewed commit, and its HEAD is what gets compared. .github/workflows/odcs-changes.yml runs this.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

REVIEWED = Path(__file__).with_name("odcs-reviewed")
PATHS = ["docs/*.md", "docs/*.yaml", "CHANGELOG.md", "schema/odcs-json-schema-v3.2.0.json"]
COMPARE = "https://github.com/bitol-io/open-data-contract-standard/compare/{}...{}"
LIMIT = 50_000  # GitHub refuses an issue body over 65,536 characters


def fenced(text: str, language: str = "") -> str:
    """A code block that `text` can't end early. In one, GitHub doesn't notify the people it mentions."""
    fence = "`" * max(3, 1 + max(map(len, re.findall("`+", text)), default=0))
    return f"{fence}{language}\n{text}\n{fence}"


def report(repo: Path, reviewed: str) -> str:
    def git(*args: str) -> str:
        command = ["git", "-C", str(repo), *args]
        return subprocess.run(command, check=True, stdout=subprocess.PIPE, text=True).stdout.rstrip("\n")

    head = git("rev-parse", "HEAD")
    diff = git("diff", "--no-color", "--no-ext-diff", reviewed, head, "--", *PATHS)
    if not diff:
        return ""
    cut = ""
    if len(diff) > LIMIT:
        diff = diff[:LIMIT].rsplit("\n", 1)[0]
        cut = f"The diff is too long for an issue, so only the start is here. {COMPARE.format(reviewed, head)}\n\n"
    files = "\n".join(git("diff", "--stat=100", reviewed, head, "--", *PATHS).splitlines()[-50:])
    commits = git("log", "--no-merges", "--format=%h %cs %s", f"{reviewed}..{head}", "--", *PATHS)
    return f"""\
The standard's `main` branch changed in the docs, changelog or schema since the skills were last reviewed against it.

- [ ] Read the diff and correct whatever it makes wrong in `skills/`.
- [ ] If the schema changed, copy it over the packaged one and update `skills/odcs-data-contracts/assets/SOURCE.md`.
- [ ] Put `{head}` in `.github/odcs-reviewed`. Until then, this issue is updated every week, or opened again.

[Compare on GitHub]({COMPARE.format(reviewed, head)})

## Files

{fenced(files)}

## Commits

{fenced(commits[:5000])}

## Diff

{cut}{fenced(diff, "diff")}
"""


if __name__ == "__main__":
    sys.stdout.write(report(Path(sys.argv[1]), REVIEWED.read_text().strip()))
