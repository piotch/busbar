# Publication model pilot: periodic ECR workbooks and multi-file LTDS CIM

[Issue #41](https://github.com/piotch/busbar/issues/41) tests the documentary
model, not the electrical semantics of the payloads. The two worked examples
use public publisher files. The checked-in edition RDF is generated; no data
rows, workbooks, ZIPs or network payloads are committed.

## Conventions

| Level | What it identifies | Evidence/model |
| --- | --- | --- |
| Series | The publisher dataset or selected scope followed over time | `dcat:DatasetSeries`, `pub:tracksSourceDataset` targets the exact publisher dataset IRI |
| Edition | One logical release of that scope | `dcat:Dataset`, `dcat:inSeries`; a period or a documented release key, not a hash. `dcat:first`, `dcat:last` and `dcat:prev` order **our recorded** editions. |
| Distribution | A way the publisher delivers an edition | `dcat:distribution`, `dcat:downloadURL`, `dcat:mediaType`. A rolling/reused URL is not a file identity. |
| File artifact | Bytes at a recorded occurrence, whether downloaded or included in an archive | `pub:artifact` from the distribution, `dct:format`, `pub:byteSize`, SHA-256 and `prov:wasDerivedFrom`. The root artifact records retrieval with `prov:generatedAtTime`. |
| Archive member | A file (possibly another ZIP) inside its immediate parent | `pub:archiveMember`, relative POSIX `pub:memberPath`, and `prov:wasDerivedFrom` to the parent. Its IRI is scoped by the parent plus its percent-encoded member path. Directories aren't file artifacts. |

Checksums identify byte content, not releases or occurrences. A file of the
same name in two case ZIPs still has two occurrence IRIs, even if the content
hashes are identical. Use `pub:artifact/pub:archiveMember*` from a distribution
to walk its physical package tree; members are not alternative distributions.

`dct:issued` is for a publisher issuance date when known. It is not filled from
a filename, a model header, an HTTP timestamp or our observation date. This
pilot records the NGED resource `dct:modified` separately from retrieval and
from the CIM scenario and model generation times. Each verified NPG workbook
has separate `dct:conformsTo` links for workbook layout and the selected
worksheet columns. `pub:declaredProfile` on CIM XML points to the exact
versioned IRI in its own `Model.profile` header; it is not a claim of
independently verified conformance.

The existing [ENWL rolling CSV model](series-and-editions.md) is still valid:
its edition distribution carries the file metadata directly. Its existing
edition IDs, triples and CSVW validation are unchanged. The explicit artifact
form is validated separately in `shapes/publication-artifacts.ttl`. The only
collection change is opt-in via `pub:rollingCsvCapture true`; recognizing a
catalogue link does not make an XLSX or CIM series eligible for the CSV workflow.

The curated catalogue lists each of these three series once, under its reviewed
IRI. The superseded `enwl.ecr`, `npg.ecr` and `nged.cim.emids` prototype
series and their edition records were removed from the active catalogue, not
merged into the verified records or asserted to be equivalent. The earlier
model remains in Git history. Raw publisher snapshots and unrelated catalogue
entries are unchanged.

## Northern Powergrid ECR: two monthly workbooks

The [1 MW and Over catalogue entry](https://northernpowergrid.opendatasoft.com/explore/dataset/embedded-capacity-register/)
listed **ECR September 2026.xlsx** and **ECR October 2026.xlsx** as distinct
alternative exports, both described as using the DCUSA ECR template. The
September and October labels identify edition periods, not precise release
dates; the files were listed by the October 29 catalogue capture. The listing
and HTTP headers did not give a per-workbook issuance date or DCUSA template
revision. Both workbooks contain the ≥1 MW register, but also other sheets
(including `<1 MW` and DSR registers). The example records each complete workbook
as offered; it does not treat the sheets or OOXML internals as individual
publisher downloads.

Both direct download URLs, SHA-256 values, retrieval timestamps and the ordered
sheet names are pinned in [editions.json](../examples/publication-model/editions.json).
The generated [ECR editions](../editions/grid/uk/dno/npg/ecr.ttl) link to two
Busbar schema versions, not to a claimed publisher schema revision:

- [Workbook layout v1](../definitions/grid/uk/dno/npg/schemas/ecr-workbook.ttl):
  the ordered sheet names.
- [Worksheet column schema v1](../definitions/grid/uk/dno/npg/schemas/ecr-register.ttl):
  the `Register Part 1 - ≥1MW` sheet, with grouped headings in row 1, the actual
  column titles in row 2, and data from row 3. It checks ten selected columns by
  header name (in any order); other sheets and columns are not validated.
  Dates and numbers must be native Excel cells. Blank cells and the observed
  `Data Not Applicable` / `Data Not Available` markers count as missing, which
  is permitted only for optional columns. Formula and Excel error cells in
  checked columns fail the check; the reader does not evaluate formulas.

Both pinned workbooks passed: September had **935 data rows**, October **934**.
The check reports issue counts without cell values. A pass is not a data quality
assessment or a claim that the workbook meets every DCUSA template rule.
To check a workbook against this schema directly:

```bash
uv run --locked busbar check-edition captures/publication-examples/ecr_october_2026_xlsx.xlsx \
  --schema https://busbar.example/id/grid/uk/dno/npg/schemas/ecr-register/v1
```

## NGED LTDS CIM: one multi-file edition

The [NGED catalogue entry](https://connecteddata.nationalgrid.co.uk/dataset/ltds-common-information-model)
covers four licence areas. The pilot follows **East Midlands** only, for one
logical release with three complementary modelling cases. The public
[East Midlands ZIP](https://connecteddata.nationalgrid.co.uk/dataset/7367f8a5-7714-4647-84db-dc35119bea78/resource/2ef4b5ac-3e57-4f84-a376-9014c146c1de/download/emids.zip)
contains three nested ZIPs under `EMIDS/`:

| Inner ZIP (all named `LTDS_EMIDS_2026-02_*_v1.0.zip`) | XML members | Scenario time in headers |
| --- | --- | --- |
| `FaultLevel_Existing` | `EQ.xml`, `SC.xml`, `SCR.xml` | 2026-10-15 UTC |
| `SystemCapacity_Existing` | `EQ.xml`, `SYSCAP.xml` | 2026-10-15 UTC |
| `SystemCapacity_FY2026to2027` | `EQ.xml`, `SYSCAP.xml` | 2027-04-01 UTC |

The current CIM XML headers give these versions: `Equipment/7.0`,
`ShortCircuit/3.0`, `ShortCircuitResult/3.0`, and `SYSCAP/5.0`, all under
`http://ofgem.gov.uk/ns/CIM/LTDS/`. The XML headers show a *model* version of
`1.0` and model creation on 2026-11-14; neither is the profile version nor the
publication date. The two existing cases contain identical `EQ.xml` bytes;
the future case's `EQ.xml` is different. All three occurrences are identifiable
in the [generated CIM RDF](../editions/grid/uk/dno/nged/ltds-cim-east-midlands.ttl).

**Why only one verified CIM edition?** The October 29 DCAT snapshot lists the
same resource URL with size **11,166,470 bytes** and a May 28, 2026 modification
stamp. The [publisher's CKAN record](https://connecteddata.nationalgrid.co.uk/api/3/action/package_show?id=ltds-common-information-model),
the December 15 DCAT snapshot, and the December 15 download instead identify a
**10,354,220-byte** resource. The HTTP response's `Last-Modified` was
`2026-11-30T15:01:23Z`. [NGED's publication notes](https://connecteddata.nationalgrid.co.uk/dataset/7367f8a5-7714-4647-84db-dc35119bea78/resource/ffefe324-b081-4382-9378-aa884bbf3728/download/nged-ltds-cim-stage-2-supplementary-publication-notes.pdf)
discuss the May Stage 2 publication and the November 2026 update. The latest
public CKAN listing provides only one ZIP per area; neither it nor the local
catalogue archive exposes the older payload. The October listing is evidence
for older metadata, not a second retrievable edition or evidence for the
current bytes. The stable CKAN resource creation date (`2025-12-03`) is not
an issuance date for the refreshed bytes. The Busbar release key
`2026-11-refresh` distinguishes this refresh from the `2026-02` string inside
the member names. Other areas and scenarios were not substituted for editions.

## Reproduce the edition records

From the repository root, download the manifest URLs into an ignored local
folder, then check the generated RDF. If a publisher replaces a download,
the checksum check rejects it; use the original matching file to reproduce the
record rather than overwriting the historical hash. The capture timestamps in
the manifest describe the original retrieval, not a later reproduction.

```bash
uv run --locked python - <<'PY'
import json
from pathlib import Path
import subprocess

output = Path('captures/publication-examples')
output.mkdir(parents=True, exist_ok=True)
for group in json.loads(Path('examples/publication-model/editions.json').read_text()):
    for edition in group['editions']:
        file = output / edition['file']
        if not file.exists():
            subprocess.run(['curl', '-fLsS', '--max-time', '60', '--max-filesize',
                            '30000000', '-o', str(file), edition['url']], check=True)
PY
uv run --locked python examples/publication-model/record_editions.py
uv run --locked busbar capture --validate-only
```

Use `--write` to regenerate the Turtle explicitly. An NPG artifact records both
conformance links only after the layout and the worksheet checks pass. The
reproduction script only handles the pinned examples. It doesn't download or
extract to disk, validate CIM payloads, run in acquisition jobs, or support
historical corpus ingestion.

## Archived catalogue joins

The checked-in [SPARQL query](../queries/tracked-series-in-observation.rq)
uses the actual series declarations and does exact RDF-term joins to publisher
`dcat:dataset` members in the nominated observation graphs. It does not infer
identity from a slug, redirect, title, or normalized URL. The NGED slug-to-UUID
mapping is [declared explicitly](../definitions/grid/uk/dno/nged/series.ttl) as a
`dcat:landingPage` link to the slug, based on the CKAN `package_show` response
for the slug (`name: ltds-common-information-model`,
`id: 7367f8a5-7714-4647-84db-dc35119bea78`). `pub:tracksSourceDataset` targets
that exact UUID IRI, which was independently present in both captured RDF
snapshots. ENWL and NPG use the dataset-page IRI as published in their RDF.

| Series | Observation ID | Observed date (UTC) | Result |
| --- | --- | --- | --- |
| ENWL ECR | `abf495a0-6bb8-40fa-972c-d3c055f1917d` | 2026-10-29 | Exact match |
| NPG ECR | `59758962-1ae7-449a-b81e-077721f1b874` | 2026-10-29 | Exact match |
| NGED East Midlands LTDS CIM | `a8b7725b-3f9e-4493-be31-7925fca32bf5` | 2026-10-29 | Exact match |
| NGED East Midlands LTDS CIM | `bd0cf2e5-c3c5-423b-aea4-5fddf02f4942` | 2026-12-15 | Exact match |

Full series, graph and dataset IRIs are in the
[query results](../examples/publication-model/catalogue-results.tsv), and
catalogue response hashes are in [the pins](../examples/publication-model/catalogue_checks.json).
There were no missing observations, failed captures or unresolved dataset IRIs
among these four checks. The unavailable older NGED ZIP is a separate artifact
availability gap, not a catalogue-link failure.

Anyone can rerun the join against the small, faithful [RDF excerpts](../examples/publication-model/catalogue-excerpts.trig)
selected from the original named graphs. They are **not** complete catalogue
snapshots and should not be used to infer that an unrelated dataset was absent.

```bash
uv run --locked python examples/publication-model/check_catalogue_links.py
```

For full verification, locate the original observation manifests by the IDs
in the table, along with their original capture objects, and pass each
manifest path with `--observation` to the same command. The runner checks the
pinned capture hashes and uses the `build-observations` logic, which checks the
original artifact bytes and builds the full named graphs. To regenerate the
public excerpts, also pass `--write-excerpt`. A fresh live catalogue fetch is
not a substitute for the pinned observations. The query distinguishes
`missing-observation`, `wrong-catalogue`, `failed-observation`,
`missing-snapshot-catalogue` (no catalogue in the observation named graph), and
`unresolved-dataset` (a snapshot catalogue exists but the exact dataset member
cannot be joined).

## Follow-on: Northern Powergrid Northeast LTDS CIM

The [Blyth pilot](npg-blyth-ltds-conformance.md) uses the same documentary
model for a verified edition, two selected cases inside its download, and the
publisher's supporting document. It additionally links a Tier 1 file-presence
and SHACL assessment to the exact archive members. Unlike the original
NGED publication-model example, it actually runs payload conformance.
