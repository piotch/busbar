# Working with Busbar

## Start here

Read `README.md` and `model/README.md` for the repository structure
and publication model.

## Finding data

- `model/series.ttl`: series definitions and publisher relationships.
- `model/files.ttl`: archived original packages, names, source URLs,
  dates and SHA-256 checksums.
- `model/data/documents.ttl`: edition and file metadata, when available.
- `model/data/findings.ttl`: structured producer findings.
- `docs/producer-findings.md`: readable, generated producer findings.

Distinguish held snapshots from latest publisher releases, and
publication dates from first-seen dates. Consult relevant findings
before interpreting selected files.

## Accessing originals

Original data is stored in an S3-compatible bucket, not in Git:
`archive/sha256/<sha256>.<ext>`.

See `.env.example` for connection settings. Repository access does
not imply bucket access.

- Never display credentials or ask users to paste them into chat.
- Test read access with a HEAD request against a known archive object.
- Report missing configuration or dependencies; don't install
  dependencies automatically.
- Download only the requested originals. Ask for clarification
  when the selection is ambiguous.
- Verify recorded SHA-256 checksums before extraction; stop on mismatch.
- Archives may contain nested ZIPs and duplicate XML.
- Extract safely, preventing path traversal and unintended overwrites.
- Report package identities, checksums and final local paths.

Use `captures/cim-downloads/` for CIM downloads unless otherwise requested.

## Scope and safety

Unless explicitly requested:
- Don't rebuild the graph or modify catalogue metadata.
- Don't write to the bucket.
- Don't substitute derived Parquet for original files.
- Don't replace recorded editions with newer publisher downloads.

Use `conformance/ltds/` when the task concerns validation or
conformance, not as the primary file inventory.
