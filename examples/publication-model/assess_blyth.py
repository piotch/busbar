"""Verify the pinned Blyth cases and regenerate their edition and linked reports.

File presence, hashes, profile versions, the documentary basis and the Jena
run are delegated to conformance.ltds.recorded, using the case manifests named
in blyth.json. This script adds what is specific to the recorded edition: the
edition RDF and DQV/PROV-O reports linked to its exact artifact occurrences.
"""
import argparse
import copy
import json
from pathlib import Path
import sys
import tempfile
from urllib.parse import quote

from rdflib import Graph, Literal, Namespace, RDF, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS as DCT, PROV, SH

from busbar.capture_catalogue import load_declarations

from record_editions import DCAT, PUB, ROOT, SPDX, digest, record

sys.path.insert(0, str(ROOT))  # the LTDS runner lives at the repository root, outside the package
from conformance.ltds import recorded  # noqa: E402

DQV = Namespace("http://www.w3.org/ns/dqv#")
PINS = Path(__file__).with_name("blyth.json")
REPORTS = "https://busbar.example/id/quality/ltds/npg/northeast/2026-11/"
RESULTS = ROOT / "conformance/ltds/results/npg-northeast-2026-11"
PRESENCE_METRIC = URIRef(f"{REPORTS}metrics/required-files-present")
VERDICT_METRIC = URIRef(f"{REPORTS}metrics/profile-has-no-violation")


def report_iri(slug):
    return URIRef(REPORTS + slug)


def load_cases(pins, entry, document_sha):
    """Read each case manifest and check it describes the recorded edition."""
    cases = []
    for case in pins["cases"]:
        manifest = json.loads((ROOT / case["manifest"]).read_text())
        if manifest["package"]["sha256"] != entry["sha256"] or manifest["edition"] != entry["key"]:
            raise ValueError(f"{case['manifest']} does not pin the recorded edition package")
        if manifest["applicability"]["document"]["sha256"] != document_sha:
            raise ValueError(f"{case['manifest']} does not pin the edition's publisher statement")
        cases.append(dict(case, pins=manifest))
    return cases


def assessment(graph, edition, parent, case, document, files, report):
    activities = list(graph.subjects(RDF.type, PROV.Activity))
    if len(activities) != 1:
        raise ValueError("Expected one completed runner activity")
    activity = activities[0]
    graph.add((report, RDF.type, PROV.Entity))
    graph.add((report, DCT.title, Literal(f"{case['title']} — Tier 1 conformance", lang="en")))
    graph.add((report, DCT.subject, edition))
    graph.add((report, DCT.references, document))
    graph.add((report, PROV.wasGeneratedBy, activity))
    for used in (edition, parent, case["artifact"], document, *files):
        graph.add((activity, PROV.used, used))
    graph.bind("dqv", DQV)
    for metric, title in (
        (PRESENCE_METRIC, "Every profile file required for the case type is present exactly once"),
        (VERDICT_METRIC, "No LTDS Violation was reported for this profile"),
    ):
        graph.add((metric, RDF.type, DQV.Metric))
        graph.add((metric, DCT.title, Literal(title, lang="en")))

    def measurement(node, metric, target, value):
        graph.add((target, DQV.hasQualityMeasurement, node))
        graph.add((node, RDF.type, DQV.QualityMeasurement))
        graph.add((node, DQV.isMeasurementOf, metric))
        graph.add((node, DQV.computedOn, target))
        graph.add((node, DQV.value, Literal(value)))
        graph.add((node, PROV.wasGeneratedBy, activity))

    measurement(URIRef(f"{report}/files-present"), PRESENCE_METRIC, case["artifact"], True)
    for artifact, (filename, sha) in files.items():
        hashed = URIRef(f"urn:sha256:{sha}")
        profile = graph.value(hashed, PUB.declaredProfile, any=False)
        if profile is None or (activity, PROV.used, hashed) not in graph:
            raise ValueError(f"No completed validation for {filename}")
        graph.add((artifact, PROV.specializationOf, hashed))
        results = list(graph.subjects(DQV.computedOn, hashed))
        for result in results:
            graph.set((result, DQV.computedOn, artifact))
            graph.add((artifact, DQV.hasQualityMeasurement, result))
        passed = not any((result, SH.resultSeverity, SH.Violation) in graph for result in results)
        if passed != ((hashed, DCT.conformsTo, profile) in graph):
            raise ValueError(f"Inconsistent runner verdict for {filename}")
        graph.remove((hashed, DCT.conformsTo, profile))
        if passed:
            graph.add((artifact, DCT.conformsTo, profile))
        measurement(URIRef(f"{report}/verdict/{Path(filename).stem}"), VERDICT_METRIC, artifact, passed)
    return graph


def prepare(pins, downloads, declarations):
    entry, = pins["editions"]
    document = URIRef(pins["document"])
    pdf = (downloads / "statement.pdf").read_bytes()
    checksum = declarations.value(document, SPDX.checksum, any=False)
    expected = declarations.value(checksum, SPDX.checksumValue, any=False) if checksum else None
    if not pdf.startswith(b"%PDF") or expected is None or digest(pdf) != str(expected):
        raise ValueError("Publisher statement does not match the pinned PDF")
    cases = load_cases(pins, entry, str(expected))
    # The edition inventories exactly the members the case manifests pin.
    recorded_pins = copy.deepcopy(pins)
    recorded_pins["editions"][0]["archive_selection"] = {
        case["pins"]["case"]["path"]: {member["path"]: None for member in case["pins"]["members"].values()}
        for case in cases}
    graph = record(recorded_pins, downloads, declarations)
    edition, = graph.subjects(DCAT.inSeries, URIRef(pins["series"]))
    distribution, = graph.objects(edition, DCAT.distribution)
    parent, = graph.objects(distribution, PUB.artifact)
    graph.add((edition, DCT.references, document))
    titles = ", ".join(case["title"].split(" — ")[-1] for case in cases)
    graph.add((parent, DCT.description, Literal(
        f"The full publisher archive; only the Blyth cases ({titles}) are inventoried here.", lang="en")))
    for case in cases:
        manifest = case["pins"]
        artifact = URIRef(f"{parent}/members/{quote(manifest['case']['path'], safe='')}")
        if (artifact, SPDX.checksum, None) not in graph:
            raise ValueError(f"Edition does not record {manifest['case']['path']}")
        case["artifact"] = artifact
        case["files"] = {URIRef(f"{artifact}/members/{quote(member['path'], safe='')}"):
                         (Path(member["path"]).name, member["sha256"])
                         for member in manifest["members"].values()}
        graph.add((edition, DCT.relation, report_iri(case["slug"])))
        graph.add((artifact, DCT.title, Literal(case["title"], lang="en")))
        if "download_url" in case:
            graph.add((artifact, DCT.relation, URIRef(case["download_url"])))
    return graph, edition, parent, document, cases


def write_turtle(path, graph, header=""):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(header + graph.serialize(format="turtle").rstrip() + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--downloads", type=Path, required=True, help="Holds northeast.zip and statement.pdf")
    parser.add_argument("--release", type=Path, help="Unpacked LTDS Grid Modelling v2-1-1")
    parser.add_argument("--output", type=Path,
                        help="Write fresh reports to OUTPUT/<case>/assessment.ttl (requires --release)")
    parser.add_argument("--write-edition", action="store_true")
    args = parser.parse_args()
    if bool(args.release) != bool(args.output):
        parser.error("--release and --output must be supplied together")
    pins = json.loads(PINS.read_text())
    declarations, _ = load_declarations()
    graph, edition, parent, document, cases = prepare(pins, args.downloads, declarations)
    path = ROOT / pins["output"]
    if args.write_edition:
        write_turtle(path, graph, "# Generated by examples/publication-model/assess_blyth.py.\n")
    elif not isomorphic(graph, Graph().parse(path, format="turtle")):
        raise SystemExit(f"Generated edition does not match {path}")
    package = args.downloads / pins["editions"][0]["file"]
    statement = args.downloads / "statement.pdf"
    for case in cases:
        with tempfile.TemporaryDirectory() as tmp:
            native = Path(tmp)
            result = recorded.inspect(case["pins"], package, statement, args.release, native)
            if result.get("presence") != "pass":
                raise SystemExit(f"{case['title']}: {result['outcome']} — {result.get('reason')}")
            profiles = ", ".join(sorted(case["pins"]["members"]))
            print(f"{case['title']}: file presence PASS ({profiles}); "
                  f"outcome {result['outcome']}" + (f" ({result['reason']})" if "reason" in result else ""),
                  flush=True)
            if result["outcome"] not in {"pass", "fail"}:
                if args.release:
                    raise SystemExit(2)
                continue
            raw = Graph().parse(native / "assessment.ttl", format="turtle")
            report = assessment(raw, edition, parent, case, document, case["files"], report_iri(case["slug"]))
            write_turtle(args.output / case["slug"] / "assessment.ttl", report)


if __name__ == "__main__":
    main()
