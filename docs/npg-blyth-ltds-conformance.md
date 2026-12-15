# Northern Powergrid Northeast LTDS CIM: Blyth pilot

This is a Tier 1 assessment of **Blyth 132 kV, Existing Fault Level**, from the November 2026 publication. It does not assess other cases, substations, licence areas or editions. The [published edition record](../editions/grid/uk/dno/npg/ltds-cim-northeast.ttl) inventories the verified Northeast download, then just the Blyth case and its three XML members. The active catalogue uses the new series IRI; the previous Northeast prototype series and its two unverified editions remain only in Git history. No equivalence to the prototype editions is asserted. Yorkshire is unchanged.

## Documentary and file evidence

The [publisher document record](../definitions/references/npg-northeast-ltds-november-2026.ttl) uses `foaf:Document` and Dublin Core, as the existing LTDS references do. It describes the Northern Powergrid Northeast November LTDS statement, with a link to the publisher copy, its digest, and the exact sections that identify the governing release. Section 19 of that statement names **LTDS Grid Modelling v2-1-1** and describes the corresponding SHACL constraints. The edition and assessment both reference the document.

The [input manifest](../examples/publication-model/blyth.json) pins the publisher Northeast outer ZIP. The separately downloadable Blyth ZIP and the Blyth member inside Tour's saved Northeast archive have the same SHA-256 as the case member in the pinned publisher archive. The two outer archives differ (including the path of the Blyth member), so their identities are not interchangeable. The metadata records the pinned publisher occurrence, not Tour's outer archive. The PDF, publisher ZIPs, CIM XML, private paths, credentials and per-object reports are not committed.

## Result

Exact file presence **passed**: one `EQ.xml`, `SC.xml` and `SCR.xml` in the case directory. Their declared profile versions, respectively **8.0**, **4.0** and **4.0**, match the pinned release. Jena 6.3.0 validated the case with the shared reference base and datatype and RDFS preparation from [the LTDS runner](../conformance/ltds/README.md).

| Profile | Outcome | Shapes reporting Violations | Sum of distinct focus nodes per violating shape |
| --- | --- | ---: | ---: |
| EQ | **Fail** | 6 | 350 |
| SC | Pass | 0 | 0 |
| SCR | Pass | 0 | 0 |

The sum is **not** a count of unique objects across rules. The [assessment RDF](../conformance/ltds/results/npg-northeast-2026-11/blyth-fault-level/assessment.ttl) records presence separately from conformance, with DQV measurements and PROV-O links to the exact artifact occurrences, publisher document and validation inputs. Three EQ warnings are recorded in the same report; Warnings and Info do not fail a profile.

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
  --output captures/blyth-inputs/assessment.ttl
```

Omit `--release` and `--output` to check the document and archive checksums, file presence and edition RDF without invoking Jena. Add `--write-edition` only to regenerate the edition explicitly. Fresh assessments record new run timestamps. A reported profile failure is a measured result, not a runner error; missing files stop the run, and a profile-version mismatch is **not validated**.
