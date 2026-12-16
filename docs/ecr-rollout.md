# First recorded ECR editions for all six DNOs

This archive-first rollout adds one recorded CSV for each DNO that did not
already have an edition in the current series/edition notation. The existing
ENWL CSV and NPG monthly Excel editions are unchanged. It does not backfill
other releases, start live collection, or cover every register part.

| DNO | Recorded scope and edition | Selected structural checks |
| --- | --- | --- |
| Electricity North West | Part 2 (1 MW and above), 2026-10-20 CSV | Existing CSVW schema |
| Northern Powergrid | September and October 2026 monthly workbooks | Existing workbook layout and ≥1 MW worksheet checks |
| National Grid Electricity Distribution | December 2026 ECR CSV | Pass, 7,495 rows |
| SP Energy Networks | ECR (>1 MW as titled by the publisher), 2026-11-30 CSV | Pass, 866 rows |
| SSEN Distribution | Part 1 (1 MW as titled by the publisher), November 2026 CSV | Not met: 11 of 1,318 rows have non-decimal values in the connection voltage column |
| UK Power Networks | Part 2 (1 MW and above), 2026-11-13 CSV | Pass, 1,028 rows |

The four new versioned CSVW schemas each check ten selected columns, not
all fields or the electrical semantics of the registers. NGED and SSEN are
comma-delimited; SPEN and UKPN are semicolon-delimited. An archived file
remains a recorded edition even if a check fails; only passing artifacts
receive `dct:conformsTo`. No claim about the SSEN coordinate issue ([#39]) or
SPEN project identifiers ([#36]) follows from these checks.

## Provenance and reproduction

The four new files came from Tour's local Inventory archive. The bytes were
matched to the original InventoryFile SHA-256 values; the
[pinned manifest](../examples/publication-model/ecr-rollout.json) contains the
publisher download URL, hash and original retrieval timestamp for each file.
The named publisher months identify the NGED and SSEN editions; the publisher
update dates distinguish the observed SPEN and UKPN exports. Modification
stamps are recorded on distributions, without assuming an issuance date or
adding a timezone where the publisher supplied none. Retrieval times are the
UTC values from Tour's inventory, not the time the RDF was generated.

The `pub:tracksSourceDataset` IRIs are exact `dcat:dataset` members in these
archived publisher observations: NGED `a8b7725b-3f9e-4493-be31-7925fca32bf5`,
SPEN `bc9efcb8-3482-465a-a9d8-fc714c61d3b6`, SSEN
`1c60d5da-5d09-4ddf-ba8a-d774ea45e1b1`, UKPN
`44c2c6d9-ae3e-4754-9b44-9ecb812b708f`. In particular, SSEN's dataset IRI
uses `data.ssen.co.uk`, not the `data-api.ssen.co.uk` download host.
Older prototype catalogue records are retained for reference but are not
linked as curated series or asserted equivalent to the reviewed records.

To verify the checked-in RDF, make private copies of the four matching files
under the manifest's `file` names in the ignored `captures/ecr-rollout/`
directory, then run:

```sh
uv run --locked python examples/publication-model/record_editions.py \
  --manifest examples/publication-model/ecr-rollout.json \
  --downloads captures/ecr-rollout
```

Use `--write` to regenerate explicitly. The recorder rejects bytes that do
not match the manifest, validates the RDF, and reports only row counts and
pass/fail. A later export at the same URL is not a stand-in for the archived
bytes. No source rows, credentials or private storage paths are checked in.

[#39]: https://github.com/piotch/busbar/issues/39
[#36]: https://github.com/piotch/busbar/issues/36
