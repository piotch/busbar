# Busbar–CIM crosswalk: organisations, roles, ownership and areas

Organisation review under [#9](https://github.com/piotch/busbar/issues/9).
It compares the [Busbar domain model](https://github.com/piotch/busbar/blob/31a05e71cb242d121835ae3037e0eeb14f5782da/busbar-ontology.ttl) and [shared
organisation classifications](https://github.com/piotch/busbar/blob/31a05e71cb242d121835ae3037e0eeb14f5782da/docs/shared-foundation.md) with the wider CIM and the
terms an LTDS publisher actually exchanges. It changes no RDF assertions.

## Summary

No Busbar term in this area is equivalent to a CIM term, so this review asserts
no OWL or SKOS mapping.

- **Reuse for LTDS models:** Header `lt:Model.licenceArea` to say which
  distribution licence area a model represents, and EQ `cim:GeographicalRegion`
  for the licence-area container in that model.
- **Keep local:** `busbar:Organisation` / `org:Organization` identities, the
  `grid:DistributionNetworkOperator` classification, `busbar:NetworkOperator`,
  `busbar:SystemOperator`, `owns` / `operates`, and the area classes.
- **Related only:** the IEC `Organisation`, `OrganisationRole`, `Ownership` and
  `AssetOwner` classes, and the European `DistributionSystemOperator` role.
  None of them is exchanged in the May 2026 LTDS profiles.
- **Never infer:** licence holding, ownership or operation from a Header code,
  a model region, a boundary point or who publishes the data.
- **Open:** the local exactly-one-owner/operator rules, which belong to the
  constraints review.

## Evidence and version

- [LTDS Grid Modelling v2-1-1][release], the May 2026 Stage 2 baseline. Appendix
  1 v10, `CIM100v111_UK_LTDS_AllProfiles`, contains a UML model with broader
  IEC CIM and European extensions. Appendix 3 describes the exchange profiles;
  the terms available in UML do not automatically belong to those profiles.
  The area and boundary terms below were checked in EQ
  (`http://ofgem.gov.uk/ns/CIM/LTDS/Equipment/8.0`) and Header
  (`http://ofgem.gov.uk/ns/CIM/LTDS/Header/2.0`). The named organisation, role
  and ownership candidates below are not defined in the ten shipped RDFS
  profiles and are not referenced by the nine shipped SHACL files.
- Annex 1 *Grid Modelling Guidelines* v7 §4.3.1.11 pp. 52–54 describes the
  licence-area containment pattern; §4.3.1.12 pp. 57–59 describes boundaries
  and responsibility for modeling the adjacent networks. Annex 2 *Data
  Exchange Specifications* v7 §5.2 pp. 62–64 defines Header encoding and §6
  p. 75 provides the GB DNO glossary entry used by Busbar. Appendix 2 v5 §1.12.2
  documents the `LicenceAreaKind` enumeration. [Ofgem's licensing guidance][licences]
  is the authority for licence conditions, not a CIM model header.

`cim:` = `http://iec.ch/TC57/CIM100#` (IEC CIM base terms used in EQ),
`eu:` = `http://iec.ch/TC57/CIM100-European#` (European extensions),
`lt:` = `http://ofgem.gov.uk/ns/CIM/LTDS/Extensions#` (GB LTDS extensions).
Non-exchanged candidates are identified by their UML package and class, not
by assuming a profile IRI. `busbar:` and `grid:` refer to the local domain
ontology and SKOS vocabulary respectively.

## Organisations and roles

| Busbar term or relationship | Candidate and evidence | Decision |
|---|---|---|
| `busbar:Organisation` / `org:Organization`: identity of a publisher, authority or network company | IEC 61968 UML `Common::Organisation` represents a party that may play several roles; `Common::OrganisationRole` represents a way the organisation participates, with an association to the organisation. Neither appears in these exchanges. | **Related; keep the shared `org:Organization` identity.** No exchange term warrants an equivalence, and the legal entity should be distinguishable from a catalogue account, operating role or brand. |
| `grid:DistributionNetworkOperator`: local SKOS classification based on the LTDS glossary; `busbar:NetworkOperator`: organisation class for licensees | `EuropeanCIMExtensions/ExtNetworkCodes/ExtRole::DistributionSystemOperator` specializes `SystemOperator` → `PowerSystemOrganisationRole` → IEC 61968 `OrganisationRole` in Appendix 1. It models an operational role, not the UK licence or the combination of owning, operating and maintaining the network in the DNO glossary. IEC 61970 `Base/Core::OperatingParticipant` / `OperatingShare` describe operating participation in power-system resources, not a legal licence area. | **Related; retain both local distinctions.** No `skos:exactMatch`, OWL equivalence or classification by inference from model participation. Using a role to describe a DNO's operating activity would not make it the organisation itself. |
| `busbar:SystemOperator`: the GB system-operating organisation, currently used for NESO | The same European UML includes the `SystemOperator` and `TransmissionSystemOperator` roles. IEC 62325 `MarketCommon::MarketRole` describes participation in an electricity market. These role classes do not identify NESO or its complete institutional remit. | **Related, not equivalent.** Keep the organisation separate from its appointed roles, activities and time scope; neither a market participant nor a transmission system role implies asset ownership. |
| `busbar:TransmissionOwner`, `busbar:owns` / `busbar:ownedBy`: onshore transmission ownership and area | IEC 61968 `Common::Ownership` relates to an `Asset`; `Assets::AssetOwner` is an asset organisation role. These are wider model candidates, not May 2026 LTDS exchange terms. Annex 1 pp. 57–59 explains why boundaries reflect operating/ownership responsibility, but EQ `eu:BoundaryPoint.ConnectivityNode` identifies a node at a model boundary, not a party or ownership share. | **Related concepts, no property equivalence.** Busbar's region-level `owns` captures a territorial responsibility convention; it does not prove title to a polygon or ownership of every asset within it. Keep an owner, an operator, and their area/asset scopes distinct. |
| `dct:publisher`, `pub:maintainedBy`: the organisation that publishes or maintains a catalogue | Publication provenance is separate from the IEC roles, geographic scope and modeled boundary. | **Keep the existing publication semantics.** Publication or maintenance does not establish who holds a licence, operates the network or owns the underlying assets. |

## Licence areas and model coverage

| Busbar term | LTDS candidate and evidence | Decision |
|---|---|---|
| `busbar:DistributionArea`: one of the GB distribution licence areas as a `dct:Location` | Header `lt:Model.licenceArea` selects an `lt:LicenceAreaKind` value for the area **represented by the model**. In EQ, Annex 1 p. 53 uses a `cim:GeographicalRegion` instance for that licence area within a Full Model and `cim:SubGeographicalRegion` for a supplying GSP grouping. | **Conditional scope correspondence.** Given a verified code, edition and matching scope, the code can identify which local area the model represents. The code is neither a legal organisation, an area geometry nor a universal identity for a model-region instance. A GSP grouping is not a second licence area. |
| `busbar:operates` / `busbar:operatedBy`: organisational responsibility for a distribution area | There is no corresponding organisation-to-area relation in the reviewed profiles. Header/filename codes and the EQ region describe modeled coverage. Appendix 2's descriptions can name a group but are not a licence-holder register. | **Local.** Store group, publisher and legal licensee identities separately when evidence calls for it. Treat an asserted operator relation as scoped in time and by role when comparing editions; the Header alone is insufficient evidence. |
| `busbar:TransmissionArea`, `busbar:Country`; distinct local `busbar:ServiceArea` | The EQ `cim:GeographicalRegion` class in isolation is a generic network model grouping. GL position data are a spatial description of resources, not area rights. The Header's GB enumeration is for **distribution** only. | **Related geography or no suitable exchange term.** Do not generalise the one-region distribution convention to transmission licence areas, GB as a whole, or substation-supplied areas. |

For example, the Header can distinguish `lt:LicenceAreaKind.EPN` from
`lt:LicenceAreaKind.LPN`. Busbar has distinct areas `id:EPN` and `id:LPN`
under one UK Power Networks group identity. Which legal licensee holds each
licence is a separate question; neither selecting a Header code nor identifying
that shared group settles it. A match of area scope also says nothing about
whether a model includes equivalent representations of adjacent networks.

## Result and follow-up

Keep the existing DNO classification and shared URIs. Use the native LTDS
Header and EQ terms for model coverage and containment evidence where
appropriate; neither gives area geometry or establishes ownership, operation
or licence holding. Before asserting any wider mapping, verify the area and actor
against a licence/appointment and its effective scope, and separately verify
the profile and edition. Review the local exact-one-owner/operator rules in
[#9](https://github.com/piotch/busbar/issues/9)'s constraints pass; this review
does not change them. Publication metadata remains in [#41][issue41].

[release]: https://cim.bsigroup.com/releases/ltds/ltds-grid-modelling-v2-1-1-r15/
[licences]: https://www.ofgem.gov.uk/energy-policy-and-regulation/industry-licensing/licences-and-licence-conditions
[issue41]: https://github.com/piotch/busbar/issues/41
