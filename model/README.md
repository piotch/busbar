# Busbar model

The rebuilt model described in [docs/model.md](../docs/model.md).

| Folder | What it holds |
|---|---|
| `def.ttl` | The few local terms the model needs |
| `series.ttl` | The series we keep, how the build reads their files, publisher dates we know to be wrong, and the dataset each comes from in its publisher's catalogue (`dct:source`). Edit this to rename or regroup series. Read by the build, not published as is |
| `files.ttl` | Every file we hold, under its series: name, media type, size, checksum, dates, source URL; and files we know by checksum only. Read by the build |
| `ecr-columns.ttl` | The ECR columns whose meaning we know: concept, datatype and unit (matched on letters and digits only). Read by the build |
| `build.py` | Builds `data/` from `series.ttl`, `files.ttl`, `ecr-columns.ttl` and the bucket |
| `data/` | The real graph. `reference.ttl` (publishers, licence areas, and the catalogues the collector observes, with how it reads each), `bridge.ttl`, `grid.ttl`, `findings.ttl` and `replacements.ttl` are hand-written; the rest is generated, with a `build-report.json` |
| `findings.py` | Writes [docs/producer-findings.md](../docs/producer-findings.md) from `data/findings.ttl` |
| `data/private/` | Where files are held, and a local cache of their bytes. Generated, git-ignored, never published |
| `sample/` | A small hand-written graph used to explain and test the model |
| `questions/` | The questions as SPARQL |
| `*/expected/` | The expected answer to each question, for that folder's data |
| `rules/` | The decisions as checks. Each returns violations; the expected answer is none |

Build the real graph, then run the checks on both folders, from the repository root:

```bash
uv run --extra s3 python model/build.py            # needs bucket access, nothing else
uv run python -m unittest tests.test_model -v
uv run python model/findings.py                    # after editing data/findings.ttl
```

The real-data checks are skipped when `data/` has not been built.

## The archive

Files we hold are stored in the bucket under `archive/sha256/<sha256>.<ext>`: the
path depends only on the bytes, so a file is stored once, whatever it is. What it
is (series, edition, original name) is in the graph; the original file name and
source URL are also kept as object metadata. A copy counts as held only once it
has been read back and its checksum matched (`def:verifiedAt`).

`files.ttl` lists every file in the archive under its series (`def:archiveFile`), with
the dates we recorded when it was downloaded (the publisher's date: HTTP `Last-Modified`,
catalogue metadata; and the date we first had it), which are not in the archive objects.
The build reads only this list and the bucket, and caches the bytes it reads in
`data/private/cache/`, checked by checksum.

New files come in through `files.ttl` and the archive together. For files downloaded by
Tour, a separate project, `ops/tour_import.py` does both: it finds what `files.ttl` does
not list yet, stores it in the bucket, checks the stored copy and adds it to the list
(`--apply`; without it, it only reports). `ops/tour-items.ttl` says which series each
Tour item feeds. Nothing else in Busbar reads Tour.

The expected answers for `data/` are derived without the SPARQL queries, so the tests
check that the queries say what we mean: `data/expected/derive.py` walks the graph in
Python (Q1, Q3, Q4, Q5) and `data/expected/derive_q2.py` reads the bucket's raw catalogue
observations (Q2). Rerun both after a rebuild, and review the differences.

## How editions are identified

- LTDS CIM: by cycle and version when a file name follows the LTDS rule
  (`LTDS_<area>_<year>-<period>_..._v<n>`), otherwise by date.
- Other files: by the publisher's date; else a month in the file name
  (`ecr-september-2026`); else the date we first had the file (`def:firstSeen`).
- Files of one series with the same date form one edition with several files.
  Unless two share a name (a same-day re-publication): then each file whose name repeats
  is its own edition, keyed by the publisher's time (`2026-11-30T1716`) or the order we saw
  them (`2026-11-30-2`), and the other files of that day (a manual) join the latest one.
- A series replaced by others (`dct:isReplacedBy`, in `data/replacements.ttl`) has no latest edition.
- A CIM file belongs to the case and profile it declares, not the one its name suggests.

In the expected CSVs, `https://busbar.example/id/` is left out and common
prefixes are shortened (`cim:`, `gb:`, `def:`).
