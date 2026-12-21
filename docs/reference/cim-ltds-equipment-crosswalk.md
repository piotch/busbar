# Busbar–CIM crosswalk: circuits and transformers

Equipment review under [#9](https://github.com/piotch/busbar/issues/9), following
[the sites and topology review][topology]. This compares
[`busbar-ontology.ttl`](https://github.com/piotch/busbar/blob/31a05e71cb242d121835ae3037e0eeb14f5782da/busbar-ontology.ttl) with LTDS exchange semantics.
It is a crosswalk, not an RDF mapping, a conversion specification, or a claim
that a particular DNO's table rows correspond to particular CIM objects.

## Summary

No Busbar term in this area is equivalent to a CIM term, so this review asserts
no OWL mapping.

- **Reuse for identified CIM objects:** the profiled equipment classes
  (`cim:ACLineSegment`, `cim:Breaker`, `cim:Disconnector`, `cim:PowerTransformer`
  and others), `cim:Switch.normalOpen` for a switch's normal position,
  `cim:Conductor.length` for one segment's length, and
  `cim:PowerTransformerEnd.ratedU` for a known winding's rated voltage.
- **Keep local:** `Circuit` (a row can span several segments), transformer-level
  ratings, the `vectorGroup` text and the two/three-end layout.
- **Never substitute:** tabular percentage impedances for segment or end values,
  or circuit MVA ratings for terminal current limits in A.
- **Open:** which CIM objects a DNO's table rows correspond to, and how source
  tables order transformer ends.

## Evidence and profile scope

- [LTDS Grid Modelling v2-1-1][release], Annex 1 *Grid Modelling Guidelines* v7
  and Appendix 3 RDFS: EQ = `http://ofgem.gov.uk/ns/CIM/LTDS/Equipment/8.0`,
  SC = `http://ofgem.gov.uk/ns/CIM/LTDS/ShortCircuit/4.0`. Both were in scope in
  the May 2026 Stage 2 publication (Publication Notes v1 §§1–3).
  SSH (`http://ofgem.gov.uk/ns/CIM/LTDS/SteadyStateHypothesis/4.0`) is cited to
  distinguish switch state from normal position; it was not in scope for that
  publication. SC describes equipment characteristics, not fault levels at
  nodes; those are in the separate SCR profile. These are version-specific
  findings, not claims about every later delivery.
- Ofgem's April 2024 [Form of Statement][form], Tables 1–2 (pp. 10–11), gives
  the legacy circuit and transformer source layouts. Stage 2 Publication Notes
  §3 identifies differences in requirements, units, snapshot dates and data
  processes between those tables and the CIM exchange. Neither source is a
  row-to-object cross-reference.

`cim:` = `http://iec.ch/TC57/CIM100#` (IEC base terms); `lt:` =
`http://ofgem.gov.uk/ns/CIM/LTDS/Extensions#` (GB extensions). Local terms in
column one belong to `https://busbar.example/ns#`. A conditional correspondence
says when a term is meaningful for a particular identified object; it does not
assert class/property equivalence or implement a transformation.

## Circuits, switches and terminals

| Busbar term or source field | CIM/LTDS candidate and evidence | Review decision |
|---|---|---|
| `Circuit`: a line, cable or switch between two local nodes | EQ `cim:Line` (container), `cim:ACLineSegment` (conducting equipment) and `cim:Equipment.EquipmentContainer` (property). Annex 1 §4.3.1.3 pp. 20–21 uses a `Line` with at least one segment, represents parallel circuits sharing a right-of-way individually, and represents tapped sections individually. Several segments may describe different impedances or ratings within a circuit. | **Related; keep `Circuit` local.** A circuit row may describe a route across several series sections, a single segment, or a switch. Neither EQ class represents that entire set. Reuse the native class only for an identified container or device at the right granularity. |
| `equipmentType`: local string such as `ACLineSegment`, `Breaker`, `LoadBreakSwitch`, `Disconnector`, `DisconnectingCircuitBreaker` | EQ has the corresponding `cim:` classes and `lt:SwitchDisconnector`. Annex 1 §4.3.1.2 pp. 18–20 allows `cim:Disconnector` as a general non-breaker switch representation, with more specific subtypes where desired. | **Conditional class reuse, not a field equivalence.** A known profiled equipment class is more precise than a local text label. No automatic class assertion from a text label or implication that the local enum is exhaustive. |
| `node1` / `node2`: circuit endpoints | EQ `cim:Terminal.ConductingEquipment` and `cim:Terminal.ConnectivityNode`; `cim:ACDCTerminal.sequenceNumber` orders a device's terminals. Annex 1 §4.3.1.3 diagrams and Appendix 3 EQ. | **Related pattern.** A circuit endpoint is not a Terminal or its sequence number. An aggregate row may skip intermediate junctions; a direct mapping of “Node 1/2” to device sequence numbers needs source evidence, including orientation. |
| `lineName`: name on a local circuit | EQ `cim:IdentifiedObject.name` of a `cim:Line`, `cim:ACLineSegment` or switching device. The property definition allows non-unique human-readable text. | **Conditional name reuse.** Determine which object is named; the same displayed name is not an identifier or a join. |
| `lengthKm`: length of the local circuit | EQ `cim:Conductor.length` is a **segment** length, in km in the LTDS guidance (§4.3.1.3 p. 21). Form of Statement Table 1 reports circuit length in km. | **Conditional direct reuse** only when the source value describes that one segment and the same length quantity. A circuit total is not each segment's length; keep it local unless its route and aggregation are known. |
| `normallyOpen`: open in normal operation | EQ `cim:Switch.normalOpen` (Annex 1 §4.3.1.2 pp. 19–20) is a device's normal position; SSH `cim:Switch.open` is the position assumed in a model situation (§4.4.1). | **Conditional direct reuse** for a confirmed switch's normal position, not a particular snapshot's state, an outage, or an attribute of a whole `Line`. |
| Table 1 impedance and susceptance (source context, not new Busbar properties) | EQ `cim:ACLineSegment.r`, `.x`, `.bch` give positive-sequence values for the **entire segment**; SC `.r0` / `.x0` are zero-sequence quantities (Annex 1 pp. 21, 68). Table 1 uses a stated base for percentage impedance (100 MVA suggested) and may allow an X/R ratio instead of separate values. | **Related; no direct field mapping.** Verify sequence, base voltage and power, units, object extent and the meaning of any equivalents before converting. Never treat a ratio or a percentage as a segment's absolute impedance. |
| `SeasonalRating`, `seasonalRating`, `season`, `ratingMVA` on a circuit | EQ `cim:OperationalLimitSet.Terminal`, `cim:CurrentLimit.normalValue` and `cim:OperationalLimit.OperationalLimitType`; the scheduled variant uses `lt:CurrentLimitSeries`, `lt:CurrentLimitDataPoint.normalValue` and `lt:RepeatingScheduleInterval.startAt` (Annex 1 §4.3.1.4 pp. 21–26). These circuit limits are in A. SC `lt:Breaker.shortCircuitBreakingCapacity3Phase` is instead a short-circuit capability in kA (pp. 68–69). | **Related structure; no quantity equivalence.** A seasonal circuit MVA rating isn't the same as a terminal current limit, duration class, or fault-interruption capability. Keep the quantity/unit, terminal or circuit scope, and applicable season explicit. |

For example, a tabular A–B circuit can correspond to an EQ `Line` containing
A–X and X–B `ACLineSegment`s. X need not appear in the table. One row neither
identifies a segment nor implies that the same rating applies to both. A second
circuit in the same right-of-way is not a second segment of the first circuit.

## Transformers, ends and ratings

| Busbar term or source field | CIM/LTDS candidate and evidence | Review decision |
|---|---|---|
| `Transformer`: a device relating HV/LV nodes, with an optional third end | EQ `cim:PowerTransformer`, one `cim:PowerTransformerEnd` per winding, joined by `cim:PowerTransformerEnd.PowerTransformer` (Annex 1 §4.3.1.5 pp. 26–29). The CIM class covers more general coupled-winding and phase-shifting devices. | **Related; the target class is broader than the local end convention.** Use native `PowerTransformer` for identified model equipment; do not make Busbar's two/three-end layout or mandatory substation assignment a CIM constraint. |
| `end1Node`, `end2Node`, `end3Node`: local connections by numbered side | EQ `cim:TransformerEnd.endNumber`, `cim:TransformerEnd.Terminal` and `cim:Terminal.ConnectivityNode`. The end definition places the highest-voltage winding at end 1 and explicitly says end number need not match terminal sequence number. | **Related traversal, not a property alias.** Choose the source-matched end, then traverse through its terminal to the node. End 2/3 cannot be assigned by a terminal number or by inferring actual power direction. |
| `inSubstation` / `hasTransformer`: a local functional substation and its transformer | EQ `cim:Equipment.EquipmentContainer` and `cim:Equipment.AdditionalEquipmentContainer`; Annex 1 §4.3.1.11 pp. 53–56 distinguishes equipment containment, voltage levels and connectivity. | **Related; keep local granularity.** CIM equipment containment doesn't classify which Busbar substation function an asset serves or justify a universal one-substation rule. |
| `voltage1KV`, `voltage2KV`, `voltage3KV`: per-side kV in the local model | EQ `cim:PowerTransformerEnd.ratedU` is winding rated voltage; `cim:TransformerEnd.BaseVoltage` refers to a base voltage, used e.g. for per-unit calculations (Appendix 3 EQ; Annex 1 pp. 28–29). | **Related; unresolved source basis.** Reuse `ratedU` only for a known end's winding rating on the same voltage basis. A bus nominal voltage, winding rating, and per-unit reference are not interchangeable because all are reported in kV. |
| `nominalRatingMVA`, `emergencyRatingMVA`: local transformer-level fields | EQ `cim:PowerTransformerEnd.ratedS` is normal apparent power at the winding. Annex 1 §4.3.1.6 pp. 31–38 uses terminal limits with `lt:ApparentPowerLimitSeries` for normal-direction seasonal ratings and `cim:ApparentPowerLimit.normalValue` for a static reverse-flow limit, qualified by limit type and direction. | **Related; no direct substitution.** A whole-transformer nominal rating isn't automatically a rating for every end. An emergency value needs an applicable end/terminal, direction and duration before it can be interpreted as an operational limit. |
| `vectorGroup`: local text field | EQ `cim:PowerTransformerEnd.connectionKind`; SC `cim:PowerTransformerEnd.phaseAngleClock` (Annex 1 pp. 28–29, 68–69). Appendix 3 EQ/SC do not exchange a whole-transformer `cim:PowerTransformer.vectorGroup` field. | **Related components; retain the source value.** End connection kinds and clocks are not a text alias; producing a group label would require verified end order and notation. |
| Table 2 transformer impedance (source context, not new Busbar properties) | EQ `cim:PowerTransformerEnd.r` / `.x` use a star-model end representation; SC `.x0` adds zero-sequence reactance (Annex 1 pp. 28–29, 68–69). The tabular transformer percentages have a stated base and may describe an impedance between windings. | **Related; no field substitution.** An end value is not a winding-pair or row-level impedance. Verify the source basis, winding pairing, sequence and equivalent-circuit convention first. |

## Result and next steps

Make no OWL equivalence, subclass, property or cardinality changes from this
review. A class or quantity can be reused when its object and semantics are
known; neither common spelling nor common units prove that. This review
provides a starting point for the separate capacity/ratings review (#9),
especially the distinction between equipment ratings and operational limits.
Representative source documentation and corresponding model views would be
needed before proposing normative mappings for real published records.

[topology]: cim-ltds-grid-crosswalk.md
[release]: https://cim.bsigroup.com/releases/ltds/ltds-grid-modelling-v2-1-1-r15/
[form]: https://www.ofgem.gov.uk/sites/default/files/2024-04/Form%20of%20Long%20Term%20Development%20Statement%20300424.pdf#page=10
