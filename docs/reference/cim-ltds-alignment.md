# CIM/LTDS alignment: evidence and pending review

## Completed: the DNO glossary definition

`grid:DistributionNetworkOperator` is a local SKOS classification, not an invented
claim that an external DNO OWL class exists. Its definition is transcribed from:

- Release: [LTDS Grid Modelling v2-1-1](https://cim.bsigroup.com/releases/ltds/ltds-grid-modelling-v2-1-1-r15/).
- Document: **LTDS Grid Modelling Annex 2 - Data Exchange Specifications v7**.
- Locator: **section 6, Terms, Definitions and Abbreviated Terms, page 75**.
- Entry: **Distribution Network Operator (DNO)**.

> A DNO is a company that owns, operates and maintains an electric distribution network in Great Britain.

Only line breaks were normalized. The concept points through `dct:source` to the
bibliographic document resource in
`definitions/references/ltds-grid-modelling-v2-1-1.ttl`. That resource records the
release, document title and locator. No PDF copy, local download path or file hash
is stored in the project.

The supplied release's Stage 2 publication notes identify it as governing the May
2026 cycle; this is a version-specific citation, not a claim that the release is
the latest for every later cycle.

## Completed inspection, not ontology alignment

The supplied release was inspected for organization, role and ownership concepts:

- Its ten RDFS files and nine SHACL files do not include the organization,
  DNO/DSO-role, market-role or ownership schema terms investigated.
- The wider bundled UML model does contain `Organisation`, `OrganisationRole`,
  `MarketRole`, ownership concepts and a European Network Codes extension
  `DistributionSystemOperator`.
- In that model DSO specializes `SystemOperator`, then
  `PowerSystemOrganisationRole`, then `OrganisationRole`.
- Presence in the wider UML model does not mean inclusion in an LTDS exchange profile.
- The glossary definition does not establish DNO/DSO equivalence.

No `owl:equivalentClass`, `owl:sameAs` or `skos:exactMatch` mapping is asserted.

## Completed: the ENWL ECR vocabulary review

The [ECR crosswalk and relationship design](ecr-cim-alignment.md) record the
version-specific evidence from CIM/LTDS, including the 2026 Ofgem decision
on DifferenceModels. This review does not align the wider grid-domain ontology.

## Completed: review the original grid-domain ontology

[#9](https://github.com/piotch/busbar/issues/9) reviewed the grid-domain model
in `busbar-ontology.ttl`, not publication metadata. None of the five reviews
asserts an OWL or SKOS mapping.

- [Sites, substations and topology](cim-ltds-grid-crosswalk.md): separates
  containers from places and boundaries, and connectivity junctions from
  topology-dependent buses.
- [Circuits and transformers](cim-ltds-equipment-crosswalk.md): compares table
  rows with equipment containers, segments, switches, transformer ends and
  limits in the May 2026 EQ/SC definitions, and records conditional reuse.
- [Capacity, load and forecasts](cim-ltds-capacity-crosswalk.md): keeps Table 3
  load records, SYSCAP results, heatmap assessments, ratings and telemetry as
  distinct kinds of record.
- [Organisations, roles and areas](cim-ltds-organisation-crosswalk.md): keeps the
  DNO classification and shared organisation identities local.
- [Identifiers and OWL constraints](cim-ltds-identity-constraints.md): separates
  object, model and publication identifiers, and OWL entailments from source
  validation.

Candidate quality checks drawn from the reviews are listed in
[#49](https://github.com/piotch/busbar/issues/49).

| Follow-up | What remains |
|---|---|
| Native CIM terms vs local model | **Decided (15 December 2026):** native terms for CIM data, split by subject; see below. |
| Heatmaps v2 | Field-level mappings remain unverified until the release is accessible. |
| Identity persistence | Whether mRIDs persist across cycles and DNOs is unresolved. May 2026 evidence covers most objects within one DNO's cycle only. |

Resolved since the reviews: `suppliedBy` is now the direct link only, and the new transitive `suppliedByTransitive` covers any upstream substation. `FlowObservation` now requires one `busbar:reportedFor`, which has no range; `atSubstation` is its sub-property and is still required on `SubstationLoad` and `CapacityAssessment`.

## Decision: native CIM terms for CIM data

Busbar splits terms by **what is described**, not by the source format:

| Subject | Terms | Examples |
|---|---|---|
| Objects exchanged in a CIM model | Native `cim:`, `lt:`, `eu:`, `md:`, `dm:` terms, as delivered | `cim:ConnectivityNode`, `cim:ACLineSegment`, `lt:DemandGroup`, `lt:MaxNonCoincidentLoad`, model headers |
| Rows of source tables | Local `busbar:` record classes | `Circuit`, `Transformer`, `Node`, `SeasonalRating`, `SubstationLoad`, `DemandForecast` |
| Things that span sources | Local `busbar:` terms, used with either kind of data | `Site`, functional `Substation`, organisations, areas, projects, `reportedFor` |

The two sides are joined only by named bridge properties that require evidence,
such as `busbar:plannedConnectionNode`. No `owl:equivalentClass`,
`owl:sameAs` or `skos:exactMatch` is asserted, and there is no general converter
from CIM into `busbar:` terms or from tables into CIM objects.

**Why.** Each review above found no equivalence. Converting CIM into the local
model would lose terminals, transformer ends, limit types and case context, and
would apply local cardinalities to CIM objects. Converting tables into CIM would
invent segments and identifiers that the publisher never stated. Keeping CIM data
native also means source checks ([#49](https://github.com/piotch/busbar/issues/49))
run on the publisher's own terms, so a failure is a source defect, not a
transformation defect ([#42](https://github.com/piotch/busbar/issues/42), work
package 2). Checks on joins and conversions apply at the bridges.

**Options not taken.** A split by source format leaves no home for sites,
areas and organisations once CIM data arrives. A single Busbar model throughout
fails for the conversion reasons above, as does CIM throughout.

**Trade-offs.** There is no single query for "all substations" across tabular
and CIM data; that is not needed now. Profile versions change between cycles,
so the version is recorded on each referenced term and should be recorded on the
data. Bridges need identity evidence that is often missing, so many will stay
unasserted.

**In the repository.**

- The record classes say in their comments that they describe table rows and
  name the native classes to use for CIM data. `busbar:Node` no longer has the
  alternative label "Connectivity node".
- [`vocabulary/cim-ltds-terms.ttl`](https://github.com/piotch/busbar/blob/31a05e71cb242d121835ae3037e0eeb14f5782da/vocabulary/cim-ltds-terms.ttl) declares
  only the CIM/LTDS terms that Busbar's RDF refers to, each with
  `rdfs:isDefinedBy` pointing to the profile version whose RDFS was checked
  (May 2026 Stage 2). It is not an import of CIM. Add a term there only when Busbar's RDF starts to refer to it.
- The [ontology atlas](https://github.com/piotch/busbar/blob/31a05e71cb242d121835ae3037e0eeb14f5782da/visualisation/README.md) shows those terms in Shared
  standards, so bridge properties and `rdfs:seeAlso` references are visible as
  links between layers.

The ECR project vocabulary and optional relationships are covered by #40. A
wider network development or planning-model alignment, if needed, should not
equate those connection projects with planned grid changes or model artefacts.

For each reviewed term, record:

1. Busbar definition and the source-data use case it serves.
2. Exact target term, namespace, profile version and documentary locator.
3. Whether the target is in the base model, an extension, or an exchanged profile.
4. Relationship: equivalent, narrower, broader, related, or deliberately local.
5. Evidence, limitations and reviewer decision.

Use mappings appropriate to the resource types: SKOS mappings for concepts,
OWL/RDFS axioms for classes and properties only when their semantics justify them.
Similar names alone are not evidence of equivalence.

This backlog is separate from the scoped ECR crosswalk above.
