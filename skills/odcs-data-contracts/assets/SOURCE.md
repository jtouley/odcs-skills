# Where the schema and the docs come from

`packaged-odcs-json-schema-v3.2.0.json` is an unchanged copy of `schema/odcs-json-schema-v3.2.0.json` from
[open-data-contract-standard](https://github.com/bitol-io/open-data-contract-standard), at commit
`c1708cd791e339e882675e427332998f1d67860f` (2026-12-07). It is part of ODCS, by the Bitol project, and is
licensed under Apache-2.0.

`scripts/validate_contract.py` uses it only when the project has no schema and none can be downloaded. When
the standard changes, a weekly check opens an issue in the odcs-skills repository; copy the new file here and
update the commit above.

The pages in `references/odcs-docs/` here, and in the `odcs-context` skill, are unchanged copies of `docs/*.md` from
the same repository, at commit `d0a71fdc6da6731b0418ed24abd187aaffb99057` (its `main` on 2026-12-28), under the
same licence. Their images and links to examples weren't copied. Don't edit them here.
