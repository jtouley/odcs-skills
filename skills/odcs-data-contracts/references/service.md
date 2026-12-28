<!--
Copyright 2026 Jason Touleyrou
SPDX-License-Identifier: Apache-2.0
-->

# SLAs, servers, price and people

Each section names the ODCS docs pages it summarises. They are copied unchanged into
[odcs-docs/](odcs-docs/), so you can look up a field that isn't here without a network.

## SLA

Docs: [service-level-agreement.md](odcs-docs/service-level-agreement.md)

```yaml
slaProperties:
  - property: latency      # availability, throughput, errorRate, generalAvailability, endOfSupport,
    value: 4               # endOfLife, retention, frequency, latency, timeToDetect, timeToNotify, timeToRepair
    unit: d
    element: orders.updated_at
  - property: frequency
    value: 1
    unit: d
```

`property` and `value` are required per entry. Only include SLAs the producer actually commits to.

## Servers

Docs: [infrastructure-servers.md](odcs-docs/infrastructure-servers.md), [variables.md](odcs-docs/variables.md)

Each server needs `server` (an identifier) and `type`, plus the type's own required fields (e.g.
`postgresql` needs `host`, `port`, `database`, `schema`; `snowflake` needs `account`, `database`,
`schema`; `s3` needs `location`; `iceberg` needs `catalog` and `catalogUrl`; `bigquery` needs `project` and
`dataset`). Look the type up in the docs page above, and the validator will name any
missing field. Use variables for anything environment-specific:

```yaml
servers:
  - server: prod
    type: postgresql
    environment: prod
    host: ${DB_HOST}
    port: 5432
    database: ${DB_NAME:-orders}
    schema: public
```

Variables are allowed in string fields. `port` accepts an integer or a string, so `port: ${DB_PORT}` is
fine; integer-only fields such as `primaryKeyPosition` or `partitionKeyPosition` can't hold `${...}`.

## Price

Docs: [pricing.md](odcs-docs/pricing.md)

What consumers pay for the data, inside the company or outside it:

```yaml
price:
  priceAmount: 9.95
  priceCurrency: USD
  priceUnit: month               # what one price buys: a month, a gigabyte...
```

## Team, support, roles

Docs: [team.md](odcs-docs/team.md), [support-communication-channels.md](odcs-docs/support-communication-channels.md), [roles.md](odcs-docs/roles.md)

```yaml
team:
  name: Orders team
  members:
    - username: jdoe
      role: owner
support:
  - channel: '#orders-data'
    tool: slack
    url: https://example.slack.com/archives/C0000000
roles:
  - role: orders_reader
    access: read
    firstLevelApprovers: Orders team
```

`team` as a bare list is the deprecated pre-v3.1 form. Only fill these from what the user tells you.
