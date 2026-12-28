# LTDS rollout: six DNO groups, 14 licence areas

Historical snapshot checked **15 December 2026**, not current coverage.
The active model was rebuilt on **22 December 2026**: use `model/files.ttl`
and `model/data/documents.ttl` for the current held inventory and identities.
The table below retains the observations and next actions as of the snapshot;
"current Tour" means current then, not now. Pinned GitHub links to retired
`definitions/references/` and edition records are historical documentary
provenance, not active model records. Later selected validations are recorded
separately below.

[Tour coverage TSV](tour-coverage.tsv) (made with a script since removed: [tour_coverage.py](https://github.com/piotch/busbar/blob/31a05e71cb242d121835ae3037e0eeb14f5782da/conformance/ltds/tour_coverage.py)) records the latest selected original in Tour's local inventory for each area. All 14 original ZIPs were present and matched the SHA-256 in Tour. This is evidence of local availability, **not** that the ZIP is the publisher's latest or that the entire edition is covered. The observed XML header sets are not a case count: in particular, some NPG archives contain both nested ZIPs and loose copies.

| DNO group | Licence areas and original evidence | Documentary evidence and next action |
| --- | --- | --- |
| ENWL | North West: EQ 6.0 only in Tour. | [Secure LTDS portal](https://www.enwl.co.uk/get-connected/network-information/long-term-development-statement/login-to-ltds-secure-area). No edition-specific Stage 2 notes or complete original case verified. Obtain them; don't treat the older snapshot as a failed Stage 2 delivery. |
| NGED | East Midlands, West Midlands, South Wales and South West: current Tour ZIPs contain November fault-level and capacity cases, but headers are **7.0/3.0/3.0/5.0** instead of **8.0/4.0/4.0/6.0**. | [CIM catalogue and supplementary notes](https://connecteddata.nationalgrid.co.uk/dataset/ltds-common-information-model), [version discrepancy #56](https://github.com/piotch/busbar/issues/56). East Midlands is [recorded as **not validated**](../README.md#result-nged-east-midlands-november-2026) in all three cases; other areas' observed headers also don't match the pinned bundle. Confirm applicability rather than override the header. The original May pilot is separate. |
| NPG | Northeast and Yorkshire: November Tour originals contain both case types at matching profile versions. | Publisher [Northeast statement](https://github.com/piotch/busbar/blob/31a05e71cb242d121835ae3037e0eeb14f5782da/definitions/references/npg-northeast-ltds-november-2026.ttl) §19 and [Yorkshire statement](https://github.com/piotch/busbar/blob/31a05e71cb242d121835ae3037e0eeb14f5782da/definitions/references/npg-yorkshire-ltds-november-2026.ttl) §20 independently name v2-1-1. Both Blyth cases are checked against the recorded publisher ZIP and its edition; select and pin a Yorkshire case next. Tour's Northeast ZIP packages the same Blyth case bytes differently, so its outer-ZIP hash is not the edition's. |
| SPEN | SPD and SPM: Tour originals contain EQ 8.0 only. | [SPD](https://spenergynetworks.opendatasoft.com/explore/dataset/spd-ltds-cim-eq-profile/) and [SPM](https://spenergynetworks.opendatasoft.com/explore/dataset/spm-ltds-cim-eq-profile/) list shared Stage 2 case ZIPs and publication notes. Obtain the matching permitted ZIPs and notes separately. The archived EQ-only files do not establish completeness of those editions. |
| SSEN | SHEPD (Scotland): May 2026 EQ 8.0 + SYSCAP 6.0 complete capacity case. SEPD (South): older EQ 6.0 only. | [SHEPD](https://data.ssen.co.uk/dataset/17d2aee2-5248-45d7-a4ce-d09bdfa77b3c) and [SEPD](https://data.ssen.co.uk/dataset/695078a0-bbd8-420b-8383-ee6bf7fc0045) list May and November materials. The SHEPD May case is pinned by Tour's original resource URL and digest. The BSI [May publication notes](https://github.com/piotch/busbar/blob/31a05e71cb242d121835ae3037e0eeb14f5782da/definitions/references/ltds-grid-modelling-v2-1-1.ttl) explicitly govern the cycle; SSEN's own May statement was listed but not retrieved here. The November 2026 SEPD ZIPs and [SEPD statement](https://github.com/piotch/busbar/blob/31a05e71cb242d121835ae3037e0eeb14f5782da/definitions/references/ssen-sepd-ltds-november-2026.ttl) were subsequently saved through the publisher portal in Brave; see the follow-up below. |
| UKPN | EPN, LPN and SPN: older original ZIPs with EQ 6.0 only. | [Shared CIM catalogue and publication notes](https://ukpowernetworks.opendatasoft.com/explore/dataset/ukpn-ltds-cim/). Obtain the matching Stage 2 artefacts through the authorised route, by licence area and edition. Do not treat the older snapshots as evidence that the current editions lack companion profiles. |

## Recorded checks and reproduction

The [Blyth pilot](../npg-blyth.md) explains two of the cases in detail. The reusable runner takes a manifest and local originals, writes a compact JSON report and optionally keeps native reports locally. Each manifest pins the exact package, case, required XML members, and documentary basis for the rule bundle. Saved JSON `edition` labels and documentary `reference` IRIs are historical metadata, not current catalogue keys. All six package hashes occur in `model/files.ttl`; join to current `dcat:Distribution` occurrences by SHA-256 as described in the [integration decisions](../README.md#integration-decisions-and-evidence-roles). Results are raw validation evidence, not automatic additions to `model/data/findings.ttl`.

| Recorded case | File presence | SHACL result |
| --- | --- | --- |
| [NPG Northeast, Blyth Existing Fault Level](results/npg-blyth-faultlevel.json) | Pass | EQ **fail** (2 violating shapes, 6); SC and SCR **pass** |
| [NPG Northeast, Blyth Existing System Capacity](results/npg-blyth-capacity.json) | Pass | EQ **fail** (2 violating shapes, 6); SYSCAP **pass** |
| [SSEN SHEPD, May Existing System Capacity](results/ssen-shepd-capacity.json) † | Pass | EQ **fail** (1 violating shape, 142); SYSCAP **pass** |
| [NGED East Midlands, November, all three cases](../README.md#result-nged-east-midlands-november-2026) | Pass | **Not validated** (version mismatch; Jena not run). Recorded once, in EARL, against the profile bytes; not duplicated here. |

† The rule bundle for SHEPD rests on the BSI Stage 2 Publication Notes, not on SSEN's own May statement, which was not retrieved. Treat this result as weaker evidence than the NPG and SEPD cases until that statement is pinned.

The two Blyth cases share one `EQ.xml` (same SHA-256), so their EQ results are the same measurement of the same bytes, not two findings.

Numbers are sums of distinct focus nodes **per shape**, not counts of unique objects across rules. All six cases were rerun on 28 December 2026 without the class hierarchy, which had caused most of the earlier failures ([explanation](../README.md#class-hierarchy-why-results-changed)). All 142 SHEPD Violations are `PowerElectronicsWindUnit.windGenUnitType` values in the `gb:` namespace instead of `cim:`, the known problem described in the SEPD follow-up below.

**Find originals in our archive by checksum**, not in `data/intermediate/`: every original we hold is in the bucket at `archive/sha256/<sha256>.<ext>`, and `model/files.ttl` lists it with its name, dates and source URL. Use the manifest's pinned hash to fetch the exact bytes. Use the manifest's publisher URL as a fallback when authorised; downloads on rolling links still have to match the recorded bytes. Don't substitute a newer download or a derived Parquet.

```bash
uv run --locked python -m conformance.ltds.recorded \
  conformance/ltds/rollout/manifests/npg-blyth-capacity.json \
  --package /local/path/to/original.zip \
  --document /local/path/to/pinned-statement.pdf \
  --release '/local/unpacked/LTDS Grid Modelling v2-1-1'
```

The command invokes Jena only after file-presence, hash, version and documentary checks. Omit `--release` to run preflight only; exit **2** means unavailable, incomplete or not validated (see JSON for the reason), **1** means input/checksum/tool error, and **0** means SHACL ran and the JSON contains a measured pass or fail. `--native-output` is optional and should point to an ignored directory: native findings can contain publisher object IDs. The current runner uses only the pinned bundle; matched headers alone are not permission to choose it. This rollout records coverage and selected cases, not a DNO ranking or an all-areas completeness claim.

## Follow-up: SSEN South (SEPD), November 2026

All three publisher ZIPs were downloaded through the publisher portal's **Access** button. The raw endpoint returned HTTP 403 from the automated Tour client, which could resolve the portal metadata. These are **separately acquired originals**, not changes to Tour's selected EQ-only archive or the inventory snapshot above. Each ZIP matched the catalogue byte size, passed the ZIP integrity check, and contained exactly the mandatory profile set. See the [fault-level](manifests/ssen-sepd-faultlevel.json), [existing capacity](manifests/ssen-sepd-capacity-existing.json) and [future capacity](manifests/ssen-sepd-capacity-future.json) manifests for source URLs, exact profile paths and hashes.

The [publisher statement](https://github.com/piotch/busbar/blob/31a05e71cb242d121835ae3037e0eeb14f5782da/definitions/references/ssen-sepd-ltds-november-2026.ttl), §§5.2.1, 5.2.4 and 5.2.5.2, names LTDS Grid Modelling v2-1-1 for November 2026. Its PDF p. 66 tells readers not to treat two expected raw engine messages as errors for this publication cycle: `Terminal.RegulatingControl-cardinality` and `PowerElectronicsWindUnit.windGenUnitType-datatype`. The reports retain the original engine severities and count them in the raw verdict. They are evidence to review, not a list of confirmed producer defects.

| November case | EQ | SC | SCR | SYSCAP |
| --- | --- | --- | --- | --- |
| [Existing Fault Level](results/ssen-sepd-faultlevel.json) | **Fail** (1 shape; 1) | Pass | Pass | — |
| [Existing System Capacity](results/ssen-sepd-capacity-existing.json) | **Fail** (1 shape; 1) | — | — | Pass |
| [Future Year 1 System Capacity](results/ssen-sepd-capacity-future.json) | **Fail** (1 shape; 1) | — | — | Pass |

Numbers sum the distinct focus nodes per shape, not unique objects across shapes. The one Violation in each EQ is `PowerElectronicsWindUnit.windGenUnitType-datatype`: the value is `gb:WindGenUnitKind.onshore`, and the profile defines `cim:WindGenUnitKind.onshore`. The statement attributes this to PowerFactory exports, says it will be addressed in Stage 3, and says it should not be considered an error in this publication cycle. With that exception applied, all three SEPD cases have no other Violation.
