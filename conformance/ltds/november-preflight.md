# NGED East Midlands, November 2026: profile preflight

This is the first case for [#52](https://github.com/piotch/busbar/issues/52).
It reuses the strict preflight from [PR #26](https://github.com/piotch/busbar/pull/26)
and identifies its input by the edition, distribution, case and file artifact
IRIs from [PR #50](https://github.com/piotch/busbar/pull/50). It does not report
SHACL findings or assert `dct:conformsTo`.

| FaultLevel_Existing file | Delivered profile | Expected by v2.1.1 shapes | Outcome |
| --- | --- | --- | --- |
| EQ.xml | `Equipment/7.0` | `Equipment/8.0` | Not validated |
| SC.xml | `ShortCircuit/3.0` | `ShortCircuit/4.0` | Not validated |
| SCR.xml | `ShortCircuitResult/3.0` | `ShortCircuitResult/4.0` | Not validated |

[NGED's November Stage 2 notes](https://connecteddata.nationalgrid.co.uk/dataset/7367f8a5-7714-4647-84db-dc35119bea78/resource/ffefe324-b081-4382-9378-aa884bbf3728/download/nged-ltds-cim-stage-2-supplementary-publication-notes-v2.pdf),
under **Software**, say NGED used Valimate 1.2.3 to validate against the
**LTDS CIM 2.1.1 schema**. This differs from the version IRIs declared in the
actual RDF/XML headers. The available v2.1.1 shapes explicitly check the newer
header values above. We did not rewrite the headers, override the constraints,
or infer that the older versions govern the edition. The older [Ofgem appendices](https://www.ofgem.gov.uk/decision/long-term-development-statement-direction)
do not resolve which rules apply to the November files, and the BSI release
portal was not accessible during this check.

The [compact report](results/nged-emids-2026-11-faultlevel-preflight.json) pins
both the delivery and the candidate bundle: the outer ZIP, exact case ZIP,
each XML file, the notes, and the shape/RDFS/datatype inputs. It distinguishes
**not validated** from **failed**; Jena was not invoked. The May assessment in
#26 is not evidence for this edition. To continue #52, confirm the rule bundle
applicable to these exact files with NGED or BSI, then run Jena with that bundle
and link the resulting assessment to the same artifact IRIs.

## Reproduce

From this repository root, provide the edition Turtle from PR #50, the original
ZIP and notes (recorded URLs and hashes are in the report), and a local unpack
of the v2.1.1 candidate release. No source files or shape bundle are included.
The command writes JSON to standard output and returns **2** for this
not-validated case. Incorrect or missing inputs are errors, not validation
outcomes.

```bash
uv run --locked python -m conformance.ltds.record_preflight \
  --edition-rdf /path/to/editions/grid/uk/dno/nged/ltds-cim-east-midlands.ttl \
  --archive /path/to/emids.zip \
  --notes /path/to/nged-notes.pdf \
  --release '/path/to/LTDS Grid Modelling v2-1-1' > november-preflight.json
# Expected exit status: 2
cmp november-preflight.json conformance/ltds/results/nged-emids-2026-11-faultlevel-preflight.json
```
