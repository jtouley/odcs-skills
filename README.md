# odcs-skills

Two [Agent Skills](https://agentskills.io) that make an AI coding agent write
[Open Data Contract Standard](https://github.com/bitol-io/open-data-contract-standard) (ODCS) data contracts
with the fields the standard already has, and a validator that names the real cause of each error.

[![CI](https://github.com/jtouley/odcs-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/jtouley/odcs-skills/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)

Given this DDL and the request "turn it into an ODCS data contract; we haven't agreed SLAs or owners yet":

```sql
CREATE TABLE sales.orders (
    order_id      UUID          PRIMARY KEY,
    customer_id   BIGINT        NOT NULL REFERENCES sales.customers(customer_id),
    status        VARCHAR(16)   NOT NULL CHECK (status IN ('pending', 'paid', 'shipped', 'cancelled')),
    ...
```

an agent with the skills installed wrote this, and left the owners and SLAs out:

```yaml
# TODO: team (owners) - not agreed yet, so left out.
# TODO: slaProperties (freshness, retention, availability...) - not agreed yet, so left out.
# ...
      - name: customer_id
        logicalType: integer
        physicalType: BIGINT
        description: The customer who placed the order (foreign key to customers.customer_id).
        required: true
        relationships:
          - to: customers.customer_id
      - name: status
        logicalType: string
        physicalType: VARCHAR(16)
        description: 'Order status. TODO: define what each status means.'
        required: true
        logicalTypeOptions:
          maxLength: 16
        enum:
          - value: pending
          - value: paid
          - value: shipped
          - value: cancelled
```

```text
sales.odcs.yaml: VALID  [apiVersion v3.2.0; schema odcs-json-schema-v3.2.0.json sha256:015669375144]
```

That is an excerpt of one unedited run. The whole input and output are in
[`examples/sales/`](examples/sales/).

**Status:** version 0.1.0, new, and maintained by one person. It follows ODCS v3.2.0. The skills were written
with Claude Code and have had a few test runs in Codex and Antigravity, described in
[#9](https://github.com/jtouley/odcs-skills/pull/9). This is an independent project and is not part of Bitol,
which maintains the standard.

## Quick start

You need Node.js for the installer, Python 3.9 or later for the validator, and an agent that supports Agent
Skills (Claude Code, Codex, Gemini CLI, OpenCode and others).

```bash
cd your-project
npx skills add jtouley/odcs-skills --yes   # both skills, without prompts
pip install pyyaml "jsonschema>=4.18"      # the validator's two libraries
```

The installer puts both skills in `.agents/skills/` and links them into your agent's own skills folder, such
as `.claude/skills/`. Install both: `odcs-context` uses the validator from `odcs-data-contracts`.

Then ask your agent for a contract, for example "write an ODCS data contract for the tables in `orders.sql`".
It loads the skill by itself. Its answer should end with the validator's result line, like the `VALID` line
above, which names the schema the contract passed.

To install without Node.js, copy the two folders by hand:

```bash
git clone https://github.com/jtouley/odcs-skills.git
mkdir -p your-project/.claude/skills
cp -R odcs-skills/skills/odcs-data-contracts odcs-skills/skills/odcs-context your-project/.claude/skills/
```

## What the skills do

| Skill | Use it to | Example request |
| --- | --- | --- |
| [`odcs-data-contracts`](skills/odcs-data-contracts/SKILL.md) | Write a contract from DDL, dbt, a schema or a description. Validate one and explain failures. Fix, review or upgrade an older one. | "Why does `payments.odcs.yaml` fail validation?" |
| [`odcs-context`](skills/odcs-context/SKILL.md) | Build the v3.2.0 `context` block (guidance for AI agents), synonyms and measures by asking the data's owner. | "Add guidance for AI agents to this contract. Ask me what you need to know." |

Three rules run through both:

- **Use the standard's field when it has one.** `enum` for a closed list of values, `relationships` for a
  foreign key, `context` for guidance to AI agents. Custom properties are for what the standard doesn't cover.
- **Don't invent commitments.** Owners, SLAs, servers and thresholds nobody stated are left out or marked
  `TODO`, and listed in the agent's report.
- **Validate, then say which schema it passed.**

### An error that names the cause

[`examples/broken.odcs.yaml`](examples/broken.odcs.yaml) has three mistakes agents often make. A plain JSON
Schema validator reports two of them like this:

```text
$.schema[0].properties[0]: Unevaluated properties are not allowed ('nullable' was unexpected)
$.schema[0].properties[0].quality[0]: Unevaluated properties are not allowed ('element' was unexpected)
```

This validator says what each should be:

```text
examples/broken.odcs.yaml: INVALID (3 errors)  [apiVersion v3.2.0; schema odcs-json-schema-v3.2.0.json sha256:015669375144]
  ERROR   $.schema[0].properties[0].logicalType: 'decimal' is not one of ['string', 'date', 'timestamp', 'time', 'number', 'integer', 'object', 'array', 'boolean', 'map', 'vector']
  ERROR   $.schema[0].properties[0].nullable: `nullable` is not an ODCS field here: use `required: true` for non-null; the default is nullable.
  ERROR   $.schema[0].properties[0].quality[0].element: `element` is not allowed here: quality rules attach to the schema object or property they sit under; there is no `element` key (SLA entries are the exception).
```

Every message and its fix is listed in [errors.md](skills/odcs-data-contracts/references/errors.md).

### Guidance for AI agents, built by interview

The `context` block tells an AI agent how to query your data and what it must never do with it. Those facts
aren't in the schema, so `odcs-context` asks you for them in a few short rounds, each question with an answer
proposed from the contract, and records only what you gave or confirmed. A run on a real contract, with the
questions, the owner's answers and what it wrote, is in
[docs/context-interview.md](docs/context-interview.md).

## Why it exists

A contract can pass validation and still be written the wrong way. One of mine has a column where `-` means
"no cases reported", which must never be read as zero. I recorded the codes under a property name I invented,
in a contract that declared v3.2.0, when v3.2.0 already had `enum`:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme/valid-but-unclear-dark.svg">
  <img src="assets/readme/valid-but-unclear-light.svg" width="440" alt="Both of these pass validation, and a tool can read only the second. First, a name I made up: customProperties with a property called flagCodes, whose value maps a dash to no reported cases. Second, the standard's own field: enum, with the value dash and the label no reported cases.">
</picture>

Of the [117 contracts in that
project](https://github.com/jtouley/health-data-registry/tree/c1c41c86e3343caffcb8b64be5cc37d2693fa0eb/contracts),
22 used the invented `flagCodes`, 33 used `enum` without it, and none had a `context` block. A validator
can't catch this, because both versions are valid. The agent writing the contract has to be told which part
of the standard to reach for.

## The validator on its own

It runs without an agent. From a clone of this repository:

```bash
pip install pyyaml "jsonschema>=4.18"
python skills/odcs-data-contracts/scripts/validate_contract.py examples/sales/sales.odcs.yaml examples/broken.odcs.yaml
```

| Option | What it does |
| --- | --- |
| `contracts` | One or more files. Each is checked against the schema for its own `apiVersion`. |
| `--schema PATH` | Use this copy of the schema. The `ODCS_SCHEMA` environment variable does the same. |
| `--ref REF` | The branch or commit of the ODCS repository to download the schema from. Default `main`. |
| `--json` | Print the report as JSON. |

- **Where the schema comes from.** The validator looks for `odcs-json-schema-<apiVersion>.json` in the
  contract's folder and the working directory, and above them up to the repository root. If there is none it
  downloads the file from the ODCS repository and caches it under `~/.cache/odcs-schemas`. With no network, as
  in many agent sandboxes, it uses [the v3.2.0 copy packaged with the skill](skills/odcs-data-contracts/assets/SOURCE.md)
  and says so. It prints where the schema came from and its SHA-256, because the published schema for a version
  sometimes changes.
- **Exit status.** 0 when every contract is valid (warnings allowed), 1 when any is invalid, 2 when any
  couldn't be checked (it is missing or isn't YAML, or no usable schema was found) or the script couldn't run.
  Contracts that can be checked are still reported.
- **Warnings.** Deprecated fields such as top-level `dataProduct` and `quality[].rule`, and a `mustBe` that isn't a
  number, which the docs require and the schema doesn't check.

## Limitations

- **The validator checks the schema, not your choices.** It passes a contract that uses a made-up property
  where `enum` would do. Only the skill's instructions cover that, and an agent can still ignore them.
- **Small evidence.** I ran three tasks once each, scored on checks I wrote myself: 16 of 16 passed with the
  skills and 12 without. The tasks are in [`evals/`](evals/), with five added since, for mistakes that turned up
  in Codex and Antigravity and to compare versions of the guides. Nobody else has measured it.
- **ODCS v3.2.0 only for writing.** The validator checks older versions against their own schemas, but the
  authoring guidance is written for v3.2.0.
- **It doesn't replace the standard.** The
  [ODCS docs](https://bitol-io.github.io/open-data-contract-standard/latest/) are normative. Where a skill and
  the docs disagree, the docs win. The skills include an unchanged copy of the docs pages, so agents can look
  up a field without a network.
- **`context` needs a person.** With nobody to ask, `odcs-context` writes only what the contract itself
  supports and lists the questions it would have asked.

## Contributing

Report a contract the agent got wrong, or a field it missed, in an
[issue](https://github.com/jtouley/odcs-skills/issues/new), with the prompt and the contract if you can share
them. Pull requests are welcome. Before opening one:

```bash
pip install pyyaml "jsonschema>=4.18" pytest ruff
ruff check .github skills tests && ruff format --check .github skills tests
pytest -q
git clone https://github.com/bitol-io/open-data-contract-standard.git odcs
python skills/odcs-data-contracts/scripts/selftest.py odcs
```

`selftest.py` runs the validator over the ODCS project's own files: every contract in `docs/examples/` must
pass, and every one in `src/script/negative-tests/` must fail with an explained error.
[CI](.github/workflows/ci.yml) runs all of this on every change, against the ODCS commit the skills were last
reviewed against ([`.github/odcs-reviewed`](.github/odcs-reviewed)), and once a week against the standard's
`main` and `dev` branches. Another [weekly check](.github/workflows/odcs-changes.yml) compares that commit with
`main` and opens an issue with the diff if the docs, changelog or schema changed. A person then decides what the
skills need.

For questions about ODCS itself, ask the [Bitol community](https://bitol.io).

## Licence

[Apache-2.0](LICENSE), the same licence as ODCS. Made by Jason Touleyrou
([jtouley](https://github.com/jtouley)).
