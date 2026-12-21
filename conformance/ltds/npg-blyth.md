# Northern Powergrid Northeast LTDS CIM: Blyth pilot

This is a Tier 1 assessment of two **Blyth 132 kV** cases, **Existing Fault Level** and **Existing System Capacity**, from the November 2026 publication. It does not assess other cases, substations, licence areas or editions. The [published edition record](https://github.com/piotch/busbar/blob/31a05e71cb242d121835ae3037e0eeb14f5782da/editions/grid/uk/dno/npg/ltds-cim-northeast.ttl) inventories the verified Northeast download, then just the two Blyth cases and their XML members. The active catalogue uses the new series IRI; the previous Northeast prototype series and its two unverified editions remain only in Git history. No equivalence to the prototype editions is asserted. Yorkshire is unchanged.

## Documentary and file evidence

The [publisher document record](https://github.com/piotch/busbar/blob/31a05e71cb242d121835ae3037e0eeb14f5782da/definitions/references/npg-northeast-ltds-november-2026.ttl) uses `foaf:Document` and Dublin Core, as the existing LTDS references do. It describes the Northern Powergrid Northeast November LTDS statement, with a link to the publisher copy, its digest, and the exact sections that identify the governing release. Section 19 of that statement names **LTDS Grid Modelling v2-1-1** and describes the corresponding SHACL constraints. The edition and assessment both reference the document.

The [input manifest](https://github.com/piotch/busbar/blob/31a05e71cb242d121835ae3037e0eeb14f5782da/examples/publication-model/blyth.json) pins the publisher Northeast outer ZIP and names one [case manifest](rollout/manifests/npg-blyth-faultlevel.json) per case ([capacity](rollout/manifests/npg-blyth-capacity.json)). Both case manifests pin that same outer ZIP, so every assessed byte is part of the recorded edition. The separately downloadable Blyth fault-level ZIP, and the Blyth members inside Tour's saved Northeast archive, have the same SHA-256 as the case members in the pinned publisher archive. The two outer archives differ (including the paths of the Blyth members), so their identities are not interchangeable. The metadata records the pinned publisher occurrence, not Tour's outer archive. The PDF, publisher ZIPs, CIM XML, private paths, credentials and per-object reports are not committed.

## Result

Exact file presence **passed** for both cases: one `EQ.xml`, `SC.xml` and `SCR.xml` in the fault-level case, and one `EQ.xml` and `SYSCAP.xml` in the capacity case, with no other XML. Their declared profile versions (EQ **8.0**, SC **4.0**, SCR **4.0**, SYSCAP **6.0**) match the pinned release. The checks and the Jena 6.3.0 run go through [the recorded-case command](recorded.py), which uses the shared reference base and datatype and RDFS preparation from [the LTDS runner](README.md). Both cases contain the **same** `EQ.xml` (same SHA-256), so the EQ result below is one measurement of those bytes, reported in each case.

| Profile | Outcome | Shapes reporting Violations | Sum of distinct focus nodes per violating shape |
| --- | --- | ---: | ---: |
| EQ | **Fail** | 6 | 350 |
| SC | Pass | 0 | 0 |
| SCR | Pass | 0 | 0 |
| SYSCAP (capacity case) | Pass | 0 | 0 |

The sum is **not** a count of unique objects across rules. The assessment RDF ([fault level](results/npg-northeast-2026-11/blyth-fault-level/assessment.ttl), [capacity](results/npg-northeast-2026-11/blyth-system-capacity/assessment.ttl)) records presence separately from conformance, with DQV measurements and PROV-O links to the exact artifact occurrences, publisher document and validation inputs. Three EQ warnings are recorded in the same report; Warnings and Info do not fail a profile.

| Violating EQ shape | Focus nodes |
| --- | ---: |
| `Equipment.aggregate-required` | 232 |
| `Switch.aggregate-trueRequired` | 90 |
| `RegulatingControl-RegulatingEquipment` | 21 |
| `PowerElectronicsWindUnit.windGenUnitType-datatype` | 5 |
| `Substation.PSRType-required` | 1 |
| `Switch-dummyOrNot` | 1 |

The raw totals retain the `RegulatingControl-RegulatingEquipment` results. The shipped shape does not implement the Appendix 7 exemption for tap changer controls, so those results should be reviewed before attributing them to the producer. EQ still fails if that shape is set aside.

## Reproduce

Use the authenticated publisher URLs in the manifest and document record to obtain the matching `northeast.zip` and `statement.pdf`. Keep them under an ignored local directory, alongside or separate from the unpacked BSI release. Stop if a rolling publisher URL returns different bytes; the manifest deliberately pins the edition. With Apache Jena on `PATH`:

```bash
uv run --locked python examples/publication-model/assess_blyth.py \
  --downloads captures/blyth-inputs \
  --release 'path/to/LTDS Grid Modelling v2-1-1' \
  --output captures/blyth-inputs/reports
```

This writes `reports/<case>/assessment.ttl` for each case. The compact JSON results come from `python -m conformance.ltds.recorded` with each case manifest; see the [rollout README](rollout/README.md).

Omit `--release` and `--output` to check the document and archive checksums, file presence, profile versions and edition RDF without invoking Jena. Add `--write-edition` only to regenerate the edition explicitly. Fresh assessments record new run timestamps. A reported profile failure is a measured result, not a runner error; missing files stop the run, and a profile-version mismatch is **not validated**.
