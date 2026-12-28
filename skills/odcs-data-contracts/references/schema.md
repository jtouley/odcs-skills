<!--
Copyright 2026 Jason Touleyrou
SPDX-License-Identifier: Apache-2.0
-->

# The skeleton, tables and columns

Each section names the ODCS docs pages it summarises. They are copied unchanged into
[odcs-docs/](odcs-docs/), so you can look up a field that isn't here without a network.

Contents: [Skeleton](#skeleton) · [Schema](#schema) · [From a sample file](#from-a-sample-file) ·
[Type mapping](#type-mapping) · [Relationships](#relationships) · [Custom properties](#custom-properties)

## Skeleton

Docs: [fundamentals.md](odcs-docs/fundamentals.md)

Required at the top level: `apiVersion`, `kind`, `id`, `version`. Everything else is optional. That
includes `status`, which was required before v3.2.0.

```yaml
apiVersion: v3.2.0
kind: DataContract
id: orders-contract            # stable; a UUID or a readable slug
name: Orders
version: 1.0.0                 # the contract's own semver: bump major on breaking changes
status: draft                  # proposed | draft | active | deprecated | retired
domain: sales
description:
  purpose: What the data is for.
  usage: How consumers should use it.
  limitations: What it must not be used for, known gaps.
schema:
  - name: orders
    physicalName: orders
    physicalType: table
    description: One row per order.
    dataGranularityDescription: One row per order_id.
    properties:
      - name: order_id
        logicalType: string
        physicalType: varchar(36)
        description: Order identifier.
        primaryKey: true
        primaryKeyPosition: 1
        required: true
        unique: true
```

Name the file `<something>.odcs.yaml` so editors pick up the schema. Quote YAML strings that look like
other types (`'08:00'`, `'2024-01-01'`, `'yes'`), since ODCS expects strings there.

## Schema

Docs: [schema.md](odcs-docs/schema.md)

`schema` is a list of **objects** (tables, views, topics, files, API payloads); each has `properties`
(columns, fields), which can nest (`logicalType: object` with `properties`, or `array` with `items`).

Per object: `name` (required), `physicalName`, `businessName`, `physicalType` (`table`, `view`, `topic`,
`file`...), `description`, `dataGranularityDescription`, `quality`, `relationships`, `context`, `tags`.

Per property, the fields worth filling when the source says so:

| Field | From the source when... |
| --- | --- |
| `required: true` | `NOT NULL`, or a not_null test |
| `unique: true` | a unique constraint or test |
| `primaryKey` + `primaryKeyPosition` (1-based) | a primary key; composite keys number each column |
| `partitioned` + `partitionKeyPosition` | partition columns |
| `enum: [{value: a}, {value: b}]` | a CHECK/IN list, accepted_values test, or enum type; entries unique, at least one |
| `authoritativeDefinitions: [{url: ..., type: ...}]` | there is a link to a policy, definition or glossary; it also goes on objects and at the top level |
| `businessName` | the user or a glossary gives the name the business uses |
| `classification` | the user names a sensitivity level (`public`, `restricted`, `confidential`...) |
| `criticalDataElement: true` | the user says it's critical |
| `examples` | sample data, a few values |
| `logicalTypeOptions` | length, pattern, min/max, format the source states (see below) |
| `transformSourceObjects`, `transformLogic` | lineage the user gave you |
| `semanticType: measure` / `dimension` | semantic-layer use; a measure's aggregation goes in `transformLogic` |
| `deprecated: true` | a column kept for compatibility; say the replacement in `description` |
| `synonyms: [{synonym: ...}]` | alternative business names, for catalogs and natural-language tools |

`logicalTypeOptions` by type: string `minLength` `maxLength` `pattern` `format`; integer/number `minimum`
`maximum` `exclusiveMinimum` `exclusiveMaximum` `multipleOf` `format`; date/timestamp/time `format` (Java
DateTimeFormatter, e.g. `yyyy-MM-dd`) `minimum` `maximum`, timestamp/time `timezone` `defaultTimezone`;
array `minItems` `maxItems` `uniqueItems`; object `required` `minProperties` `maxProperties`; vector
`dimensions` (required) `elementType` `distanceMetric` `normalized` `embeddingModel` `embeddingModelVersion`.

Maps and vectors (v3.2.0):

```yaml
      - name: attributes
        logicalType: map
        physicalType: MAP<STRING, STRING>
        map:                     # required with logicalType: map; both key and value required
          key: {logicalType: string}
          value: {logicalType: string}
      - name: embedding
        logicalType: vector
        physicalType: ARRAY<FLOAT>
        logicalTypeOptions:
          dimensions: 1536       # required
          distanceMetric: cosine
```

## From a sample file

A CSV, a JSON payload or a few rows show what the data looked like once, not what the producer promises. A
column with no blanks in 200 rows may still be blank next month.

| The sample supports | It can't show, however clean it looks |
| --- | --- |
| column names, and a likely `logicalType` | `required`, `unique`, `primaryKey` |
| `examples`, unless the values are personal data | `enum`: there may be values that haven't turned up yet |
| | `logicalTypeOptions` limits (`minimum`, `maxLength`, `pattern`) and quality thresholds |

Write what's in the right-hand column only when something else backs it: the user, documentation, code that
enforces it, or an agreed contract for the same data. Otherwise leave it out and ask in your report, with what
you saw: "`plan` had only `free` and `pro` in 200 rows. Is that the full list?"

When you do write one, name it in your report with what backs it. "Follows the repository's conventions" hides
the part the user needs to check: "`plan` is an `enum` because the import job rejects unknown plans, but its two
values come only from the sample."

A CSV has no column types to copy, so leave `physicalType` out unless the user or the project says how the data
is stored.

## Type mapping

Docs: [schema.md](odcs-docs/schema.md)

Keep the source type verbatim in `physicalType`; choose `logicalType` by meaning:

| Source types | logicalType |
| --- | --- |
| char, varchar, text, string, uuid, enum types | `string` |
| smallint, int, integer, bigint, tinyint | `integer` |
| decimal, numeric, float, double, real, money | `number` |
| boolean, bool, bit(1) | `boolean` |
| date | `date` |
| timestamp, datetime, timestamptz, timestamp_ntz/ltz/tz | `timestamp` (`logicalTypeOptions.timezone: true` when it carries one) |
| time | `time` |
| struct, record, json/jsonb/variant with known fields | `object` with `properties` |
| array, list, repeated | `array` with `items` |
| map<k,v>, dictionary | `map` with a `map` block |
| fixed-length float array used for embeddings | `vector` with `dimensions` |
| binary, bytea, blob | `string` with `logicalTypeOptions.format: binary` (there is no binary logicalType) |
| json/variant with unknown shape | `object` (no properties) and say so in `description` |

A JSON or Avro schema keeps `required` somewhere else. In JSON Schema it's a list of names on the object, and a type of
`[string, "null"]` still allows nulls. In Avro, a union with `null` is optional and any other field is required.

## Relationships

Docs: [references.md](odcs-docs/references.md)

Foreign keys. On a property, give only `to` (the property itself is the `from`); at the object level give
both `from` and `to`. Both are strings for one column, or equal-length arrays for composite keys.

```yaml
schema:
  - name: orders
    relationships:                   # object level: from and to
      - from: [orders.tenant_id, orders.customer_id]
        to: [customers.tenant_id, customers.id]
    properties:
      - name: product_id
        logicalType: string
        relationships:               # property level: to only
          - to: products.id
```

`table.column` shorthand works for relationships only; elsewhere references use ids:
`schema/<object id>/properties/<property id>`.

## Custom properties

Docs: [custom-other-properties.md](odcs-docs/custom-other-properties.md)

Anything the standard doesn't cover (thresholds, policies, tool settings) goes in `customProperties`:

```yaml
customProperties:
  - property: refreshPolicy
    value: Full reload nightly.
    vendor: acme            # optional (v3.2.0): lowercase id of the tool or vendor it belongs to
```

`customProperties` is allowed at the top level and on most elements (objects, properties, quality rules,
SLA entries, servers).
