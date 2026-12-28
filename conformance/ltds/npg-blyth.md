# Northern Powergrid Northeast LTDS CIM: Blyth pilot

This is a Tier 1 assessment of two **Blyth 132 kV** cases, **Existing Fault Level** and **Existing System Capacity**, from the November 2026 publication. It does not assess other cases, substations, licence areas or editions. The [historical edition record](https://github.com/piotch/busbar/blob/31a05e71cb242d121835ae3037e0eeb14f5782da/editions/grid/uk/dno/npg/ltds-cim-northeast.ttl) inventories the verified Northeast download, then just the two Blyth cases and their XML members. That record belongs to the retired publication-model prototype, not the active catalogue. Current identities come from `model/files.ttl` and `model/data/documents.ttl` via SHA-256. The pinned outer ZIP now appears at `uk/dno/npg/ltds-cim/npgn/packages/2026-12-15/northern-powergrid-northeast-cim-zip` (relative to `https://busbar.example/id/`): 15 December is its first-seen date, not an asserted publication date. Blyth XML bytes also occur in the 30 November package. No equivalence between historical edition IRIs and current editions is asserted.

## Documentary and file evidence

The [historical publisher document record](https://github.com/piotch/busbar/blob/31a05e71cb242d121835ae3037e0eeb14f5782da/definitions/references/npg-northeast-ltds-november-2026.ttl) uses `foaf:Document` and Dublin Core, as the existing LTDS references do. It describes the Northern Powergrid Northeast November LTDS statement, with a link to the publisher copy, its digest, and the exact sections that identify the governing release. Section 19 of that statement names **LTDS Grid Modelling v2-1-1** and describes the corresponding SHACL constraints. The historical edition references the document. Pinned GitHub links on this page preserve provenance; they are not active model records. The current case manifests retain the documentary URL, checksum and section locator without requiring those retired RDF records.

The [historical input manifest](https://github.com/piotch/busbar/blob/31a05e71cb242d121835ae3037e0eeb14f5782da/examples/publication-model/blyth.json) pins the publisher Northeast outer ZIP and names one [case manifest](rollout/manifests/npg-blyth-faultlevel.json) per case ([capacity](rollout/manifests/npg-blyth-capacity.json)). Both case manifests pin that same outer ZIP, so every assessed byte is part of the recorded edition. The separately downloadable Blyth fault-level ZIP, and the Blyth members inside Tour's saved Northeast archive, have the same SHA-256 as the case members in the pinned publisher archive. The two outer archives differ (including the paths of the Blyth members), so their identities are not interchangeable. The metadata records the pinned publisher occurrence, not Tour's outer archive. The PDF, publisher ZIPs, CIM XML, private paths, credentials and per-object reports are not committed.

## Result

Exact file presence **passed** for both cases: one `EQ.xml`, `SC.xml` and `SCR.xml` in the fault-level case, and one `EQ.xml` and `SYSCAP.xml` in the capacity case, with no other XML. Their declared profile versions (EQ **8.0**, SC **4.0**, SCR **4.0**, SYSCAP **6.0**) match the pinned release. The checks and the Jena 6.3.0 run go through [the recorded-case command](recorded.py), which uses the shared reference base and datatype preparation from [the LTDS runner](README.md). Both cases contain the **same** `EQ.xml` (same SHA-256), so the EQ result below is one measurement of those bytes, reported in each case.

| Profile | Outcome | Shapes reporting Violations | Objects |
| --- | --- | ---: | ---: |
| EQ | **Fail** | 2 | 6 |
| SC | Pass | 0 | 0 |
| SCR | Pass | 0 | 0 |
| SYSCAP (capacity case) | Pass | 0 | 0 |

| Violating EQ shape | Objects | What the data shows |
| --- | ---: | --- |
| `PowerElectronicsWindUnit.windGenUnitType-datatype` | 5 | The value is `gb:WindGenUnitKind.onshore`; the profile defines `cim:WindGenUnitKind.onshore`. SSEN's November statement describes this as a [known PowerFactory export problem](rollout/README.md#follow-up-ssen-south-sepd-november-2026). |
| `Substation.PSRType-required` | 1 | One substation has no `PSRType`. |

Three EQ Warnings are recorded in the same report; Warnings and Info do not fail a profile. The assessment RDF ([fault level](results/npg-northeast-2026-11/blyth-fault-level/assessment.ttl), [capacity](results/npg-northeast-2026-11/blyth-system-capacity/assessment.ttl)) records the outcome of each profile. Use the [checksum join](README.md#how-assessmentttl-is-modelled) to reach current catalogue distributions. File presence is recorded in the case JSON.

**Corrected on 28 December 2026.** This page previously reported 6 violating shapes and 350 objects. Four of those shapes failed only because the runner loaded the class hierarchy ([explanation](README.md#class-hierarchy-why-results-changed)).

## Reproduce

Find the matching `northeast.zip` and `statement.pdf` by the case manifests' checksums in the archive (`model/files.ttl`), or use the manifest's publisher URLs when authorised. Keep them under an ignored local directory, alongside or separate from the unpacked BSI release. Stop if a rolling publisher URL returns different bytes; the manifest deliberately pins the edition. With Apache Jena on `PATH`:

```bash
mkdir -p captures/cim-downloads/blyth/reports
for case in npg-blyth-faultlevel npg-blyth-capacity; do
  uv run --locked python -m conformance.ltds.recorded \
    "conformance/ltds/rollout/manifests/$case.json" \
    --package captures/cim-downloads/blyth/northeast.zip \
    --document captures/cim-downloads/blyth/statement.pdf \
    --release 'path/to/LTDS Grid Modelling v2-1-1' \
    --native-output "captures/cim-downloads/blyth/reports/$case" \
    > "captures/cim-downloads/blyth/reports/$case.json" || break
done
```

This supported workflow writes compact JSON to stdout (redirected above),
and `--native-output` retains `assessment.ttl`, filtered findings and full native
reports per case locally. Unlike the removed `assess_blyth.py`, it does not
check or regenerate edition RDF, or add historical occurrence/document links
to the assessment. Documentary checks remain recorded in the JSON. The
committed RDF comes from this workflow. Fresh assessments have new timestamps
and runner provenance; byte-for-byte equality is not expected.

Omit `--release` (and optionally `--native-output`) for checksum, file-presence,
header and documentary preflight without Jena. This returns **2**, not a pass:
SHACL has not run. Exit **0** means a measured SHACL pass or fail, **2** means
unavailable/incomplete/not validated, and **1** means input/checksum/tool error.
See the [rollout README](rollout/README.md) for details. No edition-writing flag
is supported by this command.
