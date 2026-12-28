<!--
Copyright 2026 Jason Touleyrou
SPDX-License-Identifier: Apache-2.0
-->

# Upgrading older contracts

## Only in v3.2.0

In a contract that stays on an older version, don't use `context`, `enum`, `synonyms`, `semanticType`, `deprecated`,
`vendor` on a custom property, `encoding` on a server, the logical types `map` and `vector`, or a variable as a
`port`. Newer server types, such as `iceberg` and `hana`, are missing too. `datacontract lint` rejects only some
of them, so check for them yourself. If the user needs one, offer to upgrade.

## Steps

- **v3.1 → v3.2.0:** set `apiVersion: v3.2.0` and validate; v3.2.0 only adds to v3.1. Then consider `enum` instead
  of an `invalidValues` list, `team: {members: [...]}` instead of a list, and dropping `dataProduct` (link from the
  ODPS data product instead).
- **v3.0 → v3.2.0:** the same, but v3.1 made the schema stricter, so a valid v3.0 contract can fail:
  - Library rules need `metric` in place of `rule`, and a comparison such as `mustBe: 0`. `rowCount` keeps its name,
    and `duplicateCount` is now `duplicateValues`. `validValues` is now `invalidValues`, with the list in
    `arguments.validValues` and `mustBe: 0`. Any other rule name was a tool's own: make it `type: custom`, or the
    metric that means the same.
  - `exclusiveMinimum` and `exclusiveMaximum` are the limit itself, not `true`: `minimum: 0` with
    `exclusiveMinimum: true` becomes `exclusiveMinimum: 0`.
  - Keys the standard doesn't define are errors in most sections. Move them to `customProperties`.
- **v2.x → v3:** a breaking redesign. Rebuild section by section against the docs rather than renaming keys
  blindly, and run `datacontract lint` as you go. It can't check the v2.x original. The main renames:
  - `uuid` → `id`; `dataset` → `schema`; `dataset[].table` → `schema[].name`; `dataGranularity` →
    `dataGranularityDescription`; `columns` → `properties`; `columns[].column` → `properties[].name`.
  - `isPrimaryKey` → `primaryKey`; `isUnique` → `unique`; `isNullable: false` → `required: true` (the sense
    flips); `partitionStatus` → `partitioned`; `clusterStatus`/`clusterKeyPosition` have no v3 field (keep
    them as `customProperties` if they matter); `sampleValues` → `examples`;
    `criticalDataElementStatus` → `criticalDataElement`; `encryptedColumnName` → `encryptedName`;
    `transformSourceTables` → `transformSourceObjects`.
  - `stakeholders` → `team`; `slaDefaultColumn` → `element` on each SLA entry; top-level connection fields
    (`server`, `database`, `driver`, `username`, `password`...) → a `servers` entry, with secrets as
    `${VARS}`.
  - Quality: v2 rules (`code`, `toolName`, `toolRuleName`, `templateName`) become `type: custom` with
    `engine` and `implementation`, or a library `metric` with an operator when the intent is a standard
    metric.
