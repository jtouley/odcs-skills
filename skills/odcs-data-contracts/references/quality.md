<!--
Copyright 2026 Jason Touleyrou
SPDX-License-Identifier: Apache-2.0
-->

# Quality rules

Each section names the ODCS docs pages it summarises. They are copied unchanged into
[odcs-docs/](odcs-docs/), so you can look up a field that isn't here without a network.

Docs: [data-quality.md](odcs-docs/data-quality.md)

Rules go in a `quality` list on the object (table-level) or property (column-level). Four types:

```yaml
    quality:
      - type: text                     # a human-readable expectation, not executable yet
        description: Totals match the finance ledger at month end.
      - metric: rowCount               # library (type: library may be omitted when metric is set)
        mustBeGreaterThan: 0
      - metric: duplicateValues        # table-level compound uniqueness
        mustBe: 0
        arguments:
          properties: [tenant_id, order_id]
      - type: sql
        query: SELECT COUNT(*) FROM {object} WHERE amount < 0
        mustBe: 0
      - type: custom                   # a check that lives in another tool
        engine: dbt
        implementation: tests/orders_amount_positive.sql
```

Column-level library metrics: `nullValues`, `missingValues` (`arguments.missingValues: [null, '', 'N/A']`),
`invalidValues` (`arguments.validValues: [...]` or `arguments.pattern: '...'`), `duplicateValues`.
Table-level: `rowCount`, `duplicateValues` with `arguments.properties`.

Operators take numbers: `mustBe`, `mustNotBe`, `mustBeGreaterThan`, `mustBeGreaterOrEqualTo`,
`mustBeLessThan`, `mustBeLessOrEqualTo`, and two-element arrays `mustBeBetween: [min, max]`,
`mustNotBeBetween`. Optional on any rule: `id`, `name`, `description`, `dimension` (`accuracy`,
`completeness`, `conformity`, `consistency`, `coverage`, `timeliness`, `uniqueness`), `severity`,
`businessImpact`, `unit` (`rows`, `percent`), `scheduler` + `schedule`.

In SQL, `{object}` and `{property}` stand for the current table and column (per the data-quality page).
Write the query in the dialect of the contract's server.

A rule may carry several operators at once (e.g. `mustBeGreaterThan: 0` with `mustBeLessThan: 100`). Copies
of the schema from before the 2026-10-29 snapshot reject that, so `mustBeBetween` is the portable way to
express a range.
