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
| `RegulatingControl-RegulatingEquipment` | 936 | Every tap changer control is linked through `TapChanger.TapChangerControl`, not `RegulatingCondEq.RegulatingControl`. **To confirm:** the rule may be too broad for tap changer controls. Check against Appendix 7 and the BSI issue list before reporting it as a producer failure. |

The first two rules cover all 4,370 switches. A Warning also flags 4 connectivity nodes (7 in the future case) whose containment does not match the connected equipment.

Every other rule passes. This includes data types, value ranges, cardinalities, terminal numbering and transformer end ordering.

Info results are not quality findings here. Most come from how the constraints are written. "AllowedProperties" shapes on abstract classes flag the properties of their subclasses. SC, SCR and SYSCAP are validated together with EQ, so the "AllowedClasses" shapes of those profiles flag every EQ class. The counts are in each `summary.json`.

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

**Engine.** Apache Jena SHACL validates the EQ in about 17 seconds. pySHACL gave no result after two hours on the same input, which is why it is not used here.

## Run it

Install Apache Jena (`brew install jena`) and unpack the v2-1-1 release, which is available to UK CIM user group members. It is not redistributed in this repository. The script checks the SHA-256 of each release file it uses.

```bash
uv run --locked python conformance/ltds/run.py CASE.zip \
  --release "path/to/LTDS Grid Modelling v2-1-1" \
  --output conformance/ltds/results/OPERATOR-AREA-YYYY-MM/CASE
```

`CASE.zip` is one case from a delivery, holding `EQ.xml` and any of `SC.xml`, `SCR.xml`, `SYSCAP.xml`. The script writes a `summary.json` and the full SHACL report for each profile. Only the summaries are committed. Each summary records the SHA-256 of the case and of each data file, the shape file used, any corrections applied and the engine version.

Unit tests:

```bash
uv run --locked python -m unittest conformance/ltds/test_run.py
```

## Inputs for the results above

- Delivery: NGED East Midlands LTDS, May 2026 publication, ZIP SHA-256 `71ef0e5d369ec3644ef50013703c8152f6e524b0c02fa5d8c0614ca8570ee14d`. The existing-network `EQ.xml` has SHA-256 `350ab806b99d1faf2f688b8b04c053566709e2ccfc3597b948a5b717c50b3c82`, the file assessed in #25.
- Release: LTDS Grid Modelling v2-1-1, ZIP SHA-256 `24975e75ca83dbc60f1fa4fce2fcb38ea4e780855b0492eb56b8c3396f72e86d`.
- Engine: Apache Jena 6.3.0.

## Open points

- Confirm whether `RegulatingControl-RegulatingEquipment` should apply to tap changer controls.
- The Stage 2 Artefact Applicability note lists `LTDS_Complete_SCR_SHACL_v4.ttl` twice and omits `LTDS_Complete_SysCap_SHACL_v6.ttl`. The Publication Notes list SysCap v6, which is what this run uses.
- Publish the results as DQV alongside the other quality measurements, linked to the delivery edition.
