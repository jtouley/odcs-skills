<!--
Copyright 2026 Jason Touleyrou
SPDX-License-Identifier: Apache-2.0
-->

# Checking with `datacontract lint`

The [Data Contract CLI](https://cli.datacontract.com) is a separate open-source project. These notes were checked
against version 1.3.1.

## Running it

```bash
datacontract lint --all-errors --no-inline-references orders.odcs.yaml
```

- It takes one file at a time.
- `--all-errors` reports every schema error instead of the first.
- `--no-inline-references` stops it from opening the links in `authoritativeDefinitions`. Without it, a link that
  can't be reached, or that isn't a definition in the CLI's own format, makes the contract fail.
- It exits with 1 when the contract is invalid, and with 0 when it's valid or only has warnings. So read the
  output, not only the exit status.

## Is it valid?

A contract is valid when the table has the row `Data contract is valid against ODCS v3.2.0` (or its own version)
marked `passed`, and there are no warnings.

- **That row is missing:** the file wasn't read as ODCS, even if the summary is green or only warns that "Data
  Contract Specification (DCS) contracts are auto-converted". Don't convert anything. Check for
  `kind: DataContract` and a released `apiVersion` with its `v`, such as `v3.2.0`. ODCS v2.x contracts get this
  warning too, because the CLI can't check them.
- **`unknown fields are ignored: 'nullable'`:** ODCS has no such field there. Use the standard's field (here
  `required: true`), or move it to `customProperties`. These warnings only appear once the schema errors are fixed,
  so run it again after each round of fixes.

## Messages that mislead

Most messages name the field and the mistake. These don't:

| Message | What it usually means | Fix |
| --- | --- | --- |
| `quality[0]: 'mustBe' is a required property` | an operator has a bad value, such as `mustBeBetween: [100]` or `mustBeLessThan: "5"`, or the rule has no operator | correct the value: a number, or two numbers for a range. Add an operator only if there is none |
| `validation errors for OpenDataContractStandard`, with a list of Python types | a value has the wrong type, often in an operator | find the field it names and correct its value |
| `{...} should not be valid under {'required': ['from']}` | a relationship on a column has `from` | delete `from`: the column is the source |
| `must match exactly one of 2 definitions, but matches several`, with `'from'` or `'to' is a required property` | a relationship on a table needs both | add both; use lists of equal length for a composite key |
| `36000 is not of type 'string'` | a time without quotes was read as a number | quote it: `"10:00:00"` |
| `properties.customer.properties.customer` | in a nested column, the path can repeat the parent's name | look for the mistake in all of the parent's columns |
| `id: '...' does not match '^[^\s.#/...]+$'` | the id contains a space or one of `. # / \ @ ! % & ^` | use `_` or `-` |

## What it doesn't catch

Check these yourself. All of them pass:

- a quality rule with neither `type` nor `metric`, for example only a `query`: it never runs. SQL rules need `type: sql`
- `mustBe` or `mustNotBe` with something other than a number, such as `mustBe: zero`
- `enum`, `synonyms`, `semanticType`, `deprecated` or a server's `encoding` in a contract older than v3.2.0
- an `enum` value that doesn't fit the column's `logicalType`
- a relationship to a table or column that isn't in the contract, or composite lists of different lengths
- deprecated fields: top-level `dataProduct`, `slaDefaultElement`, `rule` in a quality rule and `team` as a list
- a field that belongs to another server type, such as `stream` on a `local` server
- unknown fields inside a map's `key` or `value`
