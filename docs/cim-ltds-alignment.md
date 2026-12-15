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

## In progress: review the original grid-domain ontology

[#9](https://github.com/piotch/busbar/issues/9) reviews the grid-domain model
in `busbar-ontology.ttl`, not publication metadata. The first
[grid crosswalk](cim-ltds-grid-crosswalk.md) covers sites, substation functions,
and topology. It distinguishes containers from places and boundaries, and
connectivity junctions from topology-dependent buses; it asserts no OWL mappings.
The [equipment crosswalk](cim-ltds-equipment-crosswalk.md) compares table rows,
equipment containers, segments, switches, transformer ends and limits against
the May 2026 LTDS EQ/SC definitions. It records conditional reuse and remaining
uncertainties, again without asserting OWL mappings.
The [capacity crosswalk](cim-ltds-capacity-crosswalk.md) compares Table 3 load
records, forecasts, heatmap assessments, ratings and telemetry against SYSCAP
and related profiles. It keeps these as distinct kinds of record; Heatmaps v2
field-level mappings remain unverified. The
[organisation crosswalk](cim-ltds-organisation-crosswalk.md) compares
organisations, roles, ownership and licence areas with the wider CIM UML and
the LTDS Header and EQ terms. It keeps the DNO classification and shared
organisation identities local. Candidate quality checks drawn from the
capacity, equipment and topology reviews are listed in [#49](https://github.com/piotch/busbar/issues/49).

| Further review | Questions to resolve |
|---|---|
| Identifiers | Establish uniqueness and persistence across source datasets, cycles and models. The first review distinguishes node codes from mRIDs; wider persistence and identity still need review. |
| OWL constraints | Check whether cardinalities and domain/range declarations are domain truths or assumptions inherited from particular source tables, including the exactly-one owner and operator rules on areas. |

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
