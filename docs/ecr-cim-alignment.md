# ENWL ECR alignment with CIM and LTDS

This review covers the project attributes, project types and substation roles
introduced for the ENWL Embedded Capacity Register (ECR) in #12/#17. It does not
align the entire Busbar network ontology or match ECR records to a CIM delivery.

## Evidence and version

- **ECR:** ENWL's public [Part 2 metadata][enwl2] and [Part 1 metadata][enwl1]
  (checked 15 December 2026), the [v1 CSVW schema][schema], and the local
  [project attributes][attributes] and [project and substation concepts][concepts].
  The publisher describes Part 2 as generation and storage rated at least 1 MW,
  connected or accepted to connect. The CSVW describes only the columns Busbar
  uses. No ECR records were needed for this review.
- **CIM:** the [LTDS Grid Modelling v2-1-1 release][release], its CIM100v111
  UK LTDS model (Appendix 1 v10), the projected IEC CIM definitions and LTDS
  extensions in Appendix 3 RDFS, Annex 1 v7 (Grid Modelling Guidelines), and
  Annex 2 v7 (Data Exchange Specifications, 18 May 2026). The profiles in the
  table below are Appendix 3 `owl:versionIRI`s under
  `http://ofgem.gov.uk/ns/CIM/LTDS/`: EQ = `Equipment/8.0`,
  GL = `GeographicalLocation/2.0`, SSH = `SteadyStateHypothesis/4.0`,
  SYSCAP = `SYSCAP/6.0`, and Header = `Header/2.0`.
- **Applicability:** Stage 2 Publication Notes v1 §§1–3 pin v2-1-1 to May
  2026 and list EQ, SC, SCR and SYSCAP as the Grid Modelling profiles delivered
  for that cycle. GL and SSH are supplied definitions, not Stage 2 deliveries.
  The [May derogation][may] moves connection activity reporting to Capacity
  Heatmaps; that reporting is not a register of project-level CIM join keys.
  Do not use the May profile versions as assumptions about later deliveries.

## Vocabulary crosswalk

`grid:` means `https://busbar.example/grid#`. Target prefixes: `cim:` =
`http://iec.ch/TC57/CIM100#` (IEC CIM base namespace in the named profile),
`lt:` = `http://ofgem.gov.uk/ns/CIM/LTDS/Extensions#` (GB LTDS extensions),
`dm:` = `http://iec.ch/TC57/61970-552/DifferenceModel/1#`, and `md:` =
`http://iec.ch/TC57/61970-552/ModelDescription/1#` (IEC exchange header terms).
Rows distinguish classes, properties and instance patterns, none of which are
SKOS concepts just because they describe similar things. “Broader” means the
**target** can express a more general notion, not that `skos:broadMatch` is valid
between unlike resource types. “Local” means there is no suitable target in the
reviewed evidence, not that the whole of CIM lacks one.

| Busbar concept(s) and meaning | Candidate and evidence | Decision (ECR → CIM/LTDS) |
|---|---|---|
| `CustomerName`: holder of the connection agreement; `CustomerSite`: name of the project site | `cim:IdentifiedObject.name` (EQ property) is free, possibly non-unique naming text; `cim:Location` (GL class) is a geographical place, not a party or named customer site. | Local. Naming and location do not establish the agreement-holder or project-site role. Wider party/site mappings are unresolved. |
| `AddressLine1`, `AddressLine2`, `City`, `County`, `Postcode`: components of the project site address | No suitable address structure in the reviewed LTDS profiles; GL `cim:Location` and `cim:PositionPoint` describe locations and geometry, not these address fields. | Local in LTDS; wider CIM address decomposition and the meaning of ENWL's free-form lines are unresolved. |
| `Easting`, `Northing`: project site in EPSG:27700, metres | GL `cim:PositionPoint.xPosition` / `.yPosition` and `cim:CoordinateSystem.crsUrn` (properties) express generic axes and CRS. Annex 1 v7 §4.3.3 pp. 70–71 specifies EPSG:4326 for LTDS GL. | Target axes are broader; no direct substitution. The site, CRS, units and coordinate order must agree before any separate conversion or reuse. |
| `UpstreamGridSupplyPoint`, `UpstreamBulkSupplyPoint`, `UpstreamPrimarySubstation`: upstream substation references supplied as names | EQ `cim:Substation` with `cim:PowerSystemResource.PSRType` (Annex 1 v7 §4.3.1 p. 54); `cim:IdentifiedObject.name` need not be unique. | Related. The EQ pattern describes a substation and its role, not its upstream relation to an ECR project. No name join or inference of a `cim:ConnectivityNode`. |
| `ConnectionVoltage`: kV at the project's point of connection | EQ `cim:BaseVoltage.nominalVoltage` and `cim:VoltageLevel.BaseVoltage` (properties) describe a modelled nominal voltage and its use at a voltage level. | Related, unresolved for substitution: the same unit or value does not establish the same connection point, voltage basis or model object. |
| `LicenceArea`: the project's licensed distribution area (not a v1 CSVW field) | EQ `cim:Substation.Region` (property, to `cim:SubGeographicalRegion`); Annex 2 v7 §5.3 p. 66 uses a licence-area code in filenames. | Related. A model region or package may be scoped to a licence area; neither is a universal domain mapping or assigns a project to it. |
| `EnergySource`: main energy source reported for the project (`Energy Source 1`) | Annex 1 v7 §4.3.1 pp. 42–44 and Fig. 3 use combinations of EQ objects for LTDS fuel types. EQ `cim:FossilFuel.fossilFuelType` is a property for the thermal generation subset only. | Related for applicable subsets; no one-to-one field/enum mapping. An ECR value-to-pattern crosswalk needs source definitions for the values. |
| `ConnectionStatus`: connected or accepted to connect | SSH `cim:Equipment.inService` (property) is equipment availability for topology processing, not an agreement milestone. | Local. No alignment to equipment state. |
| `ConnectedExportCapacity`: already-connected maximum export (MVA) | EQ `cim:PowerTransformerEnd.ratedS` (equipment apparent-power rating), `cim:PowerElectronicsUnit.maxP` and `cim:GeneratingUnit.ratedNetMaxP` (active power); SYSCAP `lt:FirmCapacity.firmCapacity` (demand-group firm capacity). All are properties. | Local; different subject, quantity or basis. ENWL publishes separate MW and MVA columns; those values are not interchangeable. |
| `AcceptedExportCapacity`, `AcceptedImportCapacity`: accepted changes to maximum export/import (MVA), not yet connected | The same EQ and SYSCAP properties above are ratings, bounds or firm capacity, not accepted increments in a connection agreement. | Local. Neither an absolute limit nor network headroom; import and export remain distinct. |
| `DateConnected`, `DateAccepted`: connection and offer-acceptance dates | Header `md:Model.scenarioTime` (property) is a model-context date; for a Development Project DifferenceModel, Annex 2 v7 p. 74 describes anticipated in-service time. | Local. Observed connection and accepted offer dates are not model times or anticipated in-service dates. |
| `Project`, `DistributionProject`: connection projects, not their rows or equipment | EQ `cim:EquivalentInjection` (class) represents equivalent generation/load; Stage 3 Development Projects are network works (Annex 1 v7 §5.1 p. 90), described by `dm:DifferenceModel` headers under the superseded exchange design. | Local. No identity with equipment, network development projects or model artefacts. |
| `DistributionProject1MWAndAbove`, `DistributionProjectBelow1MW`: ENWL register partitions | ENWL metadata; LTDS uses EQ active-power properties for modelled units (Annex 1 v7 §4.3.1 p. 42), not register categories. | Local. Keep the inclusive 1 MW boundary for Part 2; a modelled unit rating on its own does not establish register membership. |
| `TransmissionProject`: holder of a TEC agreement, not an ENWL ECR category | No suitable contract/project category in the reviewed LTDS profiles. | Local; broader transmission vocabulary not reviewed here. |
| `ConnectedProject`, `AcceptedProject`: connection lifecycle categories | Same status distinction as `ConnectionStatus`; SSH `cim:Equipment.inService` does not classify projects. | Local. The labels do not describe network equipment availability. |
| `Substation`: physical site classification | EQ `cim:Substation` (class) is an equipment collection for switching or changing the characteristics of bulk electrical energy. | Related, not exact: physical site vs equipment container. |
| `GridSupplyPoint`: substation at the transmission/distribution interface | EQ `cim:Substation` with a `cim:PSRType` named `GSP` (the container has a GSP); EQ `lt:GridSupplyPoint` (class) denotes a point at the interface and relates to `lt:GridSupplyPoint.BoundaryPoint` (Appendix 2 v5 §1.11.2). | Related. Use the EQ typing pattern as guidance; do not equate the local substation classification to the LTDS point. |
| `BulkSupplyPoint`, `PrimarySubstation`: substation roles in the ECR vocabulary | EQ `cim:Substation` with `cim:PSRType` named `BSP` or `Primary` (Annex 1 v7 §4.3.1 p. 54). The guidance omits the BSP type in Scottish full models. | Related instance patterns, not standard SKOS concept IRIs or subclasses. A type name does not prove the local upstream supply chain. |

No SKOS mapping or OWL equivalence is justified by this review. The substation
classifications have non-entailing `rdfs:seeAlso` references to the relevant
class or typing property, with scope notes for the more specific roles. The
attribute identifiers, notations, schema IRI, headings, unit declarations and
validation rules of ENWL v1 are unchanged.

## Optional links from a connection project

- **Planned point of connection.** The [January 2024 Annex 2, p. 62][annex2024]
  diagram labels its ECR panel “Part 1” and shows an accepted-to-connect entry
  giving the mRID of the `cim:ConnectivityNode` where it will connect. The
  [April 2024 Form of Statement][fos] §9.2 p. 33 explains that future Stage 2
  models provide nodes whose identifiers are referred to in such ECR entries.
  Annex 2 v7 §5.3 no longer shows the ECR panel. EQ's
  `cim:IdentifiedObject.mRID` is issued by a model authority, unique in the
  exchange context and often encoded as RDF/XML `rdf:ID` or `rdf:about` rather
  than a literal triple. Stage 2 Notes §6.1 p. 6 expects most mRIDs to be
  consistent across a DNO's models in the May cycle, not necessarily across
  publication cycles. Record the authority and relevant model/edition evidence;
  do not manufacture a node IRI from an unscoped string.
- **Dependency on network works.** The 2024 diagram specifies the Development
  Project **name**; the Form of Statement §9.2 p. 33 mentions identifiers of the
  development projects' DifferenceModels, but gives no ECR identifier encoding.
  A name, a package's `<project ID>` (Annex 2 v7 p. 66) and each DifferenceModel
  header's `rdf:about` UUID (pp. 73–74) are different identifiers. Annex 1 v7
  §5.1 p. 90 describes a single model per project package, whereas Annex 2 v7
  §5.3 p. 68 specifies separate EQ, SC and GL DifferenceModels. Do not hard-code
  one model per project. `md:Model.DependentOn` is a dependency between model
  headers in IEC 61970-552 and is not an ECR dependency predicate.
- **Current requirement.** The [24 November 2026 Ofgem decision][november]
  §§1–4 pp. 6–7 removes the Stage 3 requirement to produce and publish
  DifferenceModels and provides instead for five future-year EQ/SYSCAP models
  and structured machine-readable information linking firm proposals to the
  affected network, year and model. It retains Stage 2 publication scope for
  November 2026 and 2027. It does not establish an ECR-to-CIM identifier scheme.
  ENWL's public metadata lists `Distribution Reinforcement Reference` but does
  not define it as a project ID, name, or CIM header UUID; it also does not list
  a field identified as a ConnectivityNode mRID. Neither link is required by
  Busbar, and actual publisher link values are unverified.

Use `busbar:plannedConnectionNode` only for an evidenced link to a scoped
`cim:ConnectivityNode`; don't equate it to `busbar:Node` or a substation label.
Use `busbar:dependsOnDevelopmentProject` for an evidenced dependency on network
works. `busbar:representedByDifferenceModel` optionally links those works to one
or more historical or otherwise supplied `dm:DifferenceModel` resources. A
project dependency does not require any DifferenceModel. The future-year
proposal-to-model encoding is not specified here; a Full Model is not a
DifferenceModel. When only an unresolved name or identifier is supplied, keep
it with the source evidence rather than asserting a relationship.

See the [synthetic RDF example][example] (including a project without links)
and the [optional relationship shapes][shapes]. These shapes check the kind and
class of RDF link endpoints, not whether a match is correct; they are not part
of CSV conformance or acquisition. The example adds no real ECR-to-CIM matches.

[enwl2]: https://electricitynorthwest.opendatasoft.com/api/explore/v2.1/catalog/datasets/enwl-embedded-capacity-register-2-1mw-and-above
[enwl1]: https://electricitynorthwest.opendatasoft.com/api/explore/v2.1/catalog/datasets/enwl-embedded-capacity-register-1-under-1mw
[schema]: ../definitions/grid/uk/dno/enwl/schemas/ecr.ttl
[attributes]: ../vocabulary/grid-attributes/project.ttl
[concepts]: ../vocabulary/grid-concepts.ttl
[release]: https://cim.bsigroup.com/releases/ltds/ltds-grid-modelling-v2-1-1-r15/
[annex2024]: https://www.ofgem.gov.uk/sites/default/files/2024-04/LTDS%20Grid%20Modelling%20Annex%202%20-%20Data%20Exchange%20Specifications.pdf#page=62
[fos]: https://www.ofgem.gov.uk/sites/default/files/2024-04/Form%20of%20Long%20Term%20Development%20Statement%20300424.pdf#page=33
[may]: https://www.ofgem.gov.uk/sites/default/files/2026-05/LTDS-CIM-Stage-2-and-3-Extension-Derogation-Letter.pdf
[november]: https://www.ofgem.gov.uk/sites/default/files/2026-11/LTDS-stage-3-request-decision.pdf#page=6
[example]: examples/ecr-cim.ttl
[shapes]: ../shapes/ecr-cim.ttl
