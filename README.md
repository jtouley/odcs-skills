# odcs-skills

Two [Agent Skills](https://agentskills.io) for writing, reviewing and upgrading data contracts in the
[Open Data Contract Standard](https://github.com/bitol-io/open-data-contract-standard) (ODCS). A data contract is a
YAML file that says what a dataset contains and what its users can rely on. The skills tell an AI coding agent to use
the fields the standard already has, leave out promises nobody made, and check the result with the
[Data Contract CLI](https://cli.datacontract.com).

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

That is an excerpt of one unedited run. The whole input and output are in
[`examples/sales/`](examples/sales/).

**Status:** version 0.1.0, new, and maintained by one person. It follows ODCS v3.2.0. The skills were written
with Claude Code and have had a few test runs in Codex and Antigravity, described in
[#9](https://github.com/jtouley/odcs-skills/pull/9). This is an independent project and is not part of Bitol,
which maintains the standard.

## Quick start

You need Node.js 22.20 or newer for the installer, [uv](https://docs.astral.sh/uv/) for the Data Contract CLI, and an
agent that supports Agent Skills (Claude Code, Codex, Gemini CLI, OpenCode and others).

```bash
cd your-project
npx skills add jtouley/odcs-skills --yes   # both skills, without prompts
uv tool install datacontract-cli           # checks the contracts; pipx works too
```

The installer puts both skills in `.agents/skills/` and links them into your agent's own skills folder, such
as `.claude/skills/`.

Then ask your agent for a contract, for example "write an ODCS data contract for the tables in `orders.sql`".
It loads the skill by itself. Its answer should end with the result of the check, such as
`orders.odcs.yaml: valid against ODCS v3.2.0 (datacontract lint 1.3.1)`.

To install without Node.js, copy the two folders by hand:

```bash
git clone https://github.com/jtouley/odcs-skills.git
mkdir -p your-project/.claude/skills
cp -R odcs-skills/skills/odcs-data-contracts odcs-skills/skills/odcs-context your-project/.claude/skills/
```

## What the skills do

| Skill | Use it to | Example request |
| --- | --- | --- |
| [`odcs-data-contracts`](skills/odcs-data-contracts/SKILL.md) | Write a contract from DDL, dbt, a schema or a description. Check one and explain failures. Fix, review or upgrade an older one. | "Why does `payments.odcs.yaml` fail validation?" |
| [`odcs-context`](skills/odcs-context/SKILL.md) | Build the v3.2.0 `context` block (guidance for AI agents), synonyms and measures by asking the data's owner. | "Add guidance for AI agents to this contract. Ask me what you need to know." |

### What to use for the rest

The skills here are about the contract itself, plus [a guide](skills/odcs-data-contracts/references/dbt.md) to keeping
it in sync with dbt models. To test real data against it, find breaking changes, run checks in CI, or export to dbt,
SQL and other formats, use the
[skills from the Data Contract CLI project](https://github.com/datacontract/datacontract-skills):

```bash
npx skills add datacontract/datacontract-skills --yes
```

Their set can write contracts too, and can import one from a live database. The two install side by side. When I tried
both together in Claude Code, it picked these skills to write, review and upgrade contracts, and theirs for the other
jobs.

### Three rules

- **Use the standard's field when it has one.** `enum` for a closed list of values, `relationships` for a
  foreign key, `context` for guidance to AI agents. Custom properties are for what the standard doesn't cover.
- **Don't invent commitments.** Owners, SLAs, servers and thresholds nobody stated are left out or marked
  `TODO`, and listed in the agent's report.
- **Check it, then say how.** The agent runs `datacontract lint`, fixes what it finds, and reports the result, or says
  the contract wasn't checked.

### Checking a contract

The skills don't include a validator. They use `datacontract lint` from the
[Data Contract CLI](https://github.com/datacontract/datacontract-cli), a separate open-source project:

```bash
datacontract lint --all-errors --no-inline-references examples/sales/sales.odcs.yaml
```

[lint.md](skills/odcs-data-contracts/references/lint.md) tells the agent how to read the result, which messages
mislead, and which mistakes pass, so it can look for those itself.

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

## Limitations

- **Lint checks the shape, not your choices.** It passes a contract that uses a made-up property where `enum` would do.
  Only the skill's instructions cover that, and an agent can still ignore them.
- **Small evidence.** I ran the nine tasks in [`evals/`](evals/) once each in Claude Code and Codex, scored on checks I
  wrote myself: 150 of 154 passed with the skills and 135 without. A smaller Claude model, run twice on each task, passed
  148 of 154 with them and 106 without. The tasks were written while building the skills, so they favour them, and
  nobody else has measured it.
- **ODCS v3.2.0 only for writing.** `datacontract lint` also checks v3.0 and v3.1 contracts, but the authoring guidance
  is written for v3.2.0.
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
ruff check .github tests && ruff format --check .github tests
pytest -q
```

The tests check that the YAML in the guides is valid and that their links work. [CI](.github/workflows/ci.yml) runs them
on every change, and checks that the copied docs match the ODCS commit the skills were last reviewed against
([`.github/odcs-reviewed`](.github/odcs-reviewed)). A [weekly check](.github/workflows/odcs-changes.yml) compares that
commit with `main` and opens an issue with the diff if the docs, changelog or schema changed. A person then decides
what the skills need.

For questions about ODCS itself, ask the [Bitol community](https://bitol.io).

## Licence

[Apache-2.0](LICENSE), the same licence as ODCS. Made by Jason Touleyrou
([jtouley](https://github.com/jtouley)).
