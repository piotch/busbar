"""Record the version check for the pinned November NGED FaultLevel case.

This is not a substitute for SHACL validation. It verifies the inputs against
PR #50's edition metadata and uses the same preflight as the Jena runner.
"""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile

from rdflib import Graph, Namespace, URIRef

from .run import PROFILES, RELEASE, profile_preflight, release_file, sha256

PUB = Namespace("https://busbar.example/publishing#")
DCAT = Namespace("http://www.w3.org/ns/dcat#")
SPDX = Namespace("http://spdx.org/rdf/terms#")
EDITION = URIRef("https://busbar.example/id/grid/uk/dno/nged/editions/ltds-cim-east-midlands/2026-11-refresh")
CASE = "EMIDS/LTDS_EMIDS_2026-02_FaultLevel_Existing_v1.0.zip"
NOTES_URL = ("https://connecteddata.nationalgrid.co.uk/dataset/7367f8a5-7714-4647-84db-dc35119bea78/"
             "resource/ffefe324-b081-4382-9378-aa884bbf3728/download/"
             "nged-ltds-cim-stage-2-supplementary-publication-notes-v2.pdf")
NOTES_HASH = "b1d7b3d7f3fb497dfe4a17bd45a7efe7ffc426c5f4b7895a2901a046da4183df"
CASE_PROFILES = ("EQ", "SC", "SCR")


def require_value(graph, subject, predicate):
    value = graph.value(subject, predicate, any=False)
    if value is None:
        raise ValueError(f"Missing {predicate} on {subject}")
    return value


def verified_artifact(graph, node, content):
    checksum = require_value(graph, node, SPDX.checksum)
    if require_value(graph, checksum, SPDX.algorithm) != SPDX.checksumAlgorithm_sha256:
        raise ValueError(f"Expected SHA-256 for {node}")
    expected = str(require_value(graph, checksum, SPDX.checksumValue))
    if hashlib.sha256(content).hexdigest() != expected:
        raise ValueError(f"SHA-256 mismatch for recorded artifact {node}")
    return {"artifact": str(node), "sha256": expected}


def members(graph, parent):
    result = {}
    for node in graph.objects(parent, PUB.archiveMember):
        path = str(require_value(graph, node, PUB.memberPath))
        if path in result:
            raise ValueError(f"Ambiguous recorded member path: {path}")
        result[path] = node
    return result


def read_member(package, path):
    entries = [entry for entry in package.infolist() if entry.filename == path and not entry.is_dir()]
    if len(entries) != 1:
        raise ValueError(f"Expected one archive member at {path}, found {len(entries)}")
    return package.read(entries[0])


def record(edition_rdf, archive, notes, release):
    graph = Graph().parse(edition_rdf, format="turtle")
    distribution = require_value(graph, EDITION, DCAT.distribution)
    root = require_value(graph, distribution, PUB.artifact)
    case = members(graph, root)[CASE]
    by_path = members(graph, case)
    if set(by_path) != {profile + ".xml" for profile in CASE_PROFILES}:
        raise ValueError("Recorded case must contain exactly EQ, SC and SCR")
    if sha256(notes) != NOTES_HASH:
        raise ValueError("SHA-256 mismatch for the November publisher notes")
    package_bytes = archive.read_bytes()
    package_ref = verified_artifact(graph, root, package_bytes)
    with ZipFile(BytesIO(package_bytes)) as package:
        case_bytes = read_member(package, CASE)
    case_ref = verified_artifact(graph, case, case_bytes)
    with ZipFile(BytesIO(case_bytes)) as inner, tempfile.TemporaryDirectory() as tmp:
        references, files = {}, {}
        for profile in CASE_PROFILES:
            name = profile + ".xml"
            content = read_member(inner, name)
            references[profile] = verified_artifact(graph, by_path[name], content)
            files[profile] = Path(tmp) / name
            files[profile].write_bytes(content)
        checks = profile_preflight(files)
    if not any(check["error"] for check in checks.values()):
        raise ValueError("No version mismatch; use the SHACL runner to assess this case")

    def release_ref(entry):
        return {"file": release_file(release, entry).name, "sha256": entry[1]}

    profiles = {}
    for profile, check in checks.items():
        node = by_path[profile + ".xml"]
        if set(check["declared"]) != {str(iri) for iri in graph.objects(node, PUB.declaredProfile)}:
            raise ValueError(f"The {profile} header does not match the recorded publisher profile")
        profiles[profile] = {
            **references[profile], **check, "outcome": "not-validated",
            "candidate_shapes": release_ref(PROFILES[profile]["shapes"]),
            "candidate_rdfs": release_ref(PROFILES[profile]["rdfs"]),
        }
    return {
        "edition": str(EDITION), "distribution": str(distribution),
        "download_url": str(require_value(graph, distribution, DCAT.downloadURL)),
        "package": package_ref, "case": {**case_ref, "member_path": CASE},
        "publisher_notes": {"url": NOTES_URL, "sha256": NOTES_HASH,
                            "stated_schema": "LTDS CIM 2.1.1"},
        "candidate_release": {"id": "LTDS Grid Modelling v2-1-1",
                              "datatype_map": release_ref(RELEASE["datatypes"]),
                              "header_rdfs": release_ref(RELEASE["header-rdfs"])},
        "outcome": "not-validated", "shacl_engine": None, "profiles": profiles,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("edition-rdf", "archive", "notes", "release"):
        parser.add_argument(f"--{argument}", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = record(args.edition_rdf, args.archive, args.notes, args.release)
    except (ValueError, KeyError, OSError) as exc:
        parser.exit(1, f"Cannot verify the pinned evidence: {exc}\n")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 2  # Same not-validated outcome as the SHACL runner's preflight.


if __name__ == "__main__":
    sys.exit(main())
