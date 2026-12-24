# odcs-skills

Teach your AI coding agent to write data contracts the way the
[Open Data Contract Standard](https://github.com/bitol-io/open-data-contract-standard) (ODCS) means them to be
written, and to check its own work.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme/how-it-works-dark.svg">
  <img src="assets/readme/how-it-works-light.svg" width="440" alt="How it works, in three steps. One: you ask your coding agent for a data contract, from DDL, dbt models, a schema or a plain description. Two: it writes it the standard's way, with the fields ODCS already has and nothing it made up. Three: it checks it and explains: each error names the real cause, with the fix.">
</picture>

It's two [Agent Skills](https://agentskills.io): folders of plain Markdown, plus a validator, that an agent
loads when you ask it for a data contract. They're free and open source, and work with any agent that reads the
Agent Skills format. [Installing them](#install) takes one command.

This is an independent project. It follows ODCS v3.2.0 and is not part of Bitol, the project that maintains
the standard.

## What you can ask

Once the skills are installed, ask your agent in plain words:

- "Write a data contract for the tables in `orders.sql`."
- "Why does `payments.odcs.yaml` fail validation?"
- "Turn this dbt `schema.yml` into an ODCS contract, and keep the two in sync."
- "Add guidance for AI agents to this contract. Ask me what you need to know."
- "Upgrade this v2.2 contract to v3.2.0."

| Skill | What it does |
| --- | --- |
| [`odcs-data-contracts`](skills/odcs-data-contracts/SKILL.md) | Writes contracts from DDL, dbt, schemas or descriptions. Validates them and explains failures. Fixes, reviews and upgrades older ones. |
| [`odcs-context`](skills/odcs-context/SKILL.md) | Builds the v3.2.0 `context` block, synonyms and measures by asking the data's owner, then writes and validates it. |

## Why it exists

A contract can pass validation and still be written the wrong way. I found that out on my own. One of my
contracts has a column where `-` means "no cases reported", which must never be read as zero. I recorded the
codes under a property name I invented:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme/valid-but-unclear-dark.svg">
  <img src="assets/readme/valid-but-unclear-light.svg" width="440" alt="Both of these pass validation, and a tool can read only the second. First, a name I made up: customProperties with a property called flagCodes, whose value maps a dash to no reported cases. Second, the standard's own field: enum, with the value dash and the label no reported cases.">
</picture>

The contract declared v3.2.0, and v3.2.0 already had `enum` for a list of codes and `context` for "never count
a dash as 0". My own code understood `flagCodes` because I wrote both ends. Any other tool reading the
contract saw a custom property and nothing more.

It wasn't one file. Of the [117 contracts in that
project](https://github.com/jtouley/health-data-registry/tree/c1c41c86e3343caffcb8b64be5cc37d2693fa0eb/contracts),
none had a `context` block, 22 used `flagCodes`, and 33 used `enum` without it. No validator can catch this,
because both versions are valid. The agent writing the contract has to be told which part of the standard to
reach for, and these skills tell it.

## Install

You need an agent that supports Agent Skills, such as Claude Code, Codex, Gemini CLI or OpenCode.

1. **Add both skills** with the [skills CLI](https://skills.sh), from your project's folder:

   ```bash
   npx skills add jtouley/odcs-skills
   ```

   Or copy them by hand into the skills folder your agent reads. For Claude Code that is `.claude/skills/`:

   ```bash
   git clone https://github.com/jtouley/odcs-skills.git
   mkdir -p .claude/skills
   cp -R odcs-skills/skills/odcs-data-contracts odcs-skills/skills/odcs-context .claude/skills/
   ```

   Keep the folder names, and install both: `odcs-context` uses the validator from `odcs-data-contracts`.
2. **Install the validator's two libraries.** It needs Python 3.9 or later:

   ```bash
   pip install pyyaml "jsonschema>=4.18"
   ```

3. **Ask for a contract**, with one of the questions above. The agent loads the skill by itself. You'll know
   it did when its answer ends with the validator's result line, which names the schema the contract passed.

## Example: an error that names the cause

[`examples/broken.odcs.yaml`](examples/broken.odcs.yaml) has three mistakes agents often make: a type that
isn't an ODCS type, a `nullable` key, and a quality rule that names its own column. A plain JSON Schema
validator reports two of them like this:

```text
$.schema[0].properties[0]: Unevaluated properties are not allowed ('nullable' was unexpected)
$.schema[0].properties[0].quality[0]: Unevaluated properties are not allowed ('element' was unexpected)
```

This validator says what each one should be:

```text
examples/broken.odcs.yaml: INVALID (3 errors)  [apiVersion v3.2.0; schema .../odcs-json-schema-v3.2.0.json sha256:015669375144]
  ERROR   $.schema[0].properties[0].logicalType: 'decimal' is not one of ['string', 'date', 'timestamp', 'time', 'number', 'integer', 'object', 'array', 'boolean', 'map', 'vector']
  ERROR   $.schema[0].properties[0].nullable: `nullable` is not an ODCS field here: use `required: true` for non-null; the default is nullable.
  ERROR   $.schema[0].properties[0].quality[0].element: `element` is not allowed here: quality rules attach to the schema object or property they sit under; there is no `element` key (SLA entries are the exception).
```

When a wrong value sits deeper in the contract, the plain message gets worse: it lists keys that are fine. On
ODCS's own negative test for a bad `id`, it reports `'id', 'name', 'physicalType' were unexpected`. This
validator reports `$.schema[0].id: 'fdir.dataset' does not match` the allowed pattern.

## Example: guidance for AI agents, built by interview

The `context` block tells an AI agent how to use your data and what it must never do with it. Those facts
live in people's heads, so `odcs-context` doesn't write them from the schema. It reads the contract, then asks
you what the contract can't say, in a few short rounds, each question with an answer proposed from the
contract.

This is a real run on a [public catalog contract](https://github.com/jtouley/coffee-data-tracker/blob/main/contracts/public-catalog.odcs.yaml):
four tables of weekly facts about US specialty coffee roasters.

| Round | Asked (proposed answer in brackets) | Owner chose |
| --- | --- | --- |
| 1. Audience | Who reads the context? Which wrong assumption most needs heading off? | Public data users; "attributes are exact" and "it's live" |
| 2. Traps | Which rows count when finding coffees? [`catalog_status IN ('available','preorder') AND is_wholesale = false`] How to read missing attributes? | As proposed; null means unknown |
| 3. Prohibitions | Which rules bind every table? How to treat opted-out roasters? | Not live, facts only, no quality verdicts; never mention opted-out roasters |
| 4. Questions | Which questions do people ask? Any known-good answers? | Six questions; no answers until verified |
| 5. Vocabulary | Which synonyms? | Coffee, roaster and price words |

An excerpt of what it wrote:

```yaml
context:
  constraints:
  - id: not-live
    constraint: Do not present any row as current stock or price; say which release_run_date it is as of.
  - id: no-opted-out-roasters
    constraint: Never mention roasters with status opted_out, or their coffees, or count them, even in questions
      about the registry.
schema:
- name: public_coffee
  context:
    verifiedStatements:
    - question: Which washed Ethiopian coffees can I buy right now?
```

The question has no `answer`. Agents are told to repeat a verified answer word for word, so the skill records
one only when you give or confirm it.

## What it won't do

- **Invent commitments.** It leaves out owners, SLAs, servers and thresholds nobody stated, or marks them
  `TODO` and lists them in its report.
- **Write AI guidance from the schema alone.** With nobody to ask, it writes only what the contract itself
  supports and lists the questions it would have asked.
- **Record an answer nobody verified.** A question without a checked answer stays a question.
- **Replace the standard.** The [ODCS docs](https://bitol-io.github.io/open-data-contract-standard/latest/)
  are normative. Where a skill and the docs disagree, the docs win; please
  [open an issue](https://github.com/jtouley/odcs-skills/issues).
- **Judge whether a valid contract is a good one.** The validator checks the schema. Whether you used `enum`
  or a made-up property is something the skill's instructions cover and the validator can't see.

## Does it help?

I ran a small test: three tasks, one run each, scored on checks I wrote myself. The agent with the skills
passed 16 of 16 checks and the agent without them passed 12. One of the points it lost was for writing a list
of allowed values as a quality rule instead of an `enum`, the same mistake as mine. That is a small sample.
The three tasks are in [`evals/`](evals/) so you can run them on your own agent.

## Who made it, and getting help

Jason Touleyrou ([jtouley](https://github.com/jtouley)) made it and looks after it on his own. The skills
began in [coffee-data-tracker](https://github.com/jtouley/coffee-data-tracker), which publishes an ODCS
contract, and the lesson above comes from [health-data-registry](https://github.com/jtouley/health-data-registry).

- **The agent wrote something the standard doesn't allow, or missed a field it has:** report it on
  [GitHub](https://github.com/jtouley/odcs-skills/issues/new), with the prompt and the contract if you can share
  them.
- **A question about ODCS itself:** ask the [Bitol community](https://bitol.io).

---

## For developers and data people

[![CI](https://github.com/jtouley/odcs-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/jtouley/odcs-skills/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)

### Run the validator on its own

```bash
git clone https://github.com/jtouley/odcs-skills.git
cd odcs-skills
pip install pyyaml "jsonschema>=4.18"
python skills/odcs-data-contracts/scripts/validate_contract.py examples/orders.odcs.yaml
```

```text
examples/orders.odcs.yaml: VALID  [apiVersion v3.2.0; schema .../odcs-json-schema-v3.2.0.json sha256:015669375144]
```

| Option | What it does |
| --- | --- |
| `contract.odcs.yaml ...` | One or more contracts. Each is checked against the schema for its own `apiVersion`. |
| `--schema PATH` | Use this copy of the schema. The `ODCS_SCHEMA` environment variable does the same. |
| `--ref REF` | The branch or commit of the ODCS repository to download the schema from. Default `main`. |
| `--json` | Print the report as JSON. |

- **Where the schema comes from.** The validator looks for `odcs-json-schema-<apiVersion>.json` in the
  contract's folder and the working directory, and above them up to the repository root. If there is none it
  downloads the file from the ODCS repository and caches it under `~/.cache/odcs-schemas`. It prints the
  schema's path and SHA-256, because the published schema for a version sometimes changes.
- **Exit status.** 0 when every contract is valid (warnings allowed), 1 when any is invalid, 2 when a file is
  missing, isn't YAML, or the schema couldn't be downloaded.
- **Deprecated fields** such as top-level `dataProduct` and `quality[].rule` are reported as warnings.

### What's in the repository

- **The two skills:** [`skills/odcs-data-contracts/`](skills/odcs-data-contracts/) and
  [`skills/odcs-context/`](skills/odcs-context/). Each has a `SKILL.md` the agent reads first and a
  `references/` folder it opens when it needs more.
- **Every validation error and its fix:**
  [errors.md](skills/odcs-data-contracts/references/errors.md)
- **Keeping a contract and dbt models in sync:** [dbt.md](skills/odcs-data-contracts/references/dbt.md)
- **The interview questions:** [questions.md](skills/odcs-context/references/questions.md)
- **Two contracts to try the validator on:** [`examples/`](examples/)
- **The three test tasks,** each a prompt, input files and graded checks in Markdown: [`evals/`](evals/)

### How it stays in step with the standard

```bash
git clone https://github.com/bitol-io/open-data-contract-standard.git odcs
python skills/odcs-data-contracts/scripts/selftest.py odcs
pip install pytest && pytest -q
```

`selftest.py` runs the validator over the ODCS project's own files: every contract in `docs/examples/` must
pass, and every one in `src/script/negative-tests/` must fail with an explained error.
[CI](.github/workflows/ci.yml) runs it against the standard's `main` and `dev` branches on every change here
and once a week, so a change to the standard that the skills don't cover shows up as a failure.

### Licence

[Apache-2.0](LICENSE), the same licence as ODCS.
