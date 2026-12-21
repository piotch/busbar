# Busbar–CIM crosswalk: capacity, load, forecasts and flows

Capacity review under [#9](https://github.com/piotch/busbar/issues/9), following
[the equipment review][equipment]. Scope: the quantity and observation terms
in [`busbar-ontology.ttl`](https://github.com/piotch/busbar/blob/31a05e71cb242d121835ae3037e0eeb14f5782da/busbar-ontology.ttl), not record matching, new
metrics, or a change to the ontology or validation rules.

## Summary

No Busbar term in this area is equivalent to a CIM term, so this review asserts
no OWL mapping.

- **Reuse for SYSCAP data:** `lt:DemandGroup`, `lt:MaxNonCoincidentLoad` for
  outturn and forecast peaks (MVA), and `lt:FirmCapacity`.
- **Keep local:** the `SubstationLoad` bundle, `minimumLoadScalingFactorPercent`,
  `CapacityAssessment` (heatmap and DFES), `FlowObservation` (telemetry) and ECR
  contracted capacity.
- **Never equate:** MW with MVA, firm capacity with headroom or equipment
  ratings, model flows with telemetry, or contracted capacity with network
  capacity.
- **Open:** Heatmaps v2 fields (the release was not accessible), and how each
  publisher's demand groups correspond to substations.

## Evidence and version

- [LTDS Grid Modelling v2-1-1][release], Annex 1 *Grid Modelling Guidelines* v7
  §§4.3.1.4, 4.3.1.6, 4.4–4.6; Annex 2 *Data Exchange Specifications* v7 §5.2
  pp. 62–64; and Appendix 3 RDFS. Profile version IRIs are under
  `http://ofgem.gov.uk/ns/CIM/LTDS/`: EQ = `Equipment/8.0`, SYSCAP =
  `SYSCAP/6.0`, Header = `Header/2.0`, SSH = `SteadyStateHypothesis/4.0`,
  SV = `StateVariables/2.0`. EQ and SYSCAP were in scope for May 2026 Stage 2;
  SSH and SV are available definitions, not May Stage 2 deliveries (Stage 2
  Publication Notes v1 §§1–3).
- The April 2024 [Form of Statement][fos] Table 3 (p. 12) is the legacy load
  layout and accepts MW or MVA. It asks for a prior-year value and a five-year
  forecast, including a clear description of firm capacity. This does not make
  the tabular release identical to the CIM delivery. Ofgem's [May 2026
  derogation][may] allowed one future year at Stage 2 and moved connection
  activity reporting to Capacity Heatmaps. The [November decision][november]
  §§3–4 retained Stage 2 scope for November 2026/2027 and provided for five
  future-year EQ/SYSCAP models at Stage 3. Do not assume a complete five-year
  CIM series just because Table 3 provides five columns.
- Capacity Heatmaps are a **separate exchange** (Form of Statement §6). The
  Stage 2 notes identify [Capacity Heatmaps v2-0-0][heatmap-release] as the May
  2026 baseline. The release was not accessible for this review (HTTP 403);
  heatmap examples below cite the accessible [2024 Information Model][heatmap2024]
  §3.3.1 pp. 12–17, not v2 field definitions. v2 field-level alignment remains
  unverified.

`busbar:` = `https://busbar.example/ns#`; `cim:` = `http://iec.ch/TC57/CIM100#`
(CIM base terms); `lt:` = `http://ofgem.gov.uk/ns/CIM/LTDS/Extensions#` (GB
extensions); `md:` = `http://iec.ch/TC57/61970-552/ModelDescription/1#`
(exchange headers). Heatmap field names are publication fields, not CIM IRIs.

## Crosswalk

| Busbar term or question | Candidate and evidence | Decision |
|---|---|---|
| `SubstationLoad`, `atSubstation`: a substation-level record bundling a prior peak, its forecasts and firm capacity | SYSCAP `lt:DemandGroup` groups EQ busbars via `lt:DemandGroup.BusbarSection`. A group may span interconnected substations, and one substation may have several groups. Separate objects report `lt:MaxNonCoincidentLoad` and `lt:FirmCapacity` (Annex 1 §4.6.1 pp. 85–88). | **Related structure; keep local.** The bundle is not a DemandGroup or a single CIM result. Do not collapse group membership into an exactly-one-substation rule for CIM data. |
| `maxDemand`, `observedYear`, `loadUnit`: observed annual peak in the reported unit | For an **existing** case, SYSCAP `lt:MaxNonCoincidentLoad.maxLoading` or `.maxLoadingSummer` / `.maxLoadingWinter` reports outturn maximum non-coincident demand in MVA. Annex 1 pp. 86–88 specifies either annual or paired seasonal values. | **Conditional correspondence.** Confirm the same group, outturn period, peak calculation, season and quantity before reuse. A timestamped reading, a coincident system peak, and a group non-coincident peak differ. An MW number is not an MVA number. |
| `powerFactor`: power factor at the observed peak | SYSCAP `lt:MaxNonCoincidentLoad.pFAtMaxLoading` and its `pFAtMaxLoadingSummer` / `pFAtMaxLoadingWinter` variants are paired with the matching peak. Positive denotes lagging, negative leading (Annex 1 p. 88). | **Conditional correspondence.** Compare like-for-like peaks and check the source convention. A negative value here describes reactive behaviour, not negative active demand; do not use a signed power-factor field as a flow direction or apply a generic conversion. |
| `firmCapacity`: SubstationLoad value defined locally with an N−1 explanation, in `loadUnit` | SYSCAP `lt:FirmCapacity.firmCapacity` or `.firmCapacitySummer` / `.firmCapacityWinter` in MVA. Existing-case capacity relates to the underlying existing EQ model; the licensee documents its calculation and any group-level deviations (Annex 1 pp. 86–88). | **Related; no general equivalence.** Match the group, season, quantity, operating assumptions and calculation method. Don't infer that every such value uses Busbar's simplified “largest transformer or circuit” rule. The profile's MVA fields report power capacity, not energy in MWh. |
| `DemandForecast`, `demandForecast`, `forecastYear`, `forecastValue`: annual forward peaks linked to the observed-load row | SYSCAP uses the **same** `lt:MaxNonCoincidentLoad` class and MVA fields for future cases, with forecast factors documented by the licensee. The Header's `lt:FullModel.kind` and `md:Model.scenarioTime` supply case/effective-time context; `md:Model.created` is serialization time (Annex 2 §5.2 pp. 62–64). Firm capacity is omitted in future SYSCAP cases (Annex 1 p. 87). | **Related, conditional by group and case.** Don't infer outturn vs forecast from the quantity term alone, or use serialization/publication year as the forecast horizon. Keep horizon, forecast vintage, assumptions and group definition; missing future firm capacity is not zero. May 2026's first-year forecasts could have been made in 2025 (Stage 2 notes §6.1). |
| `minimumLoadScalingFactorPercent`: minimum/maximum load ratio | FoS Table 3 Note 8 allows the scaling factor to be documented with the table or in a generic statement. SYSCAP §4.6.1 provides peak/firm-capacity quantities, not a minimum-load factor. | **Local in this review.** Preserve the base and definition from the applicable publication; don't infer it from a SYSCAP forecast or treat it as utilization or power factor. |
| `CapacityAssessment`, `headroomMW`, `category`, `scenario`, `year`, `ragStatus`: heatmap or DFES assessment | The **2024** heatmap model separates `demandAvailableCapacity`, `generationAvailableCapacity` and `reversePowerFlowAvailableCapacity` (MVA), and separate demand/generation constraint statuses and limiting factors. Availability considers connected/contracted capacity and other constraints, with publisher-documented RAG methods. SYSCAP reports demand and firm capacity, not those headroom or status fields. | **Related; keep local.** There is no general “firm capacity minus peak” or MW↔MVA mapping. Record import/export direction, limiting factor (thermal, voltage, fault level, etc.), methodology, scenario, time and unit. A publisher's RAG status is a classification, not a numeric capacity. DFES and v2 heatmap fields need their own evidence. |
| `SeasonalRating`, `ratingMVA`, `nominalRatingMVA`, `emergencyRatingMVA`: circuit or transformer ratings | EQ `cim:CurrentLimit.normalValue` / `lt:CurrentLimitDataPoint.normalValue` for circuit limits in A; `cim:PowerTransformerEnd.ratedS` for normal winding apparent power; `cim:ApparentPowerLimit.normalValue` and `lt:ApparentPowerLimitDataPoint.normalValue` for applicable transformer operational limits. See Annex 1 §§4.3.1.4, 4.3.1.6 and [equipment review][equipment]. | **Related, not firm capacity or headroom.** Compare asset/terminal, current vs apparent power, season, duration and direction. The same MVA unit does not make a nameplate winding rating, an emergency terminal limit and a DemandGroup capacity interchangeable. |
| `FlowObservation`, `timestamp`, `activePowerMW`, `reactivePowerMVAr`, `currentAmps`, `generationMW`, `demandMW`: time-stamped measurement | SV `cim:SvPowerFlow.p` / `.q` and `cim:SvPowerFlow.Terminal` describe solved flows; SSH `cim:EnergyConsumer.p` / `.q` are case inputs. Annex 1 §§4.4.1, 4.5.2. Neither pair supplies telemetry, observed current, or observed demand and generation totals as such. | **Related numerical quantities, not the same observations.** Keep actual telemetry separate from model inputs/results. A signed net flow cannot by itself recover the separate generation and demand totals, nor is it a current reading. Preserve sample time/window, measurement point, aggregation and sign convention. Wider CIM measurement profiles were not reviewed. |
| ENWL ECR capacity (boundary with [#40](ecr-cim-alignment.md)) | ECR reports project-level connection agreement amounts, including connected export and accepted changes. None of SYSCAP demand, network firm capacity, headroom or a terminal equipment limit measures those contractual quantities. | **Separate subjects and purposes.** Keep the ECR definitions local and unchanged; do not combine contract values and network capabilities because they share a unit. |

For example, if two busbar loads peak at different times, the sum of their
individual peaks is not the maximum of their simultaneous total. Before
comparing a published peak with either number, check the publisher's group
membership, aggregation and non-coincidence method. Similarly, a heatmap can
report a fault-level or contracted-capacity restriction even when a simple
difference between thermal firm capacity and observed load appears positive.

## Result and follow-up

No OWL equivalence or property changes are justified. Use native SYSCAP terms for
identified profile objects; keep local Table 3 bundles, heatmap/DFES assessments
and telemetry as distinct kinds of record. For any eventual alignment, record
the **subject, quantity and unit, direction and sign convention, time/window and
season, case and forecast vintage, and calculation basis**. Field-level v2
heatmap mappings and any publisher-specific group correspondences remain open
until the versioned definitions or source evidence are available.

[equipment]: cim-ltds-equipment-crosswalk.md
[release]: https://cim.bsigroup.com/releases/ltds/ltds-grid-modelling-v2-1-1-r15/
[fos]: https://www.ofgem.gov.uk/sites/default/files/2024-04/Form%20of%20Long%20Term%20Development%20Statement%20300424.pdf#page=12
[may]: https://www.ofgem.gov.uk/sites/default/files/2026-05/LTDS-CIM-Stage-2-and-3-Extension-Derogation-Letter.pdf
[november]: https://www.ofgem.gov.uk/sites/default/files/2026-11/LTDS-stage-3-request-decision.pdf#page=7
[heatmap-release]: https://cim.bsigroup.com/releases/75_ltds-capacity-heatmaps/ltds-capacity-heatmaps-v2-0-0-r16/
[heatmap2024]: https://www.ofgem.gov.uk/sites/default/files/2024-04/Capacity%20Heatmaps%20Appendix%201%20-%20Information%20Model.pdf#page=12
