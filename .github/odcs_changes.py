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
SKILLS = Path(__file__).parents[1] / "skills"
PAGES = ":(glob)docs/*.md"  # the pages the skills copy, and none from the folders below. The YAML examples are in those.
PATHS = [PAGES, "docs/*.yaml", "CHANGELOG.md", "schema/odcs-json-schema-v3.2.0.json"]
COMPARE = "https://github.com/bitol-io/open-data-contract-standard/compare/{}...{}"
LIMIT = 45_000  # GitHub refuses an issue body over 65,536 characters


def fenced(text: str, language: str = "") -> str:
    """A code block that `text` can't end early. In one, GitHub doesn't notify the people it mentions."""
    fence = "`" * max(3, 1 + max(map(len, re.findall("`+", text)), default=0))
    return f"{fence}{language}\n{text}\n{fence}"


def citing(page: str, skills: Path = SKILLS) -> list[str]:
    """The lines in the skills that point to a docs page, so whoever reviews a change knows where to look."""
    lines = []
    for guide in sorted(skills.rglob("*.md")):
        if "odcs-docs" in guide.relative_to(skills).parts:
            continue
        for n, line in enumerate(guide.read_text(encoding="utf-8").splitlines(), 1):
            if f"odcs-docs/{page}" in line:
                lines.append(f"  {guide.relative_to(skills)}:{n}: {line.strip()[:110]}")
    return lines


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
    pages = [Path(p) for p in git("diff", "--name-only", reviewed, head, "--", PAGES).splitlines()]
    cited = "\n".join("\n".join([p.name, *(citing(p.name) or ["  (no guide points to it)"])]) for p in pages)
    files = "\n".join(git("diff", "--stat=100", reviewed, head, "--", *PATHS).splitlines()[-50:])
    commits = git("log", "--no-merges", "--format=%h %cs %s", f"{reviewed}..{head}", "--", *PATHS)
    return f"""\
The standard's `main` branch changed in the docs, changelog or schema since the skills were last reviewed against it.

- [ ] Read the diff and correct whatever it makes wrong in `skills/`, starting with the lines listed below.
- [ ] Copy the changed docs pages over the ones in `skills/` and the schema over the one in `tests/`, as they are, and \
put the new commit in `skills/odcs-data-contracts/references/SOURCE.md`. CI fails until every copy matches the commit in the next step.
- [ ] Put `{head}` in `.github/odcs-reviewed`. Until then, this issue is updated every week, or opened again.

[Compare on GitHub]({COMPARE.format(reviewed, head)})

## Files

{fenced(files)}

## Where the skills use the changed pages

{fenced(cited[:5000] or "No docs page changed.")}

## Commits

{fenced(commits[:5000])}

## Diff

{cut}{fenced(diff, "diff")}
"""


if __name__ == "__main__":
    sys.stdout.write(report(Path(sys.argv[1]), REVIEWED.read_text().strip()))
