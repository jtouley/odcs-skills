#!/usr/bin/env python3
# Copyright 2026 Jason Touleyrou
# SPDX-License-Identifier: Apache-2.0
"""Validate ODCS data contracts against the official JSON schema and explain failures.

    python validate_contract.py contract.odcs.yaml [more.odcs.yaml ...]
        [--schema PATH] [--ref main|dev|<sha>] [--json]

The schema is the one matching each contract's `apiVersion`, found in this order:
  1. --schema PATH (or the ODCS_SCHEMA environment variable);
  2. a file named odcs-json-schema-<apiVersion>.json in the contract's folder or the working
     directory, or in a folder above either up to its repository root (the folder holding
     .git), each searched to a depth of three (an ODCS checkout, or a project that vendors
     the schema). Outside a repository only the folder itself is searched;
  3. a download from github.com/bitol-io/open-data-contract-standard at --ref (default main),
     cached under ~/.cache/odcs-schemas when that folder can be written;
  4. the copy packaged with this skill, when the download fails (an agent's sandbox often has no
     network) and no other --ref was asked for.
Each version is fetched at most once per run, so all its contracts are checked against the same copy.
The schema used is printed with its SHA-256, because the rolling vX.Y.Z files get silent fixes.

Why not print jsonschema's errors as they are: ODCS uses draft 2019-09 with oneOf/anyOf and
`unevaluatedProperties`, so a single wrong value often surfaces as "Unevaluated properties are
not allowed ('name', ... were unexpected)" on the parent, which names the wrong culprit. This
script walks the nested errors, keeps the most specific ones, and re-checks each "unexpected"
key against the schema's own definitions of that key to say what is actually wrong with it.

A contract whose `apiVersion` has no schema (a 404 on the download, at a ref that exists) is reported as
invalid. One that can't be checked is reported as NOT CHECKED (`"valid": null` in --json). The other contracts are still checked.

Exit status: 0 when every contract is valid (warnings allowed), 1 when any is invalid,
2 when any couldn't be checked (file missing, unparseable YAML, no usable schema, no such --ref) or the script couldn't run.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import re
import sys
import traceback
import urllib.error
import urllib.request
from pathlib import Path

try:
    import jsonschema
    import yaml
except ImportError:  # pragma: no cover
    print("error: needs PyYAML and jsonschema>=4.18: pip install pyyaml jsonschema", file=sys.stderr)
    sys.exit(2)

RAW = "https://raw.githubusercontent.com/bitol-io/open-data-contract-standard/{ref}/{file}"
# Stays a relative "~/.cache" when there is no home folder; save() leaves that alone.
CACHE = Path(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")) / "odcs-schemas"
# Named so that the search for a project's own schema doesn't take it for one.
PACKAGED = Path(__file__).resolve().parents[1] / "assets"

# Fields the standard keeps valid but has deprecated. (path regex, message)
DEPRECATIONS = [
    (
        r"^\$\.dataProduct$",
        "`dataProduct` is deprecated since v3.1.0; link the contract from the data product (ODPS) instead.",
    ),
    (
        r"^\$\.slaDefaultElement$",
        "`slaDefaultElement` is deprecated since v3.1.0 and removed in v4.0.0; set `element` on each slaProperties entry.",
    ),
    (r"\.quality\[\d+\]\.rule$", "`quality[].rule` is deprecated; use `metric`."),
]
# Keys that look plausible but are not ODCS fields, and what to use instead.
NOT_ODCS = {
    "element": "quality rules attach to the schema object or property they sit under; there is no `element` key (SLA entries are the exception).",
    "stakeholders": "renamed `team` in v3.",
    "columns": "use `properties` under a schema object.",
    "fields": "use `properties` under a schema object.",
    "type": "schema properties use `logicalType` (and `physicalType`); `type` belongs to quality rules, servers and authoritativeDefinitions.",
    "dataType": "use `logicalType` (portable) and `physicalType` (platform-specific).",
    "nullable": "use `required: true` for non-null; the default is nullable.",
    "rule": "deprecated; use `metric` (with `type: library`), or `type: sql` + `query`, or `type: custom` + `implementation`.",
    "pii": "use `classification` (e.g. `restricted`) and/or `tags`, or a customProperty.",
}
# Lists whose entries are objects that agents tend to write as bare values, and the key to put the value under.
ENTRY_KEY = {"enum": "value", "synonyms": "synonym"}
SPECIFIC = {
    "type": 0,
    "enum": 0,
    "const": 0,
    "pattern": 0,
    "required": 1,
    "minItems": 1,
    "maxItems": 1,
    "uniqueItems": 1,
    "minimum": 1,
    "maximum": 1,
    "format": 1,
    "not": 2,
    "additionalProperties": 3,
    "unevaluatedProperties": 4,
}


def load_yaml(path: Path):
    text = path.read_text(encoding="utf-8")

    # ODCS dates are strings; keep YAML from turning 2024-01-01 into a date object.
    class Loader(yaml.SafeLoader):
        pass

    Loader.yaml_implicit_resolvers = {
        k: [(tag, rx) for tag, rx in v if tag != "tag:yaml.org,2002:timestamp"]
        for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()
    }
    return yaml.load(text, Loader=Loader)


class NoSchemaForVersion(Exception):
    """The ODCS repository has no schema file for this apiVersion."""


class CannotCheck(Exception):
    """Nothing can be said about the contract: neither valid nor invalid."""


def project_folders(start: Path) -> list[Path]:
    """`start` and the folders above it, up to the repository root; `start` alone outside one."""
    chain = [start, *start.parents]
    for i, folder in enumerate(chain):
        if (folder / ".git").exists():
            return chain[: i + 1]
    return [start]


def find_schema(version: str, starts: list[Path]) -> Path | None:
    """The project's own copy of the schema, if it has one."""
    name = f"odcs-json-schema-{version}.json"
    seen = set()
    for start in starts:
        for folder in project_folders(start):
            if folder in seen:
                continue
            seen.add(folder)
            for depth in ("", "*/", "*/*/", "*/*/*/"):
                hits = sorted(p for p in folder.glob(depth + name) if ".git" not in p.parts)
                if hits:
                    return hits[0]
    return None


def save(path: Path, data: bytes) -> None:
    """Cache a download if possible. A sandbox's home folder is often read-only, and that's fine."""
    if not path.is_absolute():
        return
    part = path.with_name(f"{path.name}.{os.getpid()}")
    with contextlib.suppress(OSError):
        path.parent.mkdir(parents=True, exist_ok=True)
        part.write_bytes(data)
        part.replace(path)


def parse_schema(data: bytes, chosen: bool = False) -> dict:
    """The schema in `data`, or ValueError. Any JSON object is a JSON schema, and most allow everything, so an
    error message from a server would make every contract valid. Look for what each ODCS schema has, unless the
    user has `chosen` the schema: theirs can wrap the ODCS one to add rules."""
    schema = json.loads(data)
    try:
        ours = chosen or {"apiVersion", "kind"} <= set(schema["properties"]) and "kind" in schema["required"]
        jsonschema.validators.validator_for(schema).check_schema(schema)
    except (TypeError, KeyError, jsonschema.SchemaError):
        ours = False
    if not ours:
        raise ValueError("it isn't an ODCS schema")
    return schema


def download(ref: str, file: str) -> bytes:
    with urllib.request.urlopen(RAW.format(ref=ref, file=file), timeout=10) as r:
        return r.read()


def in_project(schema: Path) -> str:
    """The schema's path from the repository root, so that the result line shows no user name."""
    root = project_folders(schema.parent)[-1]
    return schema.relative_to(root).as_posix()


def fetch_schema(version: str, ref: str) -> tuple[Path | str, bytes, str]:
    """The published schema, and where it came from: the cache, a download, or the packaged copy."""
    name = f"odcs-json-schema-{version}.json"
    cached = CACHE / ref / name
    with contextlib.suppress(OSError, ValueError):  # a bad cached file is replaced by the download
        if CACHE.is_absolute():  # a relative one would be read from whatever folder this runs in
            data = cached.read_bytes()
            parse_schema(data)
            return cached, data, f"cached from ref {ref}"
    url = RAW.format(ref=ref, file=f"schema/{name}")
    try:
        data = download(ref, f"schema/{name}")
        parse_schema(data)
    except Exception as e:  # noqa: BLE001
        why = str(e)
        if isinstance(e, urllib.error.HTTPError) and e.code == 404:
            # Is it the version that's missing, or the ref (or a proxy that answers 404 to everything)?
            try:
                download(ref, "README.md")
            except Exception:  # noqa: BLE001
                why = f"{e}, and ref '{ref}' of the ODCS repository couldn't be found either"
            else:
                raise NoSchemaForVersion(
                    f"no ODCS schema for apiVersion '{version}': no local {name}, and none at ref '{ref}' "
                    f"of the ODCS repository. Use a released version, or pass --schema PATH."
                ) from e
        # A missing or malformed apiVersion asks for "latest"; any packaged schema can say what's wrong with it.
        packaged = (
            max(PACKAGED.glob("packaged-*.json")) if version == "latest" else PACKAGED / f"packaged-{name}"
        )
        if ref != "main" or not packaged.exists():
            raise CannotCheck(
                f"no local {name} and could not download {url}: {why}. "
                f"Pass --schema PATH to a copy of the schema."
            ) from e
        print(
            f"note: could not download {name} ({why}); using the copy packaged with the skill",
            file=sys.stderr,
        )
        return packaged, packaged.read_bytes(), "packaged with the skill"
    save(cached, data)
    return url, data, f"downloaded from ref {ref}"


def leaves(err):
    if err.context:
        for c in err.context:
            yield from leaves(c)
    else:
        yield err


def depth(err) -> int:
    return len(err.absolute_path)


def key_definitions(schema) -> dict[str, list]:
    """Every subschema the ODCS schema gives for a property name, anywhere in the schema."""
    defs: dict[str, list] = {}

    def walk(node):
        if isinstance(node, dict):
            for k, sub in (node.get("properties") or {}).items():
                defs.setdefault(k, []).append(sub)
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(schema)
    return defs


def explain_unexpected(key, value, defs, validator) -> str:
    if key not in defs:
        hint = NOT_ODCS.get(key)
        return f"`{key}` is not an ODCS field here" + (f": {hint}" if hint else ".")
    problems = []
    for sub in defs[key]:
        errs = list(validator.evolve(schema=sub).iter_errors(value))
        if not errs:
            return ""  # valid by some definition: a side effect of another error, not a cause
        problems.append(jsonschema.exceptions.best_match(errs).message)
    return f"`{key}` has an invalid value: {problems[0]}"


def readable(e) -> str:
    """jsonschema's message, rewritten where the raw one dumps whole subschemas."""
    if e.validator == "not" and isinstance(e.validator_value, dict) and "required" in e.validator_value:
        keys = ", ".join(f"'{k}'" for k in e.validator_value["required"])
        return f"must not set {keys} here"
    if e.validator in ("oneOf", "anyOf"):
        return (
            f"matches {'more than one' if 'valid under each' in e.message else 'none'} of the allowed shapes"
        )
    where = list(e.absolute_path)
    if e.validator == "type" and len(where) > 1 and where[-2] in ENTRY_KEY and isinstance(where[-1], int):
        key, value = ENTRY_KEY[where[-2]], e.instance
        if value is None:
            return f"{e.message}: this `{where[-2]}` entry is empty, so fill it in or remove it"
        if not isinstance(value, (str, dict, list)):  # YAML has converted it: what the file says is gone
            return (
                f"{e.message}: each `{where[-2]}` entry is an object, so write `{{{key}: ...}}` with the entry as it "
                "stands in the file. Quote a word or a code: YAML reads an unquoted on, off, yes or no as true or "
                "false, and 007 as 7"
            )
        entry = json.dumps({key: value}, ensure_ascii=False, default=str)
        return f"{e.message}: each `{where[-2]}` entry is an object, so write `{entry}`"
    return e.message


def diagnose(doc, validator, defs) -> list[tuple[str, str]]:
    raw = [leaf for top in validator.iter_errors(doc) for leaf in leaves(top)]
    specific = [e for e in raw if e.validator not in ("unevaluatedProperties", "additionalProperties")]
    # A "matches more than one shape" error is a side effect when the same object has a real error.
    specific = [
        e
        for e in specific
        if not (
            e.validator in ("oneOf", "anyOf")
            and any(
                o is not e and o.json_path == e.json_path and o.validator not in ("oneOf", "anyOf")
                for o in specific
            )
        )
    ]
    out: dict[tuple[str, str], object] = {}  # (path, message) -> the `required` list it came from

    # Alternatives of an anyOf/oneOf that each want a different key ("mustBe is required",
    # "mustNotBe is required", ...) are noise when a more specific error sits deeper.
    deepest = max((depth(e) for e in specific), default=-1)
    for e in sorted(specific, key=lambda e: (-depth(e), SPECIFIC.get(e.validator, 2))):
        if (
            e.validator == "required"
            and depth(e) < deepest
            and any(
                depth(o) > depth(e) and list(o.absolute_path)[: depth(e)] == list(e.absolute_path)
                for o in specific
            )
        ):
            continue
        out[(e.json_path, readable(e))] = tuple(e.validator_value) if e.validator == "required" else None

    for e in raw:
        if e.validator not in ("unevaluatedProperties", "additionalProperties"):
            continue
        extra = re.findall(r"'([^']+)'", e.message.split("(")[-1]) if "(" in e.message else []
        explained_below = any(
            p == e.json_path or p.startswith(e.json_path + ".") or p.startswith(e.json_path + "[")
            for p, _ in out
        )
        for key in extra:
            if not isinstance(e.instance, dict) or key not in e.instance:
                continue
            path = f"{e.json_path}.{key}"
            if any(p == path or p.startswith(path + ".") or p.startswith(path + "[") for p, _ in out):
                continue  # already explained by a specific error
            why = explain_unexpected(key, e.instance[key], defs, validator)
            if not why and not explained_below:
                # The value is fine wherever this key is defined; it just isn't allowed here.
                hint = NOT_ODCS.get(key)
                why = f"`{key}` is not allowed here" + (f": {hint}" if hint else ".")
            if why:
                out[(path, why)] = None
    if not out and raw:  # nothing more specific found: fall back to jsonschema's own pick
        b = jsonschema.exceptions.best_match(raw)
        out[(b.json_path, readable(b))] = None

    # Missing keys at one path read better as one line. Keys from the same `required` list are
    # all needed; keys from different lists are alternatives (one branch of an anyOf/oneOf).
    grouped: dict[str, list[tuple[str, object]]] = {}
    result = []
    for (path, msg), req in out.items():
        m = re.fullmatch(r"'(.+)' is a required property", msg)
        if m:
            grouped.setdefault(path, []).append((m.group(1), req))
        else:
            result.append((path, msg))
    for path, items in grouped.items():
        keys = [k for k, _ in items]
        if len(keys) == 1:
            msg = f"'{keys[0]}' is a required property"
        elif len({r for _, r in items}) == 1:
            msg = "missing required: " + ", ".join(f"'{k}'" for k in keys)
        else:
            msg = "needs one of: " + ", ".join(f"'{k}'" for k in keys)
        result.append((path, msg))
    return sorted(result, key=lambda pm: pm[0])


def warnings(doc, path: Path) -> list[tuple[str, str]]:
    found = []

    def walk(node, jp):
        for rx, msg in DEPRECATIONS:
            if re.search(rx, jp):
                found.append((jp, msg))
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, f"{jp}.{k}")
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f"{jp}[{i}]")

    walk(doc, "$")
    if isinstance(doc, dict) and isinstance(doc.get("team"), list):
        found.append(
            (
                "$.team",
                "a list under `team` is the pre-v3.1 structure, deprecated and removed in v4; "
                "use `team: {name, members: [...]}`.",
            )
        )
    if not path.name.endswith(".odcs.yaml"):
        found.append(
            ("file", f"name it *.odcs.yaml so editors and tools recognise it as ODCS ({path.name}).")
        )
    return found


def check(path: Path, entry: dict, schema_path: Path | None, ref: str, fetched: dict) -> None:
    """Fill in `entry` for one contract. `fetched` keeps each version's schema, or failure, for the run."""
    try:
        doc = load_yaml(path)
    except FileNotFoundError as e:
        raise CannotCheck("not found") from e
    except (OSError, UnicodeDecodeError) as e:
        raise CannotCheck(f"can't be read: {e}") from e
    except yaml.YAMLError as e:
        raise CannotCheck(f"not valid YAML: {e}") from e
    version = entry["apiVersion"] = doc.get("apiVersion") if isinstance(doc, dict) else None
    wanted = version if isinstance(version, str) and re.fullmatch(r"v\d+\.\d+\.\d+", version) else "latest"
    source, chosen = "from --schema", bool(schema_path)
    if not schema_path and (schema_path := find_schema(wanted, [path.resolve().parent, Path.cwd()])):
        source = f"the project's {in_project(schema_path)}"
    if schema_path:
        try:
            data = Path(schema_path).read_bytes()
            schema = parse_schema(data, chosen)
        except (OSError, ValueError) as e:
            raise CannotCheck(f"can't use the schema {schema_path}: {e}") from e
    else:
        if wanted not in fetched:
            try:
                fetched[wanted] = fetch_schema(wanted, ref)
            except (NoSchemaForVersion, CannotCheck) as e:
                fetched[wanted] = e
        if isinstance(fetched[wanted], Exception):
            raise fetched[wanted]
        schema_path, data, source = fetched[wanted]
        schema = parse_schema(data)
    validator = jsonschema.validators.validator_for(schema)(schema)
    errors = diagnose(doc, validator, key_definitions(schema))
    entry.update(
        schema=str(schema_path),
        schemaSource=source,
        schemaSha256=hashlib.sha256(data).hexdigest()[:12],
        valid=not errors,
        errors=[{"path": p, "message": m} for p, m in errors],
        warnings=[{"path": p, "message": m} for p, m in warnings(doc, path)],
    )


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("contracts", nargs="+", type=Path)
    ap.add_argument("--schema", type=Path, default=os.environ.get("ODCS_SCHEMA"))
    ap.add_argument(
        "--ref", default="main", help="git ref of bitol-io/open-data-contract-standard to download from"
    )
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    a = ap.parse_args(argv)

    report, fetched = [], {}
    for path in a.contracts:
        entry = {
            "file": str(path),
            "apiVersion": None,
            "schema": None,
            "schemaSource": None,
            "schemaSha256": None,
            "valid": None,
            "errors": [],
            "warnings": [],
        }
        report.append(entry)
        try:
            check(path, entry, a.schema, a.ref, fetched)
        except NoSchemaForVersion as e:
            entry.update(valid=False, errors=[{"path": "$.apiVersion", "message": str(e)}])
        except CannotCheck as e:
            entry["errors"] = [{"path": "file", "message": str(e)}]
        except Exception as e:  # noqa: BLE001  # e.g. a YAML anchor that contains itself; still report the others
            entry.update(valid=None, errors=[{"path": "file", "message": f"{type(e).__name__}: {e}"}])
    outcomes = [r["valid"] for r in report]
    status = 2 if None in outcomes else 1 if False in outcomes else 0

    if a.json:
        print(json.dumps(report, indent=2))
        return status
    for r in report:
        if r["valid"] is None:
            print(f"{r['file']}: NOT CHECKED  {r['errors'][0]['message']}")
            continue
        head = "VALID" if r["valid"] else f"INVALID ({len(r['errors'])} error{'s' * (len(r['errors']) != 1)})"
        # The full path is only in --json: it can include a user name, and this line gets pasted around.
        used = (
            f"schema {Path(r['schema']).name} ({r['schemaSource']}) sha256:{r['schemaSha256']}"
            if r["schema"]
            else "no schema"
        )
        print(f"{r['file']}: {head}  [apiVersion {r['apiVersion']}; {used}]")
        for e in r["errors"]:
            print(f"  ERROR   {e['path']}: {e['message']}")
        for w in r["warnings"]:
            print(f"  WARNING {w['path']}: {w['message']}")
    return status


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:  # Python's own exit status after a traceback is 1, which here means "invalid"
        traceback.print_exc()
        sys.exit(2)
