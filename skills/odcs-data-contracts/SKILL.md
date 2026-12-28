---
name: odcs-data-contracts
description: >-
  Write, convert, validate, fix and review data contracts in the Open Data Contract Standard (ODCS,
  Bitol, `*.odcs.yaml`, `kind: DataContract`). Use it whenever someone wants a data contract for a
  table, view, topic, API or dataset; turns SQL DDL, a dbt schema.yml, a JSON/Avro schema, a sample
  file or a plain description into ODCS; wants a contract or `*.odcs.yaml` file reviewed, checked or
  commented on, even one that already validates; asks why one fails validation; wants quality rules,
  SLAs, relationships or servers added; upgrades an older ODCS (v2.x, v3.0/v3.1) contract; or wants
  a contract kept in sync with dbt models. Use it even when they just
  say "data contract" or "schema contract" without naming ODCS. For guidance aimed at AI agents and
  BI tools (the `context` block, synonyms, measures), use odcs-context instead.
license: Apache-2.0
compatibility: >-
  Checks contracts with the Data Contract CLI (https://cli.datacontract.com), which needs Python 3.10 to 3.14 and works
  offline once installed. Without it, the skill writes contracts and reports them as not checked.
metadata:
  version: "0.1.0"
  odcs-version: "v3.2.0"
---

<!--
Copyright 2026 Jason Touleyrou
SPDX-License-Identifier: Apache-2.0
-->

# ODCS data contracts

A data contract is an agreement between the people who produce a dataset and the people who use it. ODCS is
the open YAML standard for writing one down (https://github.com/bitol-io/open-data-contract-standard). The
JSON schema checks the shape; the agreement itself is only as good as the facts in it. So this skill has two
jobs: produce YAML that validates, and keep every claim in it traceable to something the user said or showed.

## Workflow

1. **Find the version.** New contracts use `apiVersion: v3.2.0` unless the project already pins another
   (look for existing `*.odcs.yaml` files or a vendored `odcs-json-schema-*.json`). When editing a
   contract, keep its version unless the user asks to upgrade. Below v3.2.0, some fields in these guides don't
   exist yet: see [Only in v3.2.0](references/upgrading.md#only-in-v320).
2. **Gather the source.** DDL, dbt models, sample rows, an existing contract, or the user's description.
   Read it fully before writing; columns, keys, nullability and allowed values come from here. Before you
   take any of those from sample data, read what it can't show:
   [From a sample file](references/schema.md#from-a-sample-file).
3. **Write or edit the contract.** Open the guide for the part you're working on:

   | Working on | Guide |
   | --- | --- |
   | a new contract, tables, columns, types, keys, relationships, custom properties | [references/schema.md](references/schema.md) |
   | quality rules | [references/quality.md](references/quality.md) |
   | SLAs, servers, price, team, support, roles | [references/service.md](references/service.md) |
   | an older ODCS version | [references/upgrading.md](references/upgrading.md) |

   For a field the guides don't cover, search the standard's own docs, copied unchanged into
   `references/odcs-docs/`: `grep -n "transformDescription" references/odcs-docs/*.md`. Read the rows and
   example you need, not whole pages. Paths here are relative to this skill's folder.

   The `context` block (guidance for AI agents and BI tools) needs facts only the data's owners have; hand that
   part to the odcs-context skill, which interviews the user, rather than writing it from the schema alone.
   If that skill isn't installed, read `references/odcs-docs/context.md` and ask the user yourself.
4. **Check it, then fix until valid.** In a review, don't edit the user's file: report what's wrong, and try your
   suggestions on a copy. Use the [Data Contract CLI](https://cli.datacontract.com):
   ```bash
   datacontract lint --all-errors --no-inline-references path/to/contract.odcs.yaml
   ```
   Repeat until the output has the row `Data contract is valid against ODCS v3.2.0` (or the contract's version) and no
   warnings. A green summary without that row means the file wasn't read as ODCS. Unknown fields only show up as
   warnings, once the errors are gone. [references/lint.md](references/lint.md) explains the messages that mislead
   and lists the mistakes that pass. Go through that list for every contract you write, fix or review.

   If `datacontract` isn't installed, run it with `uvx --from datacontract-cli datacontract lint ...`, which leaves
   the project alone. Otherwise, ask before you install it. If you can't run it, the contract hasn't been checked:
   say so and give the user the command. Don't write a checker of your own to replace it.
5. **Report.** For a review, go through [the list below](#reviewing-someones-contract) first. For a contract you
   wrote or changed, say what it covers, what you inferred and from what (name each `enum`, limit, `required` or
   key that rests on indirect evidence, such as code or a test, and say what the evidence is), and what is left
   as a `TODO` for the user to decide. For a contract you fixed, also name what lint lets through and you left in,
   such as a deprecated field or a rule that can't mean what it says. End with the result of the last check, in one line:
   ```text
   orders.odcs.yaml: valid against ODCS v3.2.0 (datacontract lint 1.3.1)
   ```
   Name any errors or warnings that remain, or write "not checked" and why. `datacontract --version` prints the
   version.

If the project keeps contracts next to dbt models, also read [references/dbt.md](references/dbt.md): the
contract and the models should say the same thing, and a test can hold them to it.

## Facts, not filler

The schema accepts almost any value for an owner, an SLA or a threshold, so lint can't catch an
invented one, and a consumer who reads `latency: 1 d` will plan around it. Therefore:

- Take names, types, keys, nullability and allowed values from the source. If the source doesn't say a
  column is required or unique, don't mark it so.
- Leave out what nobody stated (team, SLAs, support channels, pricing, servers). If the section matters to
  the user's purpose, add it with a clear `TODO` in `description` or a YAML comment, and list it in your
  report. Don't guess a hostname, an owner or an SLA value.
- When you infer something reasonable (e.g. `logicalType: integer` from `BIGINT`, `required: true` from
  `NOT NULL`, a primary key from a `PRIMARY KEY` constraint), that's fine; it's derived, not invented.
- Secrets and environment-specific values (hosts, buckets, credentials) go in as `${VAR_NAME}` variables
  (v3.2.0), never as literals.

## Choices that trip people up

- Every schema object and property needs `name`. `physicalName` is the actual table/column name when it
  differs, and `businessName` is what the business calls it.
- `physicalType` is the platform type verbatim (`VARCHAR(18)`, `timestamp with time zone`). `logicalType` is one
  of `string`, `date`, `timestamp`, `time`, `number`, `integer`, `object`, `array`, `boolean`, `map`, `vector`;
  anything else (e.g. `binary`, `decimal`, `json`) is invalid. Put the precise type in `physicalType`.
- Add `id` to elements that something references (relationships, quality rules others point to). Ids can't
  contain whitespace or `. # / \ @ ! % & ^`.
- Use `enum` (v3.2.0) for a closed set of values; it's checked by the schema and tools read it. Each entry is
  an object, and its meaning goes in the entry, not in a custom property:
  `enum: [{value: A, label: Active}, {value: S, label: Suspended}]`. A bare list such as `enum: [A, S]` is
  invalid.
- Quality rules sit under the object or property they check: no `element` key. Library metrics
  (`nullValues`, `missingValues`, `invalidValues`, `duplicateValues`, `rowCount`) take numeric operators
  (`mustBe`, `mustBeLessThan`, `mustBeBetween: [a, b]` ...). Rules that live in another tool (dbt, Soda,
  Great Expectations) are `type: custom` with `engine` and `implementation`.
- Deprecated but still valid: top-level `dataProduct` (the ODPS data product references the contract
  instead), `slaDefaultElement`, `quality[].rule`, and `team` as a list. Don't introduce them in new
  contracts; when you meet them, mention it and offer to migrate rather than silently rewriting.

## Reviewing someone's contract

Run `datacontract lint` first. It only checks shape, so then read the contract as someone who has to use the data, and
go through this list. It's for your own use: leave it out of the report.

- [ ] What is one row, and what identifies it (`dataGranularityDescription`, keys, `relationships`)?
- [ ] What does each column mean: units, codes, and what an empty value means?
- [ ] Do the fields say what the descriptions say? "Never empty" needs `required`, "one of" needs `enum`.
- [ ] Is anything in `customProperties` or a text rule that has a standard field or metric?
- [ ] How fresh is the data, and how long is it kept ([docs](references/odcs-docs/service-level-agreement.md))?
- [ ] Who can be asked ([team](references/odcs-docs/team.md),
      [support](references/odcs-docs/support-communication-channels.md))?
- [ ] What must it not be used for (`description.limitations`, `context.constraints`)? Is personal data classified?
- [ ] Is every piece of YAML you suggest valid? Lint a copy of the contract with your changes in it.

Report schema errors separately from judgement calls, with the line or path for each, and end with the
result of the check, as in step 5.

## When the standard and the JSON schema disagree

The standard (the docs pages, copied in `references/odcs-docs/`) takes precedence over the JSON schema, which is
a companion and may lag.
The rolling `odcs-json-schema-vX.Y.Z.json` also gets silent fixes, so a contract can pass against one copy
and fail against a newer one. `datacontract lint` uses the copy that came with its release. If a contract follows
the docs but fails the schema, say so plainly rather than bending the contract, and suggest the user raise
it with the ODCS project.
