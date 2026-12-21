# Busbar–CIM crosswalk: sites, substations and topology

First review under [#9](https://github.com/piotch/busbar/issues/9). This covers
`busbar:` domain classes and properties in [`busbar-ontology.ttl`](https://github.com/piotch/busbar/blob/31a05e71cb242d121835ae3037e0eeb14f5782da/busbar-ontology.ttl),
not the `grid:` ECR classifications reviewed in [#40](ecr-cim-alignment.md).
The decisions below are about meaning, not record identity. This review changes
no RDF axioms and does not convert or link records inside publications.

## Summary

No Busbar term in this area is equivalent to a CIM term, so this review asserts
no OWL mapping.

- **Reuse for CIM data:** `cim:ConnectivityNode` for an explicitly identified EQ node.
- **Keep local:** `Site`, functional `Substation`, the `GridSupplyPoint` /
  `BulkSupplyPoint` / `PrimarySubstation` roles, `hasRole`, `suppliedBy`, and
  `Node` for tabular endpoints.
- **Related only:** `cim:Substation` (an equipment container, not a site or a
  function), `cim:Location`, the `GSP` / `BSP` / `Primary` type names, and
  `cim:TopologicalNode`.
- **Open:** how each DNO groups substation functions into containers, and
  whether source node codes persist or match mRIDs.

## Evidence and version

- **CIM/LTDS:** [LTDS Grid Modelling v2-1-1][release], Annex 1 *Grid Modelling
  Guidelines* v7, Appendix 2 *LTDS Information Model Extension Definitions and
  Diagrams* v5, and Appendix 3 RDFS. The profile version IRIs are EQ
  (`http://ofgem.gov.uk/ns/CIM/LTDS/Equipment/8.0`), TP
  (`http://ofgem.gov.uk/ns/CIM/LTDS/Topology/2.0`), and GL
  (`http://ofgem.gov.uk/ns/CIM/LTDS/GeographicalLocation/2.0`).
  Stage 2 Publication Notes v1 §§1–3 pin this release to May 2026: EQ was in
  scope; TP and GL were definitions in the bundle, not May Stage 2 deliveries.
  Ofgem's [November 2026 decision][stage3] §§1–4 also keeps Stage 2 scope for
  November 2026 and 2027 and removes GL from Stage 3. Do not infer which profile
  version is in a later delivery from this review.
- **Source boundary:** the April 2024 [Form of Statement][form] pp. 10–11
  shows circuit and transformer tables using substation/busbar endpoint fields.
  Stage 2 Notes §3 distinguishes these tabular outputs from the CIM exchange;
  it warns that scope, snapshot dates and processes can differ. We reviewed
  both definitions, but did not verify correspondence for individual records.

`busbar:` = `https://busbar.example/ns#`; `cim:` =
`http://iec.ch/TC57/CIM100#` (CIM base terms); `eu:` =
`http://iec.ch/TC57/CIM100-European#` (European extension); `lt:` =
`http://ofgem.gov.uk/ns/CIM/LTDS/Extensions#` (GB LTDS extension).
`Class`, `property` and `instance pattern` below refer to the target's RDF
representation. “Broader target” describes a candidate's scope, not an OWL
subclass assertion.

## Sites and substation functions

| Busbar term | CIM/LTDS candidate and evidence | Review decision |
|---|---|---|
| `Site`: the physical place, possibly hosting multiple functions | GL `cim:Location` (class), reached with `cim:PowerSystemResource.Location` (property). Annex 1 §4.3.3 pp. 70–71 distinguishes a resource from its spatial description using position points and a CRS. | **Related; keep the site local.** `Location` can describe a site, but it does not establish its identity or partition it by function. `cim:Substation` is an equipment container, not a place identity. |
| `Substation`: equipment at a site grouped by one network function | EQ `cim:Substation` (class under `cim:EquipmentContainer`), with `cim:Substation.VoltageLevels` (property); Annex 1 §4.3.1.11 pp. 53–54. | **Related; granularity unresolved.** The EQ class groups equipment, but its definition does not require one container per Busbar function or one per physical site. A correspondence needs evidence about which equipment and functions the publisher grouped together. |
| `hasRole`: a site hosts a functional substation | EQ `cim:PowerSystemResource.PSRType` (property), whose target is a `cim:PSRType` classification object. Annex 1 §4.3.1.11 p. 54. | **Local.** Site → functional substation is not equipment container → type; the two relationships can coexist. |
| `TransformerSubstation`; `SwitchingStation`: step-down/step-up vs switching without transformers | EQ `cim:Substation` (class) covers both switching and voltage transformation; `SwitchingStation` is an Annex 1 §4.3.1.11 p. 54 `PSRType` name (instance pattern). | **Broader target** for the general class; **related** typing for switching. Neither warrants importing Busbar's voltage, transformer-presence or disjointness rules into CIM. |
| `GridSupplyPoint`: a transformer substation function at the transmission/distribution interface | EQ `cim:Substation` typed with `cim:PSRType` named `GSP` (Annex 1 p. 54). The separately defined EQ `lt:GridSupplyPoint` groups `eu:BoundaryPoint` instances through `lt:GridSupplyPoint.BoundaryPoint`. Each boundary point designates a `cim:ConnectivityNode` through `eu:BoundaryPoint.ConnectivityNode` (Annex 1 pp. 57–59, Appendix 2 §1.11.2 p. 58, Appendix 3 EQ). | **Related, not equivalent.** The substation container, the LTDS interface and its individual boundary nodes play different roles. The same `GSP` name can also describe a supplying region in EQ (p. 53); that region is not the point or the equipment. |
| `BulkSupplyPoint`; `PrimarySubstation`: operational roles in the local supply hierarchy | EQ `cim:Substation` with `cim:PSRType` named `BSP` or `Primary` (instance patterns, Annex 1 p. 54). LTDS guidance does not include the BSP type in Scottish full models. | **Related; retain local classes.** The typing pattern is not a set of standard class IRIs and doesn't establish fixed voltage transitions or an upstream path. |
| `suppliedBy`: upstream substation relation | EQ `cim:Substation.Region` (property), with a `cim:SubGeographicalRegion` for the supplying GSP in the LTDS containment pattern (Annex 1 pp. 53–54). | **Local.** Containment is not an electrical connectivity, immediate feeder or power-flow assertion. Review separately whether the local “next upstream” comment and transitive axiom are intended to mean the same thing. **Resolved:** `suppliedBy` is now the direct link only, and the new transitive `suppliedByTransitive` covers any upstream substation. |

For example, at a site hosting both BSP and primary functions, Busbar can
represent one `Site` and two functional `Substation` individuals. The EQ
profile doesn't let us infer whether the publisher used one or two containers.
An EQ type name is classification evidence, not a count of physical sites or
functions. A GL geometry, if supplied in another exchange, would describe a
location, not settle that count either.

## Connectivity and topology

| Busbar term | CIM/LTDS candidate and evidence | Review decision |
|---|---|---|
| `Node`: electrical point identified by a source node code, including circuit tees/project ends | EQ `cim:ConnectivityNode` (class) is a zero-impedance junction for terminals of AC conducting equipment. EQ `cim:Terminal.ConnectivityNode` (property) relates a terminal to the junction, not to another terminal. | **Related; conditional reuse.** Use the CIM class directly for an explicitly identified EQ connectivity node. The local `Node` also covers tabular endpoints; no general class or code equivalence follows. |
| `Node` interpreted as a bus in a model state | TP `cim:TopologicalNode` (class) and `cim:ConnectivityNode.TopologicalNode` (property). Annex 1 §4.5.1 pp. 78–79 describes topology processing that collapses closed switches and zero-impedance branches; the class definition in Appendix 3 distinguishes manually maintained planning buses. | **Related only for state-specific or explicitly modelled buses.** A tabular busbar name cannot choose between equipment connectivity and processed topology. Two EQ nodes on different sides of a breaker can correspond to one TP node when closed, and two when open. |
| `hasNode` / `inSubstation`: direct association between a functional substation and a local node (or transformer in the latter case) | EQ `cim:ConnectivityNode.ConnectivityNodeContainer` and `cim:ConnectivityNodeContainer.ConnectivityNodes` (properties); Annex 1 §4.3.1.11 pp. 53–54 permits a `cim:Line`, `cim:VoltageLevel`, or `cim:Substation` as container. `cim:VoltageLevel.Substation` connects a voltage level to its substation. | **Related, not equivalent properties.** A node can be associated with a substation indirectly through a voltage level, or have a line container without a substation. The transformer case is equipment containment and needs its own review. |
| `node1` / `node2`: circuit endpoints | EQ `cim:Terminal.ConnectivityNode` and `cim:Terminal.ConductingEquipment` (properties) qualify the connection through a Terminal. | **Related pattern**, not interchangeable properties. Determine what equipment and terminals a source circuit row represents in the equipment review; don't infer terminal ordering or cardinality from the headings. |
| Source node code vs model identity | EQ `cim:IdentifiedObject.mRID` (property), issued by the model authority and unique within the exchange context; CIMXML can encode it via RDF identity. Stage 2 Publication Notes §6.1 p. 6 say most identifiers should be consistent within a DNO's May 2026 models but may differ from November 2025. | **Unresolved identity; keep separate.** Neither equal spelling nor a substation/busbar name establishes a match or persistence. The model authority and edition context matter. |

## Result and next steps

Keep the local `Site`, `Substation`, and `Node` distinctions and all existing
ontology constraints for now. For data explicitly identified as CIM objects,
use the native class instead of retyping from a local label. There is no
justified blanket equivalence or subclass axiom from this first review.

Before introducing any normative mapping, check how representative DNO
publications group substation functions and identify terminal endpoints, and
which assumptions about containment, area membership and direct upstream links
hold across the intended scope. Continue #9 with equipment, capacity/forecasts,
organisation and role semantics, and a wider identifier/OWL-constraint review.
Publication metadata belongs to [#41][issue41]; record matching and assessment
runs are not part of this crosswalk.

[release]: https://cim.bsigroup.com/releases/ltds/ltds-grid-modelling-v2-1-1-r15/
[form]: https://www.ofgem.gov.uk/sites/default/files/2024-04/Form%20of%20Long%20Term%20Development%20Statement%20300424.pdf#page=10
[stage3]: https://www.ofgem.gov.uk/sites/default/files/2026-11/LTDS-stage-3-request-decision.pdf#page=6
[issue41]: https://github.com/piotch/busbar/issues/41
