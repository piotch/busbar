# LTDS CIM producer conformance

This folder answers one question for an LTDS CIM delivery: **does it meet the rules its producers published?** It is tier 1 of the quality model discussed in [#18](https://github.com/piotch/busbar/issues/18). It uses the producers' standard, not Busbar's.

The rules are the SHACL constraints in the **LTDS Grid Modelling v2-1-1** release. The Stage 2 Publication Notes (v1, 30 May 2026) say this release governs the May 2026 publication cycle. They also say its constraints allow "complete LTDS rule checking of EQ, SC, SCR, and SYSCAP profile data to be done using only SHACL rules".

> **Correction, 28 December 2026.** Results published here before this date were wrong. The runner loaded the RDFS class hierarchy into the data, which extended rules to subclasses they do not cover. It reported EQ failures that the release does not define, including every NGED one. All validated cases were rerun; see [Class hierarchy](#class-hierarchy-why-results-changed).

## Result: NGED East Midlands, May 2026

**Pass.** The delivery has three cases. The release defines a Violation as "must be fixed", so a profile passes when it has no Violation.

| Case | EQ | SC | SCR | SYSCAP |
| --- | --- | --- | --- | --- |
| FaultLevel_Existing | Pass · 4 Warnings | Pass | Pass | — |
| SystemCapacity_Existing (same EQ) | Pass · 4 Warnings | — | — | Pass |
| SystemCapacity_FY2026to2027 | Pass · 7 Warnings | — | — | Pass |

The Warnings flag connectivity nodes whose containment does not match the connected equipment.

This does not show that every rule was exercised: the report lists failures only, so a rule that matched no object looks the same as a rule that passed. Coverage is an open point below.

Info results are not quality findings here. SC, SCR and SYSCAP are validated together with EQ, so the "AllowedClasses" and "AllowedProperties" shapes of those profiles flag EQ content. Their counts are in each `assessment.ttl`.

## Result: NGED East Midlands, November 2026

**Not validated.** The refreshed delivery (`emids.zip`, SHA-256 `b5462eec…8eb65`, historically recorded as edition `2026-11-refresh`; now catalogued under `uk/dno/nged/ltds-cim/emids/packages/2026-11-30`) declares older profile versions than the v2-1-1 shapes expect, in all three cases:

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
2. **Do not load the RDFS class hierarchy.** The constraints name every class they apply to. If the data graph also says that a breaker is a switch, SHACL extends rules on `cim:Switch` to breakers, which the release does not intend. See below.
3. **Use one base IRI for every file in a case.** CIM XML refers to objects in other files with `#_id`. A shared base makes those references resolve to the same object. SC, SCR and SYSCAP are validated with the case's EQ so their references can be checked.

### Class hierarchy: why results changed

Until 28 December 2026 the runner loaded the RDFS profiles, on the assumption that rules on a parent class should reach its subclasses. We reported the effect on tap changers to the BSI CIM Hub as a defect ([#59](https://github.com/piotch/busbar/issues/59)). The answer was that LTDS constraints, like the CGMES ones, are "designed to be inheritance ignorant" and "explicitly list each class to which they apply". CIM WG13 is looking at inheritance-aware rules, and LTDS would follow.

The shape file supports this:

- `Equipment.aggregate-notUsed` says the attribute is allowed on "Switch (but not its subtypes)". `Equipment.aggregate-required` requires it on `Switch`. With inheritance, a disconnector fails one rule or the other whatever the data says.
- `Switch.aggregate-trueRequired` says "Switch is only to be used to represent external grid dummy switches/breakers". It is not a rule about real breakers.
- `RegulatingControl-RegulatingEquipment` exempts `TapChangerControl` in its description. Without inheritance, it does.
- In the EQ file, no active rule targets only abstract classes, apart from the file header rules. So no EQ rule needs the hierarchy to reach the data.

Four rules produced false Violations: `Equipment.aggregate-required`, `Switch.aggregate-trueRequired`, `RegulatingControl-RegulatingEquipment` and `Switch-dummyOrNot`. We found no instruction in the v2-1-1 documents to leave the hierarchy out. Standard SHACL follows `rdfs:subClassOf` when it is in the data, so other users can make the same mistake. If LTDS moves to inheritance-aware rules, this choice must change with the pinned release.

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

It uses EARL, DQV, PROV-O and SPDX, plus the legacy assessment-only
`pub:declaredProfile` predicate (`https://busbar.example/publishing#`):

- **Outcome:** one `earl:Assertion` per profile file. `earl:subject` is the file, `earl:test` is the profile IRI the pinned shapes expect (for example `…/Equipment/8.0`), and the `earl:outcome` is `earl:passed` (no LTDS Violation), `earl:failed`, or `earl:untested` when the preflight refused the case. An untested result carries a `dcterms:description` giving the declared and expected profiles.

- **Metric:** each official SHACL shape IRI is a `dqv:Metric`. The same rule therefore has the same identifier for every operator and every edition.
- **Measurement:** a `dqv:QualityMeasurement` whose `dqv:value` is the number of objects failing that shape. `sh:resultSeverity` carries the severity from the shape. A shape with no failing object has no measurement, so absence alone does not establish a pass or rule coverage; use the EARL outcome.
- **Files:** each file is a `prov:Entity` named `urn:sha256:<hash>`. That covers the case ZIP, each profile file (with the publisher's `pub:declaredProfile` and `dcterms:conformsTo` only after a run with no LTDS Violations), the shape files and the release files used. The identifier depends on content only, so a re-run on the same file refers to the same entity. Each file also carries an `spdx:checksum`, in the same form as the catalogue's `dcat:Distribution`, so the two can be joined (query below).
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

Which recorded catalogue files did an assessment measure? Load the assessment(s)
and `model/data/documents.ttl` into the query's default graph. Join SHA-256
checksums, not retired edition IRIs: an assessment describes bytes, while a
`dcat:Distribution` records a catalogue occurrence under an edition
(`dcat:distribution`). This can return several occurrences of the same bytes;
it does not prove which package supplied them, or extend validation to the rest
of an edition. Use the pinned package/case hashes and provenance for that.
Untested profiles have EARL outcomes but no measurements, so are absent here.
The optional `prov:specializationOf` step also supports earlier Blyth
measurements on historical occurrence IRIs, kept in the Git history.

```sparql
PREFIX dqv: <http://www.w3.org/ns/dqv#>
PREFIX dcat: <http://www.w3.org/ns/dcat#>
PREFIX spdx: <http://spdx.org/rdf/terms#>
PREFIX prov: <http://www.w3.org/ns/prov#>
PREFIX sh: <http://www.w3.org/ns/shacl#>
SELECT DISTINCT ?edition ?distribution ?rule ?objects WHERE {
  ?m dqv:isMeasurementOf ?rule ; dqv:value ?objects ; dqv:computedOn ?file ;
     sh:resultSeverity ?severity .
  ?file prov:specializationOf?/spdx:checksum ?measuredChecksum .
  ?measuredChecksum spdx:checksumValue ?sha .
  ?distribution a dcat:Distribution ; spdx:checksum ?catalogueChecksum .
  ?catalogueChecksum spdx:checksumValue ?sha .
  FILTER EXISTS { ?measuredChecksum spdx:algorithm spdx:checksumAlgorithm_sha256 }
  FILTER EXISTS { ?catalogueChecksum spdx:algorithm spdx:checksumAlgorithm_sha256 }
  ?edition dcat:distribution ?distribution .
}
```

### Integration decisions and evidence roles

The current model records CIM header declarations using `dct:conformsTo` on
`dcat:Distribution` (see `model/build.py`); this is **not** a SHACL pass.
Keep `pub:declaredProfile` in assessment output for compatibility and to
separate the publisher's claim from the validated result. Do not replace it
with catalogue-style `dct:conformsTo`: the runner emits that term only for a
validated profile with no Violations. EARL is the authoritative validation
outcome, including `untested`. No vocabulary migration or catalogue rewrite is
performed here; a shared declaration vocabulary would need a separate model
change and migration decision.

- `results/**/assessment.ttl` preserves per-profile EARL outcomes, DQV counts
  and run provenance.
  The Blyth RDF was regenerated on 28 December 2026; the earlier version, with
  links from the retired publication-model workflow, is in the Git history.
- `rollout/results/*.json` preserves selected recorded-case checks and raw
  per-shape counts, with the identifying evidence in `rollout/manifests/`.
  Its `edition` values are historical labels, not current edition IRIs.
  Connect packages and XML to the model by SHA-256, not label or filename.
- `model/data/findings.ttl` contains curated producer problems, with targets,
  status and interpretation; `docs/producer-findings.md` is generated from it.
  Raw SHACL results are not automatically producer findings: rule defects,
  publisher-noted exceptions and repeated bytes require review. For example,
  `findings/nged-2026-11-older-profiles` already records the header discrepancy;
  the corresponding untested EARL results are evidence, not another finding
  or a SHACL failure. Join findings' `oa:hasTarget` to the matched distribution,
  its edition or series as appropriate; a package target is not an XML target.

The 22 December 2026 model includes the May NGED package under
`uk/dno/nged/ltds-cim/emids/packages/2026-05-28` and its existing EQ under both
`fault-level-existing/2026-01-v1/eq` and
`system-capacity-existing/2026-01-v1/eq` (relative to
`https://busbar.example/id/uk/dno/nged/ltds-cim/emids/` for the latter two).
The query above now reaches these May measurements too. Inventory presence
alone does not mean a file has been validated.

Unit tests:

```bash
uv run --locked python -m unittest tests.test_ltds_conformance tests.test_ltds_recorded tests.test_ltds_catalogue
```

The committed May results were regenerated on 28 December 2026, after the class hierarchy was removed.

## Inputs for the results above

- Delivery: NGED East Midlands LTDS, May 2026 publication, ZIP SHA-256 `71ef0e5d369ec3644ef50013703c8152f6e524b0c02fa5d8c0614ca8570ee14d`. The existing-network `EQ.xml` has SHA-256 `350ab806b99d1faf2f688b8b04c053566709e2ccfc3597b948a5b717c50b3c82`, the file assessed in #25.
- Release: LTDS Grid Modelling v2-1-1, ZIP SHA-256 `24975e75ca83dbc60f1fa4fce2fcb38ea4e780855b0492eb56b8c3396f72e86d`.
- Engine: Apache Jena 6.3.0.

## Open points

- `Equipment.aggregate-notUsed` lists `Breaker` in its description as not allowed, but does not target `cim:Breaker`. NGED sets `Equipment.aggregate=false` on every breaker, which the shape therefore accepts. To raise with the maintainers in the existing [BSI CIM Hub thread](https://cim.bsigroup.com/gb-cim-issues-v2/ltds/shacl-eq452regulatingcontrol-regulatingequipment-flags-every-tapchangercontrol-contrary-to-appendix-7-r135/).
- The Stage 2 Artefact Applicability note lists `LTDS_Complete_SCR_SHACL_v4.ttl` twice and omits `LTDS_Complete_SysCap_SHACL_v6.ttl`. The Publication Notes list SysCap v6, which is what this run uses.
- Record passes explicitly, so coverage (which rules applied to at least one object) is visible, not only failures.
- Coverage remains selected cases only, not all files in the current catalogue.

## Recorded cross-DNO pilot

The [Northern Powergrid Blyth pilot](npg-blyth.md)
uses two checksum-verified cases from the November 2026 Northeast edition.
[`recorded.py`](recorded.py) checks that each required profile file is present
exactly once, with its pinned hash and declared version, before SHACL, so the
provenance still identifies the publisher's ZIP bytes. For ad hoc runs on an
original case ZIP, the runner's optional `--member-directory` selects the XML
directory inside it.

The [six-DNO rollout](rollout/README.md) documents the read-only Tour lookup,
licence-area coverage, reusable case manifests and further verification runs.
