# Engineering schemas

The selector validates every committed registry before planning work. See the registry rules in
[selection](../../docs/selection.md). The command-line tools validate source inventory entries, complete file
and part identities, requirement IDs, evidence hashes and owner approval record identities. A change to a schema
is a verification policy change. Keep report compatibility explicit when incrementing a schema version.

[Source manifest](source-manifest.schema.json) documents the inventory consumed by the CLI. Its file list
uses source-relative paths. Historical archives may contain an intact original or a checksum-bound list of
Git parts. Check the exact source bytes in addition to structure.
