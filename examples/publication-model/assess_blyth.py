"""Verify the pinned Blyth case and regenerate its edition and compact report."""
import argparse
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tempfile
from urllib.parse import quote
from zipfile import ZipFile

from rdflib import Graph, Literal, Namespace, RDF, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS as DCT, PROV, SH

from busbar.capture_catalogue import load_declarations

from record_editions import DCAT, PUB, ROOT, SPDX, digest, record

DQV = Namespace("http://www.w3.org/ns/dqv#")
EXPECTED = {"EQ.xml", "SC.xml", "SCR.xml"}
PINS = Path(__file__).with_name("blyth.json")
RUNNER = ROOT / "conformance/ltds/run.py"
REPORT = URIRef("https://busbar.example/id/quality/ltds/npg/northeast/2026-11/blyth-fault-level")
PRESENCE_METRIC = URIRef(f"{REPORT}/metrics/required-files-present")
VERDICT_METRIC = URIRef(f"{REPORT}/metrics/profile-has-no-violation")


def unique_member(package, path):
    entries = [i for i in package.infolist() if i.filename == path and not i.is_dir()]
    if len(entries) != 1:
        raise ValueError(f"Expected exactly one member at {path}; found {len(entries)}")
    return package.read(entries[0])


def case_members(case, paths):
    """Check the case contract before calling a runner that permits EQ-only inputs."""
    locations = [PurePosixPath(path) for path in paths]
    parents = {path.parent for path in locations}
    if len(parents) != 1 or len(locations) != len(EXPECTED) or {p.name for p in locations} != EXPECTED:
        raise ValueError("Fault-level case must pin EQ.xml, SC.xml and SCR.xml in the same directory")
    with ZipFile(BytesIO(case)) as archive:
        members = {path: unique_member(archive, path) for path in sorted(paths)}
        xml = [i.filename for i in archive.infolist() if not i.is_dir() and i.filename.lower().endswith(".xml")]
        if sorted(xml) != sorted(paths):
            raise ValueError("Fault-level case has unexpected XML members")
    return str(next(iter(parents))), members


def assessment(graph, edition, parent, case, document, files):
    activities = list(graph.subjects(RDF.type, PROV.Activity))
    if len(activities) != 1:
        raise ValueError("Expected one completed runner activity")
    activity = activities[0]
    graph.add((REPORT, RDF.type, PROV.Entity))
    graph.add((REPORT, DCT.title, Literal("Blyth 132 kV Existing Fault Level — Tier 1 conformance", lang="en")))
    graph.add((REPORT, DCT.subject, edition))
    graph.add((REPORT, DCT.references, document))
    graph.add((REPORT, PROV.wasGeneratedBy, activity))
    for used in (edition, parent, case, document, *files):
        graph.add((activity, PROV.used, used))
    graph.bind("dqv", DQV)
    for metric, title in (
        (PRESENCE_METRIC, "All required fault-level profile files are present exactly once"),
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

    measurement(URIRef(f"{REPORT}/files-present"), PRESENCE_METRIC, case, True)
    for artifact, (filename, content) in files.items():
        hashed = URIRef(f"urn:sha256:{digest(content)}")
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
        measurement(URIRef(f"{REPORT}/verdict/{Path(filename).stem}"), VERDICT_METRIC, artifact, passed)
    return graph


def prepare(pins, downloads, declarations):
    entry, = pins["editions"]
    document = URIRef(pins["document"])
    pdf = (downloads / "statement.pdf").read_bytes()
    checksum = declarations.value(document, SPDX.checksum, any=False)
    expected = declarations.value(checksum, SPDX.checksumValue, any=False) if checksum else None
    if not pdf.startswith(b"%PDF") or expected is None or digest(pdf) != str(expected):
        raise ValueError("Publisher statement does not match the pinned PDF")
    graph = record(pins, downloads, declarations)
    edition, = graph.subjects(DCAT.inSeries, URIRef(pins["series"]))
    distribution, = graph.objects(edition, DCAT.distribution)
    parent, = graph.objects(distribution, PUB.artifact)
    (case_path, expected_files), = entry["archive_selection"].items()
    case = URIRef(f"{parent}/members/{quote(case_path, safe='')}")
    with ZipFile(downloads / entry["file"]) as archive:
        payload = unique_member(archive, case_path)
    if digest(payload) != pins["case_sha256"]:
        raise ValueError("Blyth ZIP does not match the independently downloaded case")
    directory, members = case_members(payload, expected_files)
    files = {URIRef(f"{case}/members/{quote(path, safe='')}"): (Path(path).name, content)
             for path, content in members.items()}
    graph.add((edition, DCT.references, document))
    graph.add((edition, DCT.relation, REPORT))
    graph.add((parent, DCT.description, Literal("The full publisher archive; only the Blyth Existing Fault Level case is inventoried here.", lang="en")))
    graph.add((case, DCT.title, Literal("Blyth 132 kV — Existing Fault Level", lang="en")))
    graph.add((case, DCT.relation, URIRef(pins["case_download_url"])))
    return graph, edition, parent, case, document, payload, directory, files


def write_turtle(path, graph, header=""):
    path.write_text(header + graph.serialize(format="turtle").rstrip() + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--downloads", type=Path, required=True)
    parser.add_argument("--release", type=Path, help="Unpacked LTDS Grid Modelling v2-1-1")
    parser.add_argument("--output", type=Path, help="Write a fresh assessment here (requires --release)")
    parser.add_argument("--write-edition", action="store_true")
    args = parser.parse_args()
    if bool(args.release) != bool(args.output):
        parser.error("--release and --output must be supplied together")
    pins = json.loads(PINS.read_text())
    declarations, _ = load_declarations()
    graph, edition, parent, case, document, payload, directory, files = prepare(pins, args.downloads, declarations)
    path = ROOT / pins["output"]
    if args.write_edition:
        write_turtle(path, graph, "# Generated by examples/publication-model/assess_blyth.py.\n")
    elif not isomorphic(graph, Graph().parse(path, format="turtle")):
        raise SystemExit(f"Generated edition does not match {path}")
    print("File presence: PASS (EQ.xml, SC.xml, SCR.xml); package, case and document checksums verified.", flush=True)
    if not args.release:
        return
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        case_zip = work / "NPgN_Blyth Existing Fault level.zip"
        case_zip.write_bytes(payload)
        ret = subprocess.run([sys.executable, str(RUNNER), str(case_zip), "--member-directory", directory,
                              "--release", str(args.release.resolve()), "--output", str(work / "reports")])
        if ret.returncode:
            raise SystemExit(ret.returncode)
        raw = Graph().parse(work / "reports/assessment.ttl", format="turtle")
        write_turtle(args.output, assessment(raw, edition, parent, case, document, files))


if __name__ == "__main__":
    main()
