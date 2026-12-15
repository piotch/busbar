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
| Native CIM terms vs local model | Decide whether CIM data uses native CIM terms throughout, with local terms kept for tabular sources only. |
| `suppliedBy` | The property is transitive but its comment says “next substation upstream”. Audit consumers, then clarify the comment or split an immediate relation from a transitive one. |
| `atSubstation` | Required on `CapacityAssessment`, `SubstationLoad` and `FlowObservation`, with range `Substation`. Demand groups and measurement points are not necessarily substations. |
| Heatmaps v2 | Field-level mappings remain unverified until the release is accessible. |
| Identity persistence | Whether mRIDs persist across cycles and DNOs is unresolved. May 2026 evidence covers most objects within one DNO's cycle only. |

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
