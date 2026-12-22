# The Busbar model on one page

**Status: decisions 1 to 9 settled (December 2026). Implemented in [model/](../model/README.md) on the real archive. The earlier model was removed in December 2026; its CIM/LTDS notes are kept in [reference/](reference/README.md).**

## What Busbar is for

Busbar links two things that are usually described separately:

- **the grid**: the objects of the electricity network and what we know about them;
- **the documents**: the files DNOs publish about the grid, and the copies we keep.

Once the link exists, we can ask questions about either side, or across both:

- "Which second editions of CIM files do we hold?"
- "What changed in the DNO catalogues this week?"
- "Which files do I need to build a good substation table?"
- "Which files do I need to build a pandapower model of area X?"

## The model: two layers and one bridge

```mermaid
flowchart LR
  subgraph G[Grid layer: what exists]
    C[Concepts<br/>CIM/LTDS terms, or Busbar terms where CIM has none]
    V[Views<br/>e.g. substation table, pandapower model:<br/>the concepts a use needs]
    V -- needs --> C
  end
  subgraph B[Bridge: what carries what]
    S[File schema<br/>a table layout or a CIM profile]
  end
  subgraph D[Document layer: what is published and what we hold]
    SE[Series] --> E[Edition] --> F[File] --> CP[Copy]
    O[Catalogue observation<br/>latest capture] -- lists --> PD[Publisher's dataset]
    SE -- source --> PD
  end
  S -- carries --> C
  F -- conforms to --> S
```

The bridge is **the only place where the two layers meet**. Every question that spans both layers goes through it.

## Document layer

| Term | Meaning | Example |
|---|---|---|
| **Series** | A dataset a publisher releases repeatedly | ENWL Embedded Capacity Register |
| **Edition** | One release of a series | ENWL ECR updated on 2026-10-20 |
| **File** | One file of an edition, identified by its bytes (SHA-256) | `sha256:80c56d1b…` |
| **Copy** | Where we hold a file: the bucket archive | `s3://busbar/archive/sha256/…` |
| **Catalogue observation** | What a DNO catalogue listed when we looked | The NPG catalogue as captured on a given day |

Rules:

- Knowing an edition is not the same as holding its file. We hold a file only when a copy is recorded **and** has been checked.
- Copying a file to another location adds a copy. It does not create a new edition or a new file.
- An observation is not an edition. One observation can show several editions, and many observations can show the same one.
- A series names the dataset it comes from in its publisher's catalogue (`dct:source`), when we have evidence for it. A series without one is not a problem: many are published outside the catalogue.

Standard terms: `dcat:DatasetSeries`, `dcat:Dataset` (edition), `dcat:Distribution` with `spdx:checksum` (file). Copies and observations are the only local terms.

## Grid layer

- **Use the CIM/LTDS term wherever one exists**, unchanged (`cim:Substation`, `lt:GridSupplyPoint`).
- **Create a Busbar term only where CIM has nothing**, for example ECR projects. Busbar terms use one namespace and are linked to the nearest CIM term with `skos:closeMatch` or `skos:broadMatch`, plus a short note explaining the link. We never claim two terms are equivalent on the strength of their names alone.
- **A view is a list of the concepts a use needs.** "A good substation table" and "a pandapower model" are views, not ontologies. Views are where consumers set the standard: they say what a useful release must contain, and the bridge shows which publications meet it.

## Bridge

- A **file** conforms to a schema (`dct:conformsTo`). It is the file, not the series, because a publisher can change the layout between editions, and the files of one CIM edition (`EQ.xml`, `SC.xml`, …) each follow a different profile.
- A schema **carries** concepts:
  - for tables: each column names the concept it carries (`csvw:Column` with `dct:subject`), as the ENWL ECR schema already does;
  - for CIM: the profile (EQ, SSH, …) names the CIM classes it carries (`dct:subject`), using the official LTDS profile IRIs.
- Data-quality checks attach to schemas. Every series in scope gets one, so coverage becomes visible.

The questions and these rules are executable: see [model/](../model/README.md).

## Identifiers

One hierarchy, as in a unified namespace (UNS). Each level is the child of the one above. The type of a thing is stated in its RDF type, not in its path.

```text
uk/dno/enwl                                                      publisher
uk/dno/enwl/ecr                                                  series
uk/dno/enwl/ecr/2026-10-20                                       edition
uk/dno/enwl/ecr/2026-10-20/csv                                   file of that edition
uk/dno/nged/ltds-cim/emids/fault-level-existing                  series: one per licence area and case
uk/dno/nged/ltds-cim/emids/fault-level-existing/2026-02-v1       edition: cycle and version
uk/dno/nged/ltds-cim/emids/fault-level-existing/2026-02-v1/eq    file: EQ.xml in that zip
uk/dno/nged/ltds-cim/emids/system-capacity-future-year-1         series; its FY years go in dct:temporal
```

**Edition keys.** Use the publisher's own release label where one exists: for LTDS CIM, cycle and version (`2026-02-v1`). Otherwise use the release date (`2026-10-20`), or the date we first saw the release when the publisher's date is missing or not credible, and record which of the two it is.

**LTDS CIM series.** One series per licence area and case, because the LTDS version number counts per case zip. A correction to one case is the next edition of that series only. "All of the November 2026 LTDS" is a query on the cycle across series.

A file also has a content identity, `sha256:<hash>`. It is what links our catalogue and the bucket, and any other copy, whatever its path.

## Dates

Three different dates, three properties, always typed (`xsd:date` or `xsd:dateTime`; `xsd:gYearMonth` when only the month is known):

| Question | Property | Example |
|---|---|---|
| When did the publisher release it? | `dct:issued` | 2026-11-30 |
| Which period does the data describe? | `dct:temporal` | for LTDS CIM, the model's scenario time or the future year of a System Capacity case. Not the publication cycle (see below) |
| When did we fetch it? | `prov:generatedAtTime` | 2026-12-09T… |

A date in a file name is not automatically a release date. Where we do not know a date, we leave it out rather than guess.

## The questions, traced through the model

| Question | Path |
|---|---|
| Second editions of CIM files we hold | CIM series → editions in order → 2nd → files → checked copy |
| What changed in DNO catalogues this week | this week's observations compared with last week's, per catalogue |
| Files for a good substation table | view → concepts → schemas that carry them → series → latest edition → copy |
| Files for a pandapower model of X | same path, with the pandapower view, filtered on area X |
| What we found wrong in each publisher's data | finding → target (series, edition or file) → series → publisher |

These questions are the model's acceptance tests.

## Decisions taken

1. **An edition is one release by the publisher** (December 2026). A correction is a new edition, linked to the one before it with `dcat:prev`. Identical bytes seen twice are one file, not two editions. Files of one series released the same day form one edition (a CSV and its manual), unless two share a name: then each file whose name repeats is its own edition, keyed by the publisher's time when known (`2026-11-30T1716`), else by the order we saw them (`2026-11-30-2`), and the day's other files (the manual) join the latest of them.
2. **LTDS period codes are publication labels, not data periods** (fact, from *LTDS Grid Modelling Annex 2 – Data Exchange Specifications v7*, section 5.2, ".zip file naming"):
   - zip names follow `LTDS_<licence area>_<publication year>-<period>_<case>_v<version number>.zip`;
   - `<period>` is the publication cycle within the year: `01` is the May cycle, `02` the November cycle;
   - `<version number>` is 1 for the first zip of a cycle and goes up by 1 for each correction in that cycle. It is unrelated to `md:Model.version` inside the CIM files;
   - each case zip holds two or three CIM files: `EQ.xml` plus `SC.xml` and `SCR.xml` (Existing Fault Level case), or plus `SYSCAP.xml` (System Capacity cases).

   So for LTDS CIM, the publisher already gives us an edition key: cycle plus version. The cycle is a property of the release, not `dct:temporal`. Several real files do not follow this naming (for example NGED's `emids.zip`, NPG's `northeast-cim-files-dec-25.zip`), which is itself a data-quality finding.

3. **Identifiers** (December 2026): LTDS CIM has one series per licence area and case. Edition keys are the publisher's label where one exists, otherwise the release date or, failing that, the date we first saw the release. See [Identifiers](#identifiers).

4. **Namespaces** (December 2026): terms of the model live under `<base>/def#` and things under `<base>/id/`, replacing today's `busbar:`, `grid:`, `pub:` and `id:`. The base will be `https://w3id.org/busbar/`, registered before the first public release (availability of the name not yet checked). Until then the rebuild uses the placeholder `https://busbar.example/`. The catalogue collector used `<base>/id/grid/` until 22 December 2026; observations stored before then keep it, and `src/busbar/identifiers.py` maps it to `<base>/id/` when they are read. When the base moves, the old one joins that list.

5. **Public and private** (December 2026):
   - public: the model, catalogue metadata (editions, checksums, publisher URLs), whether we hold a file (yes/no), DNO catalogue observations (licence to be checked), data-quality results;
   - private: where we hold files (bucket keys);
   - never in the graph: file contents.

   Enforced by one list of properties allowed in the public output and one test that fails the build otherwise. Redistribution rights and personal data in source files are for the ReferenceWorks owner of licensing and data protection to confirm: Pierre Schmidt.

6. **Failing values in published results** (December 2026): data-quality results publish the failing value, so findings are concrete and checkable. The exception is columns whose concept is marked as personal in the model (for ECRs: customer name, address lines, postcode): for those, results give the row and the reason only. A result names the concept of its column with `dct:subject`; the rule `model/rules/public-no-personal-values.rq` fails the build if a personal concept's value is published.

7. **Packages, zips and files** (December 2026, from the real NGED files): what a publisher lets us download is a **package** (NGED's `emids.zip`), identified by the publisher's date (`…/emids/packages/2026-11-30`). It holds one LTDS case zip per series, which is the edition's `zip` file, and each case zip holds the CIM files (`eq`, `sc`, `scr`, `syscap`), linked by `dct:isPartOf`. A file is held when it, or something containing it, has a verified copy. Only packages are stored in the archive.

8. **Findings about publishers' data** (December 2026): each problem we find in a publisher's data is a `dqv:QualityAnnotation` (W3C Data Quality Vocabulary, built on Web Annotation). It points at the series, editions or files concerned (`oa:hasTarget`), and gives a title, the text, the date found, a dimension (correctness, consistency, completeness, dating) and a status (open, reported, resolved). Findings are public, in `model/data/findings.ttl`. [producer-findings.md](producer-findings.md) is generated from them, ready to send. Machine checks stay separate: `conformance/ltds/` records SHACL results as DQV measurements, one count per official shape, on a file's checksum. A finding is a problem a person has checked and stands behind.

9. **Ended series** (December 2026): when a series stops and others take over, we say so with `dct:isReplacedBy` (hand-written, `model/data/replacements.ttl`). A replaced series' editions no longer count as latest. First use: the 2025 equipment-only LTDS CIM series, replaced by the per-case series.

10. **Series and the publishers' catalogues** (December 2026): a series points at the dataset its files come from in the publisher's own catalogue, with `dct:source` and the catalogue's own IRI for that dataset. It is written by hand in `model/series.ttl`, and only with evidence: our download URL names the dataset, or one of our files is listed under it by name. Several series can share one dataset (NGED publishes all four licence areas' BSP and GSP groups as one dataset). When a publisher moves a series to a new dataset, the source follows the current one; older files keep their own download URLs. The build writes what each catalogue listed in its latest capture to `model/data/catalogues.trig` (one graph per catalogue, replaced on every build), and a rule checks each source against it, so a dataset a publisher removes or renames shows up. That file, not the observation history, is the catalogues' current state. Series published outside the catalogue (LTDS CIM files at several DNOs, publishers whose catalogues we do not observe) have no source and are not checked.

## Decisions still open

11. **Whether pandapower needs more than a view**, for example unit or naming conversions. Decide this once the first view is written.
