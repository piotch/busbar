# Busbar model

The rebuilt model described in [docs/model.md](../docs/model.md).

| Folder | What it holds |
|---|---|
| `def.ttl` | The few local terms the model needs |
| `sources.ttl` | Each series and where its files come from: Tour items, files held only in our archive, publisher dates we know to be wrong. Edit this to rename or regroup series. Read by the build, not published as is |
| `ecr-columns.csv` | ECR column names and the concept, datatype and unit each carries (matched on letters and digits only) |
| `known-not-held.csv` | Files we know by checksum and header but do not hold |
| `build.py` | Builds `data/` from the sources; `--upload` archives held files in the bucket |
| `data/` | The real graph. `reference.ttl`, `bridge.ttl`, `grid.ttl`, `findings.ttl` and `replacements.ttl` are hand-written; the rest is generated, with a `build-report.json` |
| `findings.py` | Writes [docs/producer-findings.md](../docs/producer-findings.md) from `data/findings.ttl` |
| `data/private/` | Where files are held. Generated, git-ignored, never published |
| `sample/` | A small hand-written graph used to explain and test the model |
| `questions/` | The questions as SPARQL |
| `*/expected/` | The expected answer to each question, for that folder's data |
| `rules/` | The decisions as checks. Each returns violations; the expected answer is none |

Build the real graph, then run the checks on both folders, from the repository root:

```bash
uv run --extra s3 python model/build.py            # add --upload to archive new files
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

Files that are not in Tour exist only in the archive. `sources.ttl` lists them under
their series (`def:archiveFile`), with the publisher dates we recorded at download time
(HTTP `Last-Modified`, NGED's CKAN metadata), which are not in the archive objects.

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
