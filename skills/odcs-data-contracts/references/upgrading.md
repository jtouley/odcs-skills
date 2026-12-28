<!--
Copyright 2026 Jason Touleyrou
SPDX-License-Identifier: Apache-2.0
-->

# Upgrading older contracts

- **v3.0/v3.1 → v3.2.0:** set `apiVersion: v3.2.0`; nothing breaks. Then consider `enum` instead of an
  `invalidValues` list, `team: {members: [...]}` instead of a list, and dropping `dataProduct` (link from
  the ODPS data product instead). Validate.
- **v2.x → v3:** a breaking redesign. Rebuild section by section against the docs rather than renaming keys
  blindly, and validate as you go. The main renames:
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
