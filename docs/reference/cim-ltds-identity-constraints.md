# Busbar–CIM review: identifiers and OWL constraints

Cross-cutting review for [#9](https://github.com/piotch/busbar/issues/9), based
on the [Busbar grid ontology](https://github.com/piotch/busbar/blob/31a05e71cb242d121835ae3037e0eeb14f5782da/busbar-ontology.ttl) and the earlier [topology](cim-ltds-grid-crosswalk.md)
and [equipment](cim-ltds-equipment-crosswalk.md) reviews. It separates what
identifies an object from what helps validate an exchange. It changes no RDF
axioms, validation rules, or publication data and implements no record matching.

## Summary

This review recommends no global identity key, equality, cardinality or
domain/range change.

- **Identifiers denote different things:** a CIM mRID names an object, a model
  header UUID names a model, source codes and names are publisher labels, and
  publication IRIs and checksums name datasets and files. Never join across them
  on matching strings.
- **Persistence is unproven:** May 2026 evidence says only that most mRIDs agree
  within one DNO's cycle. Leave identity unresolved where evidence is missing.
- **OWL axioms are not validation:** an exact-one restriction does not flag a
  missing value, and a domain or range infers types rather than reporting
  errors. Use SHACL or CSVW for checks on supplied data.
- **Two concrete fixes to consider first:** the `suppliedBy` transitive axiom
  contradicts its “next upstream” comment, and `atSubstation` forces demand
  groups and measurement points to be substations. Both are now fixed in the
  ontology; see the notes in the axiom table below.

## What an identifier denotes

Primary evidence: [LTDS Grid Modelling v2-1-1][release] for May 2026 Stage 2;
Annex 1 *Grid Modelling Guidelines* v7 pp. 5, 15, 90; Annex 2 *Data Exchange
Specifications* v7 pp. 62–64, 66, 73–74; Stage 2 Publication Notes v1 §6.1 p. 6;
and Appendix 3 EQ (`http://ofgem.gov.uk/ns/CIM/LTDS/Equipment/8.0`) and Header
(`http://ofgem.gov.uk/ns/CIM/LTDS/Header/2.0`). In the table `cim:` is
`http://iec.ch/TC57/CIM100#`; `md:` is
`http://iec.ch/TC57/61970-552/ModelDescription/1#`; `dm:` is
`http://iec.ch/TC57/61970-552/DifferenceModel/1#`.

| Identifier | What it identifies | Safe interpretation |
|---|---|---|
| `cim:IdentifiedObject.mRID` | A CIM object, issued by a model authority. Appendix 3 EQ describes uniqueness in the exchange context and recommends UUIDs for global uniqueness. IEC 61970-552 CIMXML maps this identity to `rdf:ID` or `rdf:about`; it need not be a literal RDF triple. | Retain original identifier, serialization/base context, model authority, profile and case/edition as evidence. Compare the resolved identifiers according to the exchange conventions, not strings obtained by stripping prefixes. Treat a matching qualified identity as evidence only in the scope where persistence is established. |
| `md:FullModel` or `dm:DifferenceModel` header UUID | A named **model**, not the equipment, node or project it describes. `md:Model.DependentOn` refers to a model identifier (Annex 2 pp. 62–64, 73–74). | Keep header identity, `md:Model.scenarioTime` and `md:Model.created` (serialization time) distinct. A dependency between model headers is not equality of the objects or cases they describe. |
| `busbar:nodeCode`, `busbar:lineName`, source substation/busbar names | Publisher-side endpoints or labels. [Form of Statement][form] Tables 1–2 use substation/busbar endpoint fields; EQ `cim:IdentifiedObject.name` is free text and may be non-unique. The local data properties are not declared OWL keys. | Keep as source fields unless the publisher documents uniqueness and persistence over a specified scope. Do not use names or a coincident string value as `owl:sameAs` or an mRID join. |
| ECR or development-project reference | An ECR record reference, a Development Project name, the package `<project ID>` or a model-header UUID can refer to different things. The evidence and version differences are reviewed in [#40](ecr-cim-alignment.md). | Keep each with its source and identifier scheme. Only assert the optional domain link when the target entity is established. Neither a source name nor a header UUID proves project identity. |
| Source dataset IRI, series/edition/distribution IRI or file digest | Publication-layer identity. [`pub:tracksSourceDataset`](https://github.com/piotch/busbar/blob/31a05e71cb242d121835ae3037e0eeb14f5782da/docs/series-and-editions.md) is the series-to-source link; a checksum describes the delivered bytes. | Matching bytes do not identify a CIM object; an unchanged object ID does not identify an unchanged model, file or source dataset. Publication catalogue joins belong to [#41][issue41]. |

Annex 1 p. 5 cites [IEC 61970-600-1][iec] constraint `C:600:ALL:NA:GENC1`
(global uniqueness and persistence) and p. 15 describes required identities by
profile. Those are standards expectations, not proof that every published
implementation satisfies them. In May 2026, Stage 2 Notes §6.1 say that **most**
grid-object mRIDs should agree across a DNO's models in that cycle, but might
not agree with November 2025. Neither that note nor a UUID-looking value
establishes cross-DNO agreement, inter-cycle persistence, or identity for an
object that has been split, combined or regenerated. The work programme
appended to Ofgem's [November 2026 decision][nov] discusses persistence and
Heatmap/Grid Modelling identifier alignment as development work; it is not a
crosswalk for delivered records. Where evidence is missing, leave the identity
unresolved rather than merging resources or declaring them different.

## What the existing axioms actually say

OWL is open-world and has no automatic unique-name assumption. An exact-one
restriction does not report a missing source cell: its filler may be unknown.
Two IRI fillers of a max-one object property can be inferred to denote the
same thing; if known to be different, the assertions can instead be
inconsistent. An `rdfs:domain` or `rdfs:range` axiom infers types, not a
validation error. A union domain entails membership in that union, not a
specific member class. See the [OWL primer][owl] sections on equality,
cardinality and domain/range. For counts of **present** values in a record,
use a scoped [SHACL shape][shacl] for RDF, or CSVW/check-edition for an
applicable source file.

| Current Busbar axiom family | What should be reviewed before reusing it |
|---|---|
| `TransmissionOwner` exactly one `owns`; `TransmissionArea` exactly one `ownedBy`; `DistributionArea` exactly one `operatedBy` | These represent a territorial convention, not an asset title or a time-qualified appointment. Mixing updates or legal holders with group/portal identities can imply that owners, areas or operators are identical. Keep the current reference graph unchanged; verify actor, area, role and effective time before generalising it. |
| `Substation` must have a distribution or transmission area, at most one transmission area and service area; GSP/BSP/Primary add area counts; `ServiceArea` has at most one serving substation and distribution area | Local functional classes and regional conventions are not EQ container or voltage-level multiplicities. A missing area in a source row, coincident zones, or different group boundaries do not imply one universal count. `SwitchingStation` disjoint with `TransformerSubstation` is a local functional distinction, not a prohibition on co-location in one site or on a CIM container housing both functions. |
| `Transformer` requires ends 1 and 2, allows at most one third end and requires one `inSubstation`; `Node` has at most one `inSubstation`; `Circuit` requires `node1` and `node2` | These counts reflect a local equipment/end layout. `end1Node` and `end2Node` do not by themselves require distinct points. CIM models transformer ends and terminal associations explicitly; several segments can underlie one circuit row and a connectivity container can be a voltage level or line. Keep the rules confined to populations with the local semantics. |
| `suppliedBy` is transitive, but its comment says “Next substation upstream” | With `Primary suppliedBy BSP` and `BSP suppliedBy GSP`, OWL also entails `Primary suppliedBy GSP`. That is upstream reachability, not immediate adjacency or an observed power-flow direction. Audit consumers before either clarifying the comment or separating an immediate relation from a transitive one. **Resolved:** `suppliedBy` is now the direct link only, and the new transitive `suppliedByTransitive` covers any upstream substation. |
| `TypicalVoltages` has one type and side; `equipmentType`, `side`, `connectionStatus`, `ragStatus`, and `loadUnit` have enumerated datatypes | Local categorisation, not a closed set of CIM subclasses, ratings, or publication vocabularies. Case-normalised CSVW validation of ENWL status values is separate from the OWL literal enumeration. Extend a dated source schema or a local vocabulary intentionally rather than importing a closed list into a general exchange. |
| `Project` at most one `connectedToCircuit`; `DistributionProject` one area and at most one of each upstream substation role; `TransmissionProject` one `connectionSite` and one `hostTransmissionOwner` | Local record structure. These counts must not be used as cardinalities on a CIM terminal, on an ECR row in another version, or on the optional `plannedConnectionNode` / `dependsOnDevelopmentProject` links. [#40](ecr-cim-alignment.md) describes those links separately. |
| `CapacityAssessment`, `SubstationLoad` and `FlowObservation` each require one `atSubstation`; the property's range is `Substation` | A demand group or measurement endpoint is not necessarily a functional substation. Using `atSubstation` for an EQ terminal or LTDS demand group would infer that it is a Busbar substation. Use a specifically justified target or relation for non-substation records; don't relax or alias the existing property without checking consumers. **Resolved:** `FlowObservation` now requires one `busbar:reportedFor`, which has no range; `atSubstation` is its sub-property and is still required on `SubstationLoad` and `CapacityAssessment`. |
| Other domain/range rules, e.g. `inSubstation`, `inDistributionArea`, and `name` | Loading these properties on foreign terms can add Busbar types, even without any explicit equivalence statements. Broadening them can also remove inferences depended on by current consumers. Review actual uses and reasoner behaviour before changing domains or ranges. |

For example, two differently named area IRIs on an exact-one property do not
make a source submission fail a count check by OWL alone. A targeted
`sh:maxCount 1` check would evaluate the two values in the supplied graph
instead. Conversely, enabling inference when validating can change which
subjects or values a shape sees: specify the inference policy in any check.

## Result and next steps

- No global identity key, equality, cardinality or domain/range change is
  justified by this review alone. Reuse native CIM terms for established
  exchange objects; don't apply Busbar row-level assumptions to them.
- Current [publishing shapes](https://github.com/piotch/busbar/blob/31a05e71cb242d121835ae3037e0eeb14f5782da/shapes/publishing.ttl) validate declarations;
  [ECR link shapes](https://github.com/piotch/busbar/blob/31a05e71cb242d121835ae3037e0eeb14f5782da/shapes/ecr-cim.ttl) check the kinds and types of optional
  RDF endpoints, not their identity or matching evidence. Neither is a
  network-record validation profile. Existing ENWL file constraints are
  specified in [its CSVW schema](https://github.com/piotch/busbar/blob/31a05e71cb242d121835ae3037e0eeb14f5782da/definitions/grid/uk/dno/enwl/schemas/ecr.ttl).
- If changes are proposed later, specify which profile, source and use case
  they target. Check existing consumers, include a counterexample where the
  proposed axiom would not apply, and test missing, repeated and wrongly typed
  values under the intended inference settings. Begin with the concrete
  `suppliedBy` comment/axiom mismatch and the substation-only observation
  relation rather than bulk-relaxing constraints.

[release]: https://cim.bsigroup.com/releases/ltds/ltds-grid-modelling-v2-1-1-r15/
[form]: https://www.ofgem.gov.uk/sites/default/files/2024-04/Form%20of%20Long%20Term%20Development%20Statement%20300424.pdf#page=10
[iec]: https://webstore.iec.ch/publication/63866
[nov]: https://www.ofgem.gov.uk/sites/default/files/2026-11/LTDS-stage-3-request-decision.pdf
[owl]: https://www.w3.org/TR/owl2-primer/#Property_Cardinality_Restrictions
[shacl]: https://www.w3.org/TR/shacl/#core-components-count
[issue41]: https://github.com/piotch/busbar/issues/41
