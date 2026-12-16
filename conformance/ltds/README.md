# LTDS CIM producer conformance

This folder answers one question for an LTDS CIM delivery: **does it meet the rules its producers published?** It is tier 1 of the quality model discussed in [#18](https://github.com/piotch/busbar/issues/18). It uses the producers' standard, not Busbar's.

The rules are the SHACL constraints in the **LTDS Grid Modelling v2-1-1** release. The Stage 2 Publication Notes (v1, 30 May 2026) say this release governs the May 2026 publication cycle. They also say its constraints allow "complete LTDS rule checking of EQ, SC, SCR, and SYSCAP profile data to be done using only SHACL rules".

## Result: NGED East Midlands, May 2026

The delivery has three cases. The release defines a Violation as "must be fixed", so a profile passes when it has no Violation.

| Case | EQ | SC | SCR | SYSCAP |
| --- | --- | --- | --- | --- |
| FaultLevel_Existing | **Fail** · 5,306 objects | Pass | Pass | — |
| SystemCapacity_Existing (same EQ) | **Fail** · 5,306 objects | — | — | Pass |
| SystemCapacity_FY2026to2027 | **Fail** · 5,408 objects | — | — | Pass |

The EQ failures come from three rules, the same in every case. Counts are for the existing-network EQ.

| Rule | Objects | What the data shows |
| --- | ---: | --- |
| `Switch.aggregate-trueRequired` | 2,971 | Every breaker has `Equipment.aggregate=false`. The rule requires `true` for switches. |
| `Equipment.aggregate-required` | 1,399 | Every disconnector has no `Equipment.aggregate`. |
| `RegulatingControl-RegulatingEquipment` | 936 | Every flagged object is a `TapChangerControl` (936 of 936). **Defect in the shape, not in NGED's data.** Appendix 7 v6 and the shape's own `sh:description` both say: "A RegulatingControl that is not a TapChangerControl must have at least one regulating equipment". The shape still targets every `cim:RegulatingControl`. We run the shapes as published, so these results stay in the totals. |

The first two rules cover all 4,370 switches. A Warning also flags 4 connectivity nodes (7 in the future case) whose containment does not match the connected equipment.

No other rule reported a Violation. This does not show that every other rule passed: the report lists failures only, so a rule that matched no object looks the same as a rule that passed. Coverage is an open point below.

Without the tap changer defect, EQ would still fail, on 4,370 objects (4,466 in the future case).

Info results are not quality findings here. Most come from how the constraints are written. "AllowedProperties" shapes on abstract classes flag the properties of their subclasses. SC, SCR and SYSCAP are validated together with EQ, so the "AllowedClasses" shapes of those profiles flag every EQ class. Their counts are in each `assessment.ttl`.

## Result: NGED East Midlands, November 2026

**Not validated.** The refreshed delivery (`emids.zip`, SHA-256 `b5462eec…8eb65`, recorded as edition `2026-11-refresh`) declares older profile versions than the v2-1-1 shapes expect, in all three cases:

| File | Declared | Expected by the v2-1-1 shapes |
| --- | --- | --- |
| `EQ.xml` (all cases) | `Equipment/7.0` | `Equipment/8.0` |
| `SC.xml` | `ShortCircuit/3.0` | `ShortCircuit/4.0` |
| `SCR.xml` | `ShortCircuitResult/3.0` | `ShortCircuitResult/4.0` |
| `SYSCAP.xml` | `SYSCAP/5.0` | `SYSCAP/6.0` |

NGED's November publication notes say the files were validated against "LTDS CIM 2.1.1", which the headers contradict. The runner records each profile as `earl:untested`; it does not rewrite headers or try older shapes. The question to NGED is tracked in [#56](https://github.com/piotch/busbar/issues/56). Each file's checksum matches the recorded edition, so the join query below links these outcomes to the catalogue.

## How the validation is set up, and why

The same file can look almost clean or clearly failing, depending on three choices. Each one is explicit in `run.py`.

1. **Type the values.** CIM XML stores every value as plain text, e.g. `<cim:PowerTransformerEnd.ratedS>100.0</...>`. The release ships `CompleteDatatypeMap.properties`, which gives the XSD type of 176 properties. Without this step, NGED's EQ produces 193,304 results, nearly all of them false: every number fails its datatype and range checks.
2. **Load the RDFS profiles into the data graph.** Many rules target abstract classes such as `cim:Switch` or `cim:RegulatingControl`. SHACL only applies them to a `cim:Breaker` if the data graph says a breaker is a switch. Without the RDFS profiles, the EQ result drops to 4 Warnings: a false near-pass.
3. **Use one base IRI for every file in a case.** CIM XML refers to objects in other files with `#_id`. A shared base makes those references resolve to the same object. SC, SCR and SYSCAP are validated with the case's EQ so their references can be checked.

The published constraints also need one correction before a standards-compliant engine will load them:

| File | Shape | Problem | Correction |
| --- | --- | --- | --- |
| `LTDS_Complete_EQ_SHACL_v8.ttl` | `equ:ShuntCompensator.maximumSections-numberOfInstancesSparql` | `GROUP BY $this ?typesall` groups by its own aggregate alias, which SPARQL 1.1 does not allow. Apache Jena refuses to load the file. | `GROUP BY $this` |

NGED's data has no `NonlinearShuntCompensator`, so the correction does not change its result. The script fails loudly if a later release no longer needs the correction.

**Engine.** Apache Jena SHACL validates the EQ in about 17 seconds. pySHACL gave no result after two hours on the same input, which is why it is not used here. The rest of Busbar keeps pySHACL for its own small shapes; Jena is used only here, for the producers' constraints on full CIM deliveries.

## Run it

Install Apache Jena (`brew install jena`) and unpack the v2-1-1 release, which is available to UK CIM user group members. It is not redistributed in this repository. The script checks the SHA-256 of each release file it uses.

```bash
uv run --locked python conformance/ltds/run.py CASE.zip \
  --release "path/to/LTDS Grid Modelling v2-1-1" \
  --output conformance/ltds/results/OPERATOR-AREA-YYYY-MM/CASE
```

`CASE.zip` is one case from a delivery, holding `EQ.xml` and any of `SC.xml`, `SCR.xml`, `SYSCAP.xml`. Before calling Jena, the runner checks the profile IRI in each delivered file against the version expected by the pinned shapes. Missing, ambiguous or different versions leave the case **not validated**, not failed: the script exits with status 2, does not read the release or call Jena, and writes only `assessment.ttl`, recording every profile as `earl:untested`. Otherwise it writes three kinds of file, all RDF in Turtle:

| File | Content | Committed |
| --- | --- | --- |
| `PROFILE-findings.ttl` | The native SHACL validation report from Jena, filtered to Violations and Warnings. Each failing object is identified with the shape it fails. Written in a canonical form, so a rerun on the same inputs gives the same bytes. | Yes |
| `assessment.ttl` | One EARL outcome per profile file, one DQV measurement per failing shape, and PROV-O provenance for the run. | Yes |
| `PROFILE-report.ttl` | The full SHACL report, Info included. Tens of MB. | No |

### How `assessment.ttl` is modelled

It uses standard terms only:

- **Outcome:** one `earl:Assertion` per profile file. `earl:subject` is the file, `earl:test` is the profile IRI the pinned shapes expect (for example `…/Equipment/8.0`), and the `earl:outcome` is `earl:passed` (no LTDS Violation), `earl:failed`, or `earl:untested` when the preflight refused the case. An untested result carries a `dcterms:description` giving the declared and expected profiles.

- **Metric:** each official SHACL shape IRI is a `dqv:Metric`. The same rule therefore has the same identifier for every operator and every edition.
- **Measurement:** a `dqv:QualityMeasurement` whose `dqv:value` is the number of objects failing that shape. `sh:resultSeverity` carries the severity from the shape. A shape with no failing object has no measurement, so a pass is the absence of a measurement.
- **Files:** each file is a `prov:Entity` named `urn:sha256:<hash>`. That covers the case ZIP, each profile file (with the publisher's `pub:declaredProfile` and `dcterms:conformsTo` only after a run with no LTDS Violations), the shape files and the release files used. The identifier depends on content only, so a re-run on the same file refers to the same entity. Each file also carries an `spdx:checksum`, in the same form as the catalogue's `pub:FileArtifact`, so the two can be joined (query below).
- **Run:** a `prov:Activity` with start and end times, the files it used, and its `prov:SoftwareAgent`s: the Jena version (absent when Jena was not called) and the commit of `run.py`, which also asserts the EARL outcomes.

Example query: what is the outcome for each file, and against which profile?

```sparql
PREFIX earl: <http://www.w3.org/ns/earl#>
SELECT ?file ?profile ?outcome WHERE {
  ?a earl:subject ?file ; earl:test ?profile ; earl:result/earl:outcome ?outcome .
}
```

Example query: which rules does a delivery fail, and on how many objects?

```sparql
PREFIX dqv: <http://www.w3.org/ns/dqv#>
PREFIX sh: <http://www.w3.org/ns/shacl#>
SELECT ?rule ?objects WHERE {
  ?m dqv:isMeasurementOf ?rule ; dqv:value ?objects ; sh:resultSeverity sh:Violation .
}
```

Which recorded catalogue files did an assessment measure? The join is on the checksum, because an assessment describes bytes and an edition records where those bytes were found:

```sparql
PREFIX dqv: <http://www.w3.org/ns/dqv#>
PREFIX pub: <https://busbar.example/publishing#>
PREFIX spdx: <http://spdx.org/rdf/terms#>
SELECT ?artifact ?rule ?objects WHERE {
  ?m dqv:isMeasurementOf ?rule ; dqv:value ?objects ; dqv:computedOn/spdx:checksum/spdx:checksumValue ?sha .
  ?artifact a pub:FileArtifact ; spdx:checksum/spdx:checksumValue ?sha .
}
```

Unit tests:

```bash
uv run --locked python -m unittest tests.test_ltds_conformance tests.test_ltds_recorded
```

The committed May results were regenerated on 16 December 2026 with the
current `run.py` (commit recorded in each `assessment.ttl`). Every count
matches the first run of 1 December 2026.

## Inputs for the results above

- Delivery: NGED East Midlands LTDS, May 2026 publication, ZIP SHA-256 `71ef0e5d369ec3644ef50013703c8152f6e524b0c02fa5d8c0614ca8570ee14d`. The existing-network `EQ.xml` has SHA-256 `350ab806b99d1faf2f688b8b04c053566709e2ccfc3597b948a5b717c50b3c82`, the file assessed in #25.
- Release: LTDS Grid Modelling v2-1-1, ZIP SHA-256 `24975e75ca83dbc60f1fa4fce2fcb38ea4e780855b0492eb56b8c3396f72e86d`.
- Engine: Apache Jena 6.3.0.

## Open points

- The `RegulatingControl-RegulatingEquipment` defect (the shape should exclude `TapChangerControl`, as Appendix 7 says) is reported on the [BSI CIM Hub](https://cim.bsigroup.com/gb-cim-issues-v2/ltds/shacl-eq452regulatingcontrol-regulatingequipment-flags-every-tapchangercontrol-contrary-to-appendix-7-r135/) and tracked in [#59](https://github.com/piotch/busbar/issues/59).
- The Stage 2 Artefact Applicability note lists `LTDS_Complete_SCR_SHACL_v4.ttl` twice and omits `LTDS_Complete_SysCap_SHACL_v6.ttl`. The Publication Notes list SysCap v6, which is what this run uses.
- Record passes explicitly, so coverage (which rules applied to at least one object) is visible, not only failures.
- Record the May 2026 delivery as an edition. The catalogue holds only the November 2026 refresh, whose files differ (and declare `Equipment/7.0`), so the join below finds no May occurrence yet.

## Recorded cross-DNO pilot

The [Northern Powergrid Blyth pilot](../../docs/npg-blyth-ltds-conformance.md)
uses two checksum-verified cases from the November 2026 Northeast edition.
[`recorded.py`](recorded.py) checks that each required profile file is present
exactly once, with its pinned hash and declared version, before SHACL, so the
provenance still identifies the publisher's ZIP bytes. For ad hoc runs on an
original case ZIP, the runner's optional `--member-directory` selects the XML
directory inside it.

The [six-DNO rollout](rollout/README.md) documents the read-only Tour lookup,
licence-area coverage, reusable case manifests and further verification runs.
