const reports = {
  "current": {
    "edition": "https://busbar.example/id/nged.cim.emids/2026-05-28",
    "profile": "http://ofgem.gov.uk/ns/CIM/LTDS/Equipment/8.0",
    "scenario_date": "21 May 2026",
    "sha256": "350ab806b99d1faf2f688b8b04c053566709e2ccfc3597b948a5b717c50b3c82",
    "archive_sha256": "71ef0e5d369ec3644ef50013703c8152f6e524b0c02fa5d8c0614ca8570ee14d",
    "cases": [
      {
        "case": "FaultLevel_Existing",
        "profiles": true,
        "dependencies": true
      },
      {
        "case": "SystemCapacity_Existing",
        "profiles": true,
        "dependencies": true,
        "same_existing_eq": true
      },
      {
        "case": "SystemCapacity_FY2026to2027",
        "profiles": true,
        "dependencies": true
      }
    ],
    "triples": 360038,
    "source": "NGED delivery archive",
    "method": "nged-eq-pilot-v4",
    "assessed_at": "2026-11-30T14:02:03+00:00",
    "metrics": [
      {
        "id": "profile",
        "category": "Delivery conformance",
        "rule": "File declares the expected Equipment 8.0 profile.",
        "passed": 1,
        "total": 1,
        "colour": "green",
        "reason": null
      },
      {
        "id": "package",
        "category": "Delivery conformance",
        "rule": "Case contains the expected declared profiles.",
        "passed": 3,
        "total": 3,
        "colour": "green",
        "reason": null
      },
      {
        "id": "rdf-xml",
        "category": "Technical validity",
        "rule": "The EQ file parses as RDF/XML.",
        "passed": 1,
        "total": 1,
        "colour": "green",
        "reason": null
      },
      {
        "id": "voltage-number",
        "category": "Technical validity",
        "rule": "Supplied nominal voltages parse as finite numbers.",
        "passed": 5,
        "total": 5,
        "colour": "green",
        "reason": null
      },
      {
        "id": "official-shacl",
        "category": "Business validity",
        "rule": "Conformance to the applicable LTDS EQ SHACL constraints.",
        "passed": 0,
        "total": 0,
        "colour": null,
        "reason": "A compatible SHACL shapes release has not been verified."
      },
      {
        "id": "terminal-equipment",
        "category": "Completeness",
        "rule": "Terminal has exactly one ConductingEquipment reference.",
        "passed": 22544,
        "total": 22544,
        "colour": "green",
        "reason": null
      },
      {
        "id": "local-equipment-target",
        "category": "Consistency",
        "rule": "Single ConductingEquipment reference resolves in the EQ file.",
        "passed": 22544,
        "total": 22544,
        "colour": "green",
        "reason": null
      },
      {
        "id": "terminal-node",
        "category": "Completeness",
        "rule": "Terminal has exactly one ConnectivityNode reference.",
        "passed": 22544,
        "total": 22544,
        "colour": "green",
        "reason": null
      },
      {
        "id": "local-node-target",
        "category": "Consistency",
        "rule": "Single ConnectivityNode reference resolves in the EQ file.",
        "passed": 22544,
        "total": 22544,
        "colour": "green",
        "reason": null
      },
      {
        "id": "positive-line-length",
        "category": "Business validity",
        "rule": "Busbar distance analysis rule: AC line segment has exactly one finite positive length.",
        "passed": 1927,
        "total": 1935,
        "colour": "amber",
        "reason": null,
        "note": "8 segments report zero. Review before length-based analysis. Any exception prevents a green result for this use."
      },
      {
        "id": "positive-transformer-voltage",
        "category": "Business validity",
        "rule": "Each transformer end declares exactly one finite, strictly positive rated voltage.",
        "passed": 1874,
        "total": 1874,
        "colour": "green",
        "reason": null
      },
      {
        "id": "positive-transformer-power",
        "category": "Business validity",
        "rule": "Each transformer end declares exactly one finite, strictly positive rated apparent power.",
        "passed": 1874,
        "total": 1874,
        "colour": "green",
        "reason": null
      },
      {
        "id": "transformer-voltage-order",
        "category": "Business validity",
        "rule": "End 1 rated voltage is at least as high as end 2 under the high-side-first interpretation.",
        "passed": 936,
        "total": 936,
        "colour": "green",
        "reason": null,
        "note": "936 of 936 transformers have a unique, readable pair of ends 1 and 2."
      },
      {
        "id": "distinct-ac-line-ends",
        "category": "Consistency",
        "rule": "AC line segment has two terminals on distinct connectivity nodes.",
        "passed": 1935,
        "total": 1935,
        "colour": "green",
        "reason": null
      },
      {
        "id": "transformer-terminal-owner",
        "category": "Consistency",
        "rule": "Transformer end and its terminal refer to the same power transformer.",
        "passed": 1874,
        "total": 1874,
        "colour": "green",
        "reason": null
      },
      {
        "id": "case-dependencies",
        "category": "Consistency",
        "rule": "Case model declarations and dependency references resolve internally.",
        "passed": 3,
        "total": 3,
        "colour": "green",
        "reason": null
      }
    ]
  },
  "historical": {
    "edition": "https://busbar.example/id/nged.cim.emids/2025-09-18",
    "profile": "http://ofgem.gov.uk/ns/CIM/LTDS/Equipment/6.0",
    "scenario_date": "18 September 2025",
    "sha256": "aed35c41f7abc18619a5141b2181f2af1d5106b134443ff852ba75873bf641d2",
    "archive_sha256": null,
    "cases": [],
    "triples": 398567,
    "source": "Archived standalone EQ XML",
    "method": "nged-eq-pilot-v4",
    "assessed_at": "2026-11-30T14:02:04+00:00",
    "metrics": [
      {
        "id": "profile",
        "category": "Delivery conformance",
        "rule": "File declares the expected Equipment 6.0 profile.",
        "passed": 1,
        "total": 1,
        "colour": "green",
        "reason": null
      },
      {
        "id": "package",
        "category": "Delivery conformance",
        "rule": "Expected profiles are present in the delivery archive.",
        "passed": 0,
        "total": 0,
        "colour": null,
        "reason": "Only the archived EQ file was available."
      },
      {
        "id": "rdf-xml",
        "category": "Technical validity",
        "rule": "The EQ file parses as RDF/XML.",
        "passed": 1,
        "total": 1,
        "colour": "green",
        "reason": null
      },
      {
        "id": "voltage-number",
        "category": "Technical validity",
        "rule": "Supplied nominal voltages parse as finite numbers.",
        "passed": 6,
        "total": 6,
        "colour": "green",
        "reason": null
      },
      {
        "id": "official-shacl",
        "category": "Business validity",
        "rule": "Conformance to the applicable LTDS EQ SHACL constraints.",
        "passed": 0,
        "total": 0,
        "colour": null,
        "reason": "A compatible SHACL shapes release has not been verified."
      },
      {
        "id": "terminal-equipment",
        "category": "Completeness",
        "rule": "Terminal has exactly one ConductingEquipment reference.",
        "passed": 24276,
        "total": 24276,
        "colour": "green",
        "reason": null
      },
      {
        "id": "local-equipment-target",
        "category": "Consistency",
        "rule": "Single ConductingEquipment reference resolves in the EQ file.",
        "passed": 24276,
        "total": 24276,
        "colour": "green",
        "reason": null
      },
      {
        "id": "terminal-node",
        "category": "Completeness",
        "rule": "Terminal has exactly one ConnectivityNode reference.",
        "passed": 24276,
        "total": 24276,
        "colour": "green",
        "reason": null
      },
      {
        "id": "local-node-target",
        "category": "Consistency",
        "rule": "Single ConnectivityNode reference resolves in the EQ file.",
        "passed": 24276,
        "total": 24276,
        "colour": "green",
        "reason": null
      },
      {
        "id": "positive-line-length",
        "category": "Business validity",
        "rule": "Busbar distance analysis rule: AC line segment has exactly one finite positive length.",
        "passed": 1892,
        "total": 1897,
        "colour": "amber",
        "reason": null,
        "note": "5 segments report zero. Review before length-based analysis. Any exception prevents a green result for this use."
      },
      {
        "id": "positive-transformer-voltage",
        "category": "Business validity",
        "rule": "Each transformer end declares exactly one finite, strictly positive rated voltage.",
        "passed": 1886,
        "total": 1886,
        "colour": "green",
        "reason": null
      },
      {
        "id": "positive-transformer-power",
        "category": "Business validity",
        "rule": "Each transformer end declares exactly one finite, strictly positive rated apparent power.",
        "passed": 1886,
        "total": 1886,
        "colour": "green",
        "reason": null
      },
      {
        "id": "transformer-voltage-order",
        "category": "Business validity",
        "rule": "End 1 rated voltage is at least as high as end 2 under the high-side-first interpretation.",
        "passed": 942,
        "total": 942,
        "colour": "green",
        "reason": null,
        "note": "942 of 942 transformers have a unique, readable pair of ends 1 and 2."
      },
      {
        "id": "distinct-ac-line-ends",
        "category": "Consistency",
        "rule": "AC line segment has two terminals on distinct connectivity nodes.",
        "passed": 1897,
        "total": 1897,
        "colour": "green",
        "reason": null
      },
      {
        "id": "transformer-terminal-owner",
        "category": "Consistency",
        "rule": "Transformer end and its terminal refer to the same power transformer.",
        "passed": 1886,
        "total": 1886,
        "colour": "green",
        "reason": null
      }
    ]
  }
};
