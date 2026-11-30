"""Assess the archived NGED East Midlands EQ snapshot."""
import argparse
import hashlib
import json
from html import escape
from io import BytesIO
from xml.etree import ElementTree
from zipfile import ZipFile
from pathlib import Path
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from collections import defaultdict

from rdflib import Graph, Literal, Namespace, RDF, URIRef
from rdflib.namespace import DCAT, DCTERMS, PROV, XSD

CIM = Namespace("http://iec.ch/TC57/CIM100#")
MD = Namespace("http://iec.ch/TC57/61970-552/ModelDescription/1#")
PROFILE = "http://ofgem.gov.uk/ns/CIM/LTDS/Equipment/6.0"
EDITION = "https://busbar.example/id/nged.cim.emids/2025-09-18"
SHA256 = "aed35c41f7abc18619a5141b2181f2af1d5106b134443ff852ba75873bf641d2"
NEW_EDITION = "https://busbar.example/id/nged.cim.emids/2026-05-28"
NEW_PROFILE = "http://ofgem.gov.uk/ns/CIM/LTDS/Equipment/8.0"
NEW_DIGEST = "350ab806b99d1faf2f688b8b04c053566709e2ccfc3597b948a5b717c50b3c82"
ARCHIVES = {
    "433a5e9b2dcbeb5c0bac55ed3d8dfd6e572134c27cdc1f18791b76fd4377b081",
    "71ef0e5d369ec3644ef50013703c8152f6e524b0c02fa5d8c0614ca8570ee14d",
}
CASES = {
    "FaultLevel_Existing": {"EQ.xml": NEW_PROFILE, "SC.xml": "ShortCircuit/4.0",
                            "SCR.xml": "ShortCircuitResult/4.0"},
    "SystemCapacity_Existing": {"EQ.xml": NEW_PROFILE, "SYSCAP.xml": "SYSCAP/6.0"},
    "SystemCapacity_FY2026to2027": {"EQ.xml": NEW_PROFILE, "SYSCAP.xml": "SYSCAP/6.0"},
}
GROUPS = ("Delivery conformance", "Completeness", "Technical validity",
          "Business validity", "Consistency")


LABELS = {"green": "Green", "amber": "Amber", "red": "Red", "not-assessed": "Not assessed"}
RANK = {"green": 0, "amber": 1, "red": 2}


def colour(passed, total):
    if not total:
        return "not-assessed"
    if passed * 100 >= total * 99:
        return "green"
    if passed * 100 >= total * 90:
        return "amber"
    return "red"


def number(value):
    try:
        parsed = Decimal(value)
    except InvalidOperation:
        return None
    return parsed if parsed.is_finite() else None


def metric(key, category, rule, passed=0, total=0, reason=None):
    return dict(id=key, category=category, rule=rule, passed=passed, total=total,
                colour=None if reason else colour(passed, total), reason=reason)


def assess(graph, profile=PROFILE):
    models = set(graph.subjects(RDF.type, MD.FullModel))
    profiles = {str(value) for model in models for value in graph.objects(model, MD["Model.profile"])}
    terminals = set(graph.subjects(RDF.type, CIM.Terminal))
    typed = set(graph.subjects(RDF.type, None))
    voltages = list(graph.objects(None, CIM["BaseVoltage.nominalVoltage"]))
    results = [
        metric("profile", GROUPS[0], f"File declares the expected Equipment {profile.rsplit('/', 1)[-1]} profile.",
               int(profile in profiles), 1),
        metric("package", GROUPS[0], "Expected profiles are present in the delivery archive.",
               reason="Only the archived EQ file was available."),
        metric("rdf-xml", GROUPS[2], "The EQ file parses as RDF/XML.", 1, 1),
        metric("voltage-number", GROUPS[2], "Supplied nominal voltages parse as finite numbers.",
               sum(number(str(value)) is not None for value in voltages), len(voltages)),
        metric("official-shacl", GROUPS[3], "Conformance to the applicable LTDS EQ SHACL constraints.",
               reason="A compatible SHACL shapes release has not been verified."),
    ]
    for slug, property_name, targets in (
        ("equipment", "ConductingEquipment", typed),
        ("node", "ConnectivityNode", set(graph.subjects(RDF.type, CIM.ConnectivityNode))),
    ):
        links = [set(graph.objects(terminal, CIM[f"Terminal.{property_name}"])) for terminal in terminals]
        supplied = [next(iter(values)) for values in links if len(values) == 1]
        local = sum(isinstance(value, URIRef) and value in targets for value in supplied)
        results.extend([
            metric(f"terminal-{slug}", GROUPS[1],
                   f"Terminal has exactly one {property_name} reference.", len(supplied), len(links)),
            metric(f"local-{slug}-target", GROUPS[4],
                   f"Single {property_name} reference resolves in the EQ file.",
                   local, len(supplied),
                   reason="Unresolved references need confirmation against the complete case."
                   if local != len(supplied) else None),
        ])
    results.extend(equipment_checks(graph, terminals))
    return results


def transformer_rating_checks(graph, ends, transformers):
    positive_voltages = 0
    positive_powers = 0
    voltages_by_end = defaultdict(lambda: defaultdict(list))
    for end in ends:
        ratings = list(graph.objects(end, CIM["PowerTransformerEnd.ratedU"]))
        voltage = number(str(ratings[0])) if len(ratings) == 1 else None
        powers = list(graph.objects(end, CIM["PowerTransformerEnd.ratedS"]))
        power = number(str(powers[0])) if len(powers) == 1 else None
        positive_voltages += voltage is not None and voltage > 0
        positive_powers += power is not None and power > 0

        owners = set(graph.objects(end, CIM["PowerTransformerEnd.PowerTransformer"]))
        end_numbers = set(graph.objects(end, CIM["TransformerEnd.endNumber"]))
        if len(owners) == 1 and owners <= transformers and len(end_numbers) == 1:
            end_number = str(next(iter(end_numbers)))
            if end_number in {"1", "2"}:
                voltages_by_end[next(iter(owners))][end_number].append(voltage)

    pairs = [
        (by_end["1"][0], by_end["2"][0])
        for by_end in voltages_by_end.values()
        if len(by_end["1"]) == len(by_end["2"]) == 1
        and by_end["1"][0] is not None and by_end["2"][0] is not None
    ]
    ordering = metric("transformer-voltage-order", GROUPS[3],
                      "End 1 rated voltage is at least as high as end 2 under the high-side-first interpretation.",
                      sum(high >= low for high, low in pairs), len(pairs))
    ordering["note"] = (
        f"{len(pairs):,} of {len(transformers):,} transformers have a unique, readable pair of ends 1 and 2."
    )
    return [
        metric("positive-transformer-voltage", GROUPS[3],
               "Each transformer end declares exactly one finite, strictly positive rated voltage.",
               positive_voltages, len(ends)),
        metric("positive-transformer-power", GROUPS[3],
               "Each transformer end declares exactly one finite, strictly positive rated apparent power.",
               positive_powers, len(ends)),
        ordering,
    ]


def equipment_checks(graph, terminals):
    lines = set(graph.subjects(RDF.type, CIM.ACLineSegment))
    line_terminals = defaultdict(set)
    for terminal in terminals:
        for equipment in graph.objects(terminal, CIM["Terminal.ConductingEquipment"]):
            if equipment in lines:
                line_terminals[equipment].add(terminal)

    positive_lengths = 0
    zero_lengths = 0
    distinct_ends = 0
    for line in lines:
        lengths = list(graph.objects(line, CIM["Conductor.length"]))
        length = number(str(lengths[0])) if len(lengths) == 1 else None
        positive_lengths += length is not None and length > 0
        zero_lengths += length == 0
        ends = [
            set(graph.objects(terminal, CIM["Terminal.ConnectivityNode"]))
            for terminal in line_terminals[line]
        ]
        distinct_ends += (
            len(ends) == 2 and all(len(nodes) == 1 for nodes in ends)
            and len(set.union(*ends)) == 2
        )

    transformers = set(graph.subjects(RDF.type, CIM.PowerTransformer))
    ends = set(graph.subjects(RDF.type, CIM.PowerTransformerEnd))
    matching_owners = 0
    for end in ends:
        owners = set(graph.objects(end, CIM["PowerTransformerEnd.PowerTransformer"]))
        links = set(graph.objects(end, CIM["TransformerEnd.Terminal"]))
        matching_owners += (
            len(owners) == 1 and owners <= transformers and len(links) == 1
            and links <= terminals
            and owners == set(graph.objects(next(iter(links)), CIM["Terminal.ConductingEquipment"]))
        )

    length_check = metric(
        "positive-line-length", GROUPS[3],
        "Busbar distance analysis rule: AC line segment has exactly one finite positive length.",
        positive_lengths, len(lines),
    )
    if lines and positive_lengths != len(lines) and length_check["colour"] == "green":
        length_check["colour"] = "amber"
    length_check["note"] = (
        f"{zero_lengths:,} segments report zero. Review before length-based analysis. "
        "Any exception prevents a green result for this use."
    )
    return [
        length_check,
        *transformer_rating_checks(graph, ends, transformers),
        metric("distinct-ac-line-ends", GROUPS[4],
               "AC line segment has two terminals on distinct connectivity nodes.",
               distinct_ends, len(lines)),
        metric("transformer-terminal-owner", GROUPS[4],
               "Transformer end and its terminal refer to the same power transformer.",
               matching_owners, len(ends)),
    ]


def render(report):
    rows = []
    for category in GROUPS:
        metrics = [item for item in report["metrics"] if item["category"] == category]
        grades = [item["colour"] for item in metrics if item["colour"] in RANK]
        grade = max(grades, key=RANK.get) if grades else "not-assessed"
        items = []
        for item in metrics:
            counts = f'{item["passed"]:,} / {item["total"]:,}' if item["total"] else ""
            detail = " ".join(part for part in (counts, item["reason"], item.get("note")) if part)
            items.append(f'<li>{escape(item["rule"])} <strong>{escape(detail)}</strong></li>')
        rows.append(f'<tr><th scope="row">{category}</th><td class="{grade}"><details>'
                    f'<summary>{LABELS[grade]}</summary><ul>{"".join(items)}</ul></details></td>'
                    + "<td>Not assessed</td>" * 5 + "</tr>")
    headers = "".join(f'<th scope="col">{label}</th>'
                      for label in ("Quality category", "NGED", "ENWL", "NPG", "SPEN", "SSEN", "UKPN"))
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>NGED East Midlands EQ quality pilot</title>
<style>
body{{margin:0;background:#f5f7fa;color:#192936;font:16px/1.55 system-ui,sans-serif}}
main{{max-width:72rem;margin:auto;padding:2rem 1rem}} .table{{overflow:auto}}
table{{border-collapse:collapse;width:100%;background:white}} th,td{{padding:.8rem;border:1px solid #d5dce3;text-align:left;vertical-align:top}}
thead{{background:#e7edf3}} td{{min-width:5.5rem}} summary{{cursor:pointer;font-weight:700}}
.green{{background:#daefe2}} .amber{{background:#ffe9b5}} .red{{background:#f9d8d8}}
</style></head><body><main>
<h1>Equipment model quality</h1>
<p>NGED East Midlands · EQ snapshot {escape(report["scenario_date"])} · Equipment {escape(report["profile"].split("/")[-1])}</p>
<p>Checks on the selected EQ file and its delivery archive when available. Expand an NGED result to see the rules, counts and assessment gaps.</p>
<div class="table"><table><thead><tr>{headers}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>
<p>Green at 99% or above, amber from 90%, red below 90%. Any exception to the line length rule prevents a green result. Each category uses the lowest grade among assessed checks.</p>
<p><a href="report.json">Measurements and provenance</a> · <a href="assessment.ttl">RDF assessment</a></p>
</main></body></html>
"""


def rdf_report(report):
    dqv = Namespace("http://www.w3.org/ns/dqv#")
    ids = Namespace(report["edition"] + "/quality/v4/")
    graph = Graph()
    graph.bind("dqv", dqv)
    graph.bind("eq", ids)
    graph.add((URIRef(report["edition"]), DCAT.distribution, ids.artifact))
    graph.add((ids.artifact, RDF.type, DCAT.Distribution))
    graph.add((ids.artifact, DCTERMS.identifier, Literal(report["sha256"])))
    graph.add((ids.assessment, RDF.type, PROV.Activity))
    graph.add((ids.assessment, PROV.used, ids.artifact))
    if report["archive_sha256"]:
        graph.add((URIRef(report["edition"]), DCAT.distribution, ids.archive))
        graph.add((ids.archive, RDF.type, DCAT.Distribution))
        graph.add((ids.archive, DCTERMS.identifier, Literal(report["archive_sha256"])))
        graph.add((ids.artifact, DCTERMS.isPartOf, ids.archive))
        graph.add((ids.assessment, PROV.used, ids.archive))
    graph.add((ids.assessment, PROV.endedAtTime, Literal(report["assessed_at"], datatype=XSD.dateTime)))
    for item in report["metrics"]:
        dimension = ids[item["category"].lower().replace(" ", "-")]
        definition = ids[item["id"]]
        graph.add((dimension, RDF.type, dqv.Dimension))
        graph.add((definition, RDF.type, dqv.Metric))
        graph.add((definition, dqv.inDimension, dimension))
        graph.add((definition, DCTERMS.description, Literal(item["rule"])))
        if item["colour"] in RANK:
            measurement = ids[item["id"] + "-result"]
            graph.add((measurement, RDF.type, dqv.QualityMeasurement))
            graph.add((measurement, dqv.isMeasurementOf, definition))
            target = ids.archive if item["id"] in {"package", "case-dependencies"} else ids.artifact
            graph.add((measurement, dqv.computedOn, target))
            graph.add((measurement, dqv.value, Literal(item["passed"] / item["total"])))
            graph.add((measurement, PROV.wasGeneratedBy, ids.assessment))
    return graph


def model_header(case, member):
    model_tag = f"{{{MD}}}FullModel"
    with case.open(member) as stream:
        return next(element for _, element in ElementTree.iterparse(stream, events=("end",))
                    if element.tag == model_tag)


def assess_case(case, expected):
    if case.testzip() is not None or set(case.namelist()) != set(expected):
        return False, False
    headers = {name: model_header(case, name) for name in expected}
    profile_tag = f"{{{MD}}}Model.profile"
    conforms = all(
        headers[name].findtext(profile_tag) == (
            profile if profile.startswith("http") else "http://ofgem.gov.uk/ns/CIM/LTDS/" + profile
        ) for name, profile in expected.items()
    )
    model_ids = {header.get(f"{{{RDF}}}about") for header in headers.values()}
    dependencies = [
        dep.get(f"{{{RDF}}}resource") or dep.text
        for header in headers.values() for dep in header.findall(f"{{{MD}}}Model.DependentOn")
    ]
    return conforms, None not in model_ids and len(model_ids) == len(headers) and set(dependencies) <= model_ids


def read_delivery(path):
    content = path.read_bytes()
    if path.suffix.lower() != ".zip":
        return content, None, []
    digest = hashlib.sha256(content).hexdigest()
    if digest not in ARCHIVES:
        raise ValueError("Unrecognised Tour archive SHA-256.")
    with ZipFile(BytesIO(content)) as archive:
        if archive.testzip() is not None:
            raise ValueError("The Tour archive failed its CRC check.")
        if len(archive.namelist()) == 1:
            member = archive.namelist()[0]
            conforms, coherent = assess_case(archive, {member: PROFILE})
            return archive.read(member), digest, [dict(case="Historical EQ", profiles=conforms,
                                                      dependencies=coherent)]
        checks = []
        eq = None
        for key, expected in CASES.items():
            member = f"EMIDS/LTDS_EMIDS_2026-01_{key}_v1.0.zip"
            with ZipFile(BytesIO(archive.read(member))) as case:
                conforms, coherent = assess_case(case, expected)
                checks.append(dict(case=key, profiles=conforms, dependencies=coherent))
                if key == "FaultLevel_Existing":
                    eq = case.read("EQ.xml")
                elif key == "SystemCapacity_Existing":
                    checks[-1]["same_existing_eq"] = eq == case.read("EQ.xml")
        return eq, digest, checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("eq_file", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        content, archive_digest, cases = read_delivery(args.eq_file)
    except ValueError as error:
        parser.error(str(error))
    digest = hashlib.sha256(content).hexdigest()
    if digest == NEW_DIGEST:
        edition, profile, scenario = NEW_EDITION, NEW_PROFILE, "21 May 2026"
    elif digest == SHA256:
        edition, profile, scenario = EDITION, PROFILE, "18 September 2025"
    else:
        parser.error(f"Unrecognised EQ snapshot SHA-256: {digest}")
    graph = Graph().parse(data=content, format="xml", publicID=edition)
    metrics = assess(graph, profile)
    if cases:
        metrics[1] = metric("package", GROUPS[0], "Case contains the expected declared profiles.",
                            sum(case["profiles"] for case in cases), len(cases))
        metrics.append(metric("case-dependencies", GROUPS[4],
                              "Case model declarations and dependency references resolve internally.",
                              sum(case["dependencies"] for case in cases), len(cases)))
    report = dict(edition=edition, profile=profile, scenario_date=scenario, sha256=digest,
                  archive_sha256=archive_digest, cases=cases, triples=len(graph),
                  source="NGED delivery archive" if cases else "Archived standalone EQ XML",
                  method="nged-eq-pilot-v4",
                  assessed_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                  metrics=metrics)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (args.output / "index.html").write_text(render(report), encoding="utf-8")
    ttl = rdf_report(report).serialize(format="turtle")
    (args.output / "assessment.ttl").write_text(ttl.rstrip() + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
