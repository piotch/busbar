"""Validate an LTDS CIM case against the official LTDS SHACL constraints.

Tier 1, producer conformance: does a delivery meet the rules its producer
published? Each step below is deliberate, and README.md explains why it is
needed. The constraint files come from the LTDS Grid Modelling v2-1-1 release
and are not redistributed here: pass the folder where you unpacked it.

Requires Apache Jena (riot, shacl, arq) on PATH.

    python conformance/ltds/run.py CASE_DIR_OR_ZIP --release RELEASE_DIR --output OUT_DIR
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHACL = "Grid Modelling Appendix 6 - Constraints in SHACL"
RDFS = "Grid Modelling Appendix 3 - Profiles in RDFS"

# Release v2-1-1 files that govern the May 2026 publication cycle
# (Stage 2 Publication Notes v1, section 4.2), with their SHA-256.
RELEASE = {
    "datatypes": (f"{SHACL}/CompleteDatatypeMap.properties",
                  "a2a70b99eb3f66afb927d6293ee10cbffae625315874c9aff271fa8474f26092"),
    "header-rdfs": (f"{RDFS}/LTDS_Header_RDFSv2020_v2.rdf",
                    "88764572bae27d2f4142191f2b222c359308ce829417ff026d486cb53b37e0d8"),
}
PROFILES = {
    "EQ": {
        "shapes": (f"{SHACL}/LTDS_Complete_EQ_SHACL_v8.ttl",
                   "63872e3043cf20c6c446d2510e31748c3c06dfa4d8f43100fde842ce28c564e4"),
        "rdfs": (f"{RDFS}/LTDS_Merged_EQ_RDFSv2020_v8-0-0.rdf",
                 "3086384e299493ce55e31020d4dfd268e00ca8b340451ca7e21ae39ec93440b5"),
    },
    "SC": {
        "shapes": (f"{SHACL}/LTDS_Complete_SC_SHACL_v4.ttl",
                   "293b26cf4551958c41ce6241f548b520182a35a5f8bf62d566962d8590df6332"),
        "rdfs": (f"{RDFS}/LTDS_Merged_SC_RDFSv2020_v4-0-0.rdf",
                 "e6387f412e70c2442dd5266163c4c9820a903c7706b42ea8ee02cf8e0229c549"),
    },
    "SCR": {
        "shapes": (f"{SHACL}/LTDS_Complete_SCR_SHACL_v4.ttl",
                   "2f00be2715ff77b7c1c08bb02b05a8f8a33ccf0d17424d8a343a6441c4dad877"),
        "rdfs": (f"{RDFS}/LTDS_SCR_RDFSv2020_v4-0-0.rdf",
                 "d888156226798b6228e0f6af768ab0afd1b8c8110bebbcead60bf23604028b28"),
    },
    "SYSCAP": {
        "shapes": (f"{SHACL}/LTDS_Complete_SysCap_SHACL_v6.ttl",
                   "c336e92227e787db531939aeeea5b9e3cc5a8f325277055956b3070a05f474d1"),
        "rdfs": (f"{RDFS}/LTDS_SYSCAP_RDFSv2020_v6-0-0.rdf",
                 "1f13cb2c6db7e999e10eb6e963c9a6753818f3e78963b3249531f22b17b1cd5f"),
    },
}

# Corrections to the published constraints, each needed for a standards-compliant
# SHACL engine to load them. Listed in README.md.
SHAPE_FIXES = {
    "EQ": [(
        "GROUP BY $this ?typesall",  # groups by its own aggregate alias: invalid SPARQL 1.1
        "GROUP BY $this",
    )],
}

# One base for every file in a case, so "#_id" references resolve to the same
# object across profiles, as CIM XML intends.
BASE = "urn:ltds-case:"

SUMMARY_QUERY = """
PREFIX sh: <http://www.w3.org/ns/shacl#>
SELECT ?severity ?shape ?group (COUNT(?result) AS ?results) (COUNT(DISTINCT ?focus) AS ?objects)
       (SAMPLE(?text) AS ?message)
WHERE {
  ?result a sh:ValidationResult ; sh:resultSeverity ?severity ;
          sh:sourceShape ?shape ; sh:focusNode ?focus .
  OPTIONAL { ?result sh:resultMessage ?text }
  OPTIONAL { ?shape sh:group ?group }
}
GROUP BY ?severity ?shape ?group
ORDER BY ?severity DESC(?results)
"""


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def release_file(release, entry):
    relative, expected = entry
    path = Path(release) / relative
    if not path.exists():
        raise SystemExit(f"Missing release file: {path}")
    if sha256(path) != expected:
        raise SystemExit(f"Unexpected SHA-256 for {path.name}; this script targets release v2-1-1.")
    return path


def read_datatype_map(path):
    """Map each CIM property IRI to its XSD datatype IRI."""
    mapping = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        match = re.search(r"Datatype\[(\S+?)(?: ->|\])", value)
        if match:
            mapping[key.replace("\\", "")] = match.group(1).replace("\\", "")
    return mapping


PLAIN_LITERAL = re.compile(r'^(\S+) <([^>]+)> ("(?:[^"\\]|\\.)*") \.$')


def type_literals(lines, mapping):
    """CIM XML carries values as plain text. Give each mapped property its XSD type."""
    for line in lines:
        match = PLAIN_LITERAL.match(line.rstrip("\n"))
        if match and match.group(2) in mapping:
            subject, prop, literal = match.groups()
            yield f"{subject} <{prop}> {literal}^^<{mapping[prop]}> .\n"
        else:
            yield line


def fix_shapes(text, profile):
    for old, new in SHAPE_FIXES.get(profile, []):
        if text.count(old) != 1:
            raise SystemExit(f"Shape fix for {profile} no longer applies; review SHAPE_FIXES.")
        text = text.replace(old, new)
    return text


def jena(*args, stdout=None):
    tool = shutil.which(args[0])
    if not tool:
        raise SystemExit(f"Apache Jena '{args[0]}' not found on PATH.")
    return subprocess.run([tool, *args[1:]], check=True, stdout=stdout,
                          stderr=subprocess.PIPE, text=True)


def case_files(case, workdir):
    case = Path(case)
    if case.suffix.lower() == ".zip":
        with zipfile.ZipFile(case) as archive:
            archive.extractall(workdir / "case")
        case = workdir / "case"
    return {path.stem.upper(): path for path in case.glob("*.xml")}


def validate(profile, files, release, mapping, workdir, output):
    """Build the data graph for one profile, validate it, and write a summary."""
    data_sources = [files[profile]]
    rdfs_sources = [release_file(release, RELEASE["header-rdfs"]),
                    release_file(release, PROFILES[profile]["rdfs"])]
    if profile != "EQ":  # other profiles reference equipment defined in EQ
        data_sources.append(files["EQ"])
        rdfs_sources.append(release_file(release, PROFILES["EQ"]["rdfs"]))

    merged = workdir / f"{profile}-data.nt"
    raw = jena("riot", f"--base={BASE}", "--output=nt", *map(str, data_sources + rdfs_sources),
               stdout=subprocess.PIPE).stdout
    merged.write_text("".join(type_literals(raw.splitlines(keepends=True), mapping)), encoding="utf-8")

    shapes = workdir / f"{profile}-shapes.ttl"
    shapes.write_text(fix_shapes(release_file(release, PROFILES[profile]["shapes"])
                                 .read_text(encoding="utf-8"), profile), encoding="utf-8")

    report = workdir / f"{profile}-report.ttl"
    with report.open("w", encoding="utf-8") as stream:
        jena("shacl", "validate", "--shapes", str(shapes), "--data", str(merged), stdout=stream)
    conforms = "sh:conforms  true" in report.read_text(encoding="utf-8")[:2000]

    query = workdir / "summary.rq"
    query.write_text(SUMMARY_QUERY, encoding="utf-8")
    table = jena("arq", "--query", str(query), "--data", str(report), "--data", str(shapes),
                 "--results", "tsv", stdout=subprocess.PIPE).stdout
    rows = []
    for line in table.splitlines()[1:]:
        severity, shape, group, results, objects, message = (line.split("\t") + [""] * 6)[:6]
        rows.append(dict(severity=local(severity), shape=local(shape), group=local(group),
                         results=int(local(results)), objects=int(local(objects)),
                         message=message.strip('"')))
    shutil.copy(report, output / f"{profile}-report.ttl")
    objects = {severity: sum(row["objects"] for row in rows if row["severity"] == severity)
               for severity in ("Violation", "Warning", "Info")}
    # sh:conforms is false as soon as any result exists, Info included. The release
    # defines Violation as "must be fixed", so that is the verdict we report.
    return dict(profile=profile, passes=objects["Violation"] == 0, sh_conforms=conforms,
                objects_by_severity=objects,
                data=sha256(files[profile]), shapes=PROFILES[profile]["shapes"][0].split("/")[-1],
                rows=rows)


def local(term):
    term = term.strip()
    if term.startswith("<"):
        return re.split(r"[#/]", term.strip("<>"))[-1]
    return term.split("^^")[0].strip('"')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("case", type=Path, help="folder or ZIP holding EQ.xml and other profile files")
    parser.add_argument("--release", type=Path, required=True, help="unpacked LTDS Grid Modelling v2-1-1 folder")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    args.output.mkdir(parents=True, exist_ok=True)
    mapping = read_datatype_map(release_file(args.release, RELEASE["datatypes"]))
    with tempfile.TemporaryDirectory() as tmp:
        workdir = Path(tmp)
        files = case_files(args.case, workdir)
        if "EQ" not in files:
            raise SystemExit("The case has no EQ.xml.")
        results = [validate(profile, files, args.release, mapping, workdir, args.output)
                   for profile in PROFILES if profile in files]

    probe = jena("riot", "--version", stdout=subprocess.PIPE)
    version = (probe.stdout + probe.stderr).strip().splitlines()[0].replace(" RIOT", "")
    summary = dict(case=args.case.name, case_sha256=sha256(args.case) if args.case.is_file() else None,
                   release="LTDS Grid Modelling v2-1-1", engine=version,
                   validated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                   shape_fixes={key: [old for old, _ in fixes] for key, fixes in SHAPE_FIXES.items()},
                   profiles=results)
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    for result in results:
        print(f'{result["profile"]:<7} {"PASS" if result["passes"] else "FAIL"}  '
              + "  ".join(f"{key}={value:,}" for key, value in result["objects_by_severity"].items()))


if __name__ == "__main__":
    sys.exit(main())
