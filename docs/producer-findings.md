# What we found in publishers' data

Generated from `model/data/findings.ttl` by `model/findings.py`. Do not edit by hand.

Each finding was checked against the files in our archive on the date given.
Status: **open** (not yet raised with the publisher), **reported**, **resolved**.

## National Grid Electricity Distribution

### November 2026 files declare older profile versions than May 2026

*correctness · open · found 2026-12-19* · `findings/nged-2026-11-older-profiles`

Files of the 2026-02 cycle (November 2026) declare Equipment 7.0, ShortCircuit 3.0, ShortCircuitResult 3.0 and SYSCAP 5.0. Files of the 2026-01 cycle (May 2026) declared Equipment 8.0, ShortCircuit 4.0, ShortCircuitResult 4.0 and SYSCAP 6.0. Either the declarations are wrong or the release went back to older profiles; either way, users need to know which.

About:

- `uk/dno/nged/ltds-cim/emids/packages/2026-11-30/emids-zip`
- `uk/dno/nged/ltds-cim/swales/packages/2026-11-30/swales-zip`
- `uk/dno/nged/ltds-cim/swest/packages/2026-11-30/swest-zip`
- `uk/dno/nged/ltds-cim/wmids/packages/2026-11-30/wmids-zip`

### Case zip versions written v1.0 instead of v1

*consistency · open · found 2026-12-19* · `findings/nged-version-written-v1-0`

The LTDS naming rule ends case zip names with _v\<version>, a whole number counting corrections. NGED writes _v1.0 in May and November 2026 (for example LTDS_EMIDS_2026-02_FaultLevel_Existing_v1.0.zip). Minor, but a strict parser rejects it.

About:

- `uk/dno/nged/ltds-cim/emids/packages/2026-05-28/emids-zip`
- `uk/dno/nged/ltds-cim/emids/packages/2026-11-30/emids-zip`
- `uk/dno/nged/ltds-cim/swales/packages/2026-05-28/swales-zip`
- `uk/dno/nged/ltds-cim/swales/packages/2026-11-30/swales-zip`
- `uk/dno/nged/ltds-cim/swest/packages/2026-05-28/swest-zip`
- `uk/dno/nged/ltds-cim/swest/packages/2026-11-30/swest-zip`
- `uk/dno/nged/ltds-cim/wmids/packages/2026-05-28/wmids-zip`
- `uk/dno/nged/ltds-cim/wmids/packages/2026-11-30/wmids-zip`

## Northern Powergrid

### A fault level case contains a SYSCAP file

*correctness · open · found 2026-12-19* · `findings/npg-2026-05-south-humber-fault-level-has-syscap`

In the May 2026 Yorkshire package, South Humber's Existing Fault Level Case.zip contains SYSCAP.xml (SYSCAP 6.0). SYSCAP belongs to the system capacity cases.

About:

- `uk/dno/npg/ltds-cim/npgy/fault-level-existing/2026-05-28/south-humber/syscap`

### A file named EQ.xml is a SYSCAP model

*correctness · open · found 2026-12-19* · `findings/npg-2026-05-tynemouth-eq-is-syscap`

In the May 2026 Northeast package, Tynemouth's Existing Fault Level Case.zip holds EQ.xml, but the file declares the SYSCAP 6.0 profile. The equipment model for that case is missing, and a SYSCAP model sits where the fault level case expects none.

About:

- `uk/dno/npg/ltds-cim/npgn/fault-level-existing/2026-05-28/tynemouth/syscap`

### Every CIM file is shipped twice

*consistency · open · found 2026-12-19* · `findings/npg-2026-11-every-file-twice`

The November 2026 packages hold each XML file twice: once loose and once inside a per-case zip (Northeast 117 and 117, Yorkshire 90 and 90). A user cannot tell which copy is meant without comparing checksums.

About:

- `uk/dno/npg/ltds-cim/npgn/packages/2026-11-30/northern-powergrid-northeast-november-2026-cim0-zip`
- `uk/dno/npg/ltds-cim/npgy/packages/2026-11-30/northern-powergrid-yorkshire-november-2026-cim0-zip`

### No future-year system capacity case in November 2026

*completeness · open · found 2026-12-19* · `findings/npg-2026-11-no-future-year-case`

The November 2026 packages (published 2026-11-30) contain no future-year system capacity case for either licence area. The May 2026 packages had one. A Northeast package we first saw on 2026-12-15 has one; we hold no Yorkshire equivalent.

About:

- `uk/dno/npg/ltds-cim/npgn/packages/2026-11-30/northern-powergrid-northeast-november-2026-cim0-zip`
- `uk/dno/npg/ltds-cim/npgy/packages/2026-11-30/northern-powergrid-yorkshire-november-2026-cim0-zip`

### CIM file names do not follow the LTDS naming rule

*consistency · open · found 2026-12-19* · `findings/npg-file-names-ignore-ltds-rule`

LTDS Grid Modelling Annex 2 (v7, section 5.2) names case zips LTDS_\<area>_\<year>-\<period>_\<case>_v\<version>.zip. NPG uses free names that change between releases ("Existing Fault Level Case.zip", "NPgN_ Knaresborough Future System Capacity Case.zip"). Cycle and version cannot be read from the name, so we identify NPG editions by date.

About:

- `uk/dno/npg/ltds-cim/npgn/packages/2026-05-27/northeast-cim-files-dec-25-zip`
- `uk/dno/npg/ltds-cim/npgn/packages/2026-05-28/ltds-cim-northeast-may26-zip`
- `uk/dno/npg/ltds-cim/npgn/packages/2026-11-30/northern-powergrid-northeast-november-2026-cim0-zip`
- `uk/dno/npg/ltds-cim/npgn/packages/2026-12-15/northern-powergrid-northeast-cim-zip`
- `uk/dno/npg/ltds-cim/npgy/packages/2026-05-27/yorkshire-cim-files-dec-25-zip`
- `uk/dno/npg/ltds-cim/npgy/packages/2026-05-28/ltds-cim-yorkshire-may-26-zip`
- `uk/dno/npg/ltds-cim/npgy/packages/2026-11-30/northern-powergrid-yorkshire-november-2026-cim0-zip`

### The portal gives the same 2023 date to two different packages

*dating · open · found 2026-12-19* · `findings/npg-portal-date-predates-packages`

NPG's portal gave 2023-11-08 as the date of both the December 2025 and the May 2026 CIM packages, for both licence areas. The packages differ, and the date predates both. We use the date we first saw each package instead (def:wrongIssued in model/sources.ttl).

About:

- `uk/dno/npg/ltds-cim/npgn/packages/2026-05-27/northeast-cim-files-dec-25-zip`
- `uk/dno/npg/ltds-cim/npgn/packages/2026-05-28/ltds-cim-northeast-may26-zip`
- `uk/dno/npg/ltds-cim/npgy/packages/2026-05-27/yorkshire-cim-files-dec-25-zip`
- `uk/dno/npg/ltds-cim/npgy/packages/2026-05-28/ltds-cim-yorkshire-may-26-zip`

## Scottish and Southern Electricity Networks

### Connection voltage given as a level, not in kV

*correctness · open · found 2026-12-20* · `findings/ssen-2026-11-ecr-voltage-levels-not-kv`

In the ECR of 13 November 2026 (Part 1, 1 MW and above), the column "Point of Connection (POC) Voltage (kV)" holds a voltage level instead of a number in 11 of 1,318 rows: "HV" (7 rows) and "EHV" (4 rows). Those rows cannot be filtered or compared by voltage.

About:

- `uk/dno/ssen/ecr/2026-11-13/csv`

## UK Power Networks

### Two different files with the same name and date

*dating · open · found 2026-12-19* · `findings/ukpn-2026-11-30-table-3a-two-versions`

We downloaded ukpn-ltds-table-3a-load-data-observed.csv twice on 2026-12-09 and got two different files. The publisher dated them 2026-11-30 at 17:29 and 17:16 UTC; the file we downloaded later carries the earlier time. Nothing in the name or the catalogue says which is current, or what changed.

About:

- `uk/dno/ukpn/ltds-table-3a-load-data-observed/2026-11-30T1716/csv`
- `uk/dno/ukpn/ltds-table-3a-load-data-observed/2026-11-30T1729/csv`
