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
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from busbar.cim_header import declared_profiles

HERE = Path(__file__).resolve().parent
SHACL = "Grid Modelling Appendix 6 - Constraints in SHACL"
RDFS = "Grid Modelling Appendix 3 - Profiles in RDFS"
LTDS = "http://ofgem.gov.uk/ns/CIM/LTDS/"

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
        "iri": LTDS + "Equipment/8.0",
        "shapes": (f"{SHACL}/LTDS_Complete_EQ_SHACL_v8.ttl",
                   "63872e3043cf20c6c446d2510e31748c3c06dfa4d8f43100fde842ce28c564e4"),
        "rdfs": (f"{RDFS}/LTDS_Merged_EQ_RDFSv2020_v8-0-0.rdf",
                 "3086384e299493ce55e31020d4dfd268e00ca8b340451ca7e21ae39ec93440b5"),
    },
    "SC": {
        "iri": LTDS + "ShortCircuit/4.0",
        "shapes": (f"{SHACL}/LTDS_Complete_SC_SHACL_v4.ttl",
                   "293b26cf4551958c41ce6241f548b520182a35a5f8bf62d566962d8590df6332"),
        "rdfs": (f"{RDFS}/LTDS_Merged_SC_RDFSv2020_v4-0-0.rdf",
                 "e6387f412e70c2442dd5266163c4c9820a903c7706b42ea8ee02cf8e0229c549"),
    },
    "SCR": {
        "iri": LTDS + "ShortCircuitResult/4.0",
        "shapes": (f"{SHACL}/LTDS_Complete_SCR_SHACL_v4.ttl",
                   "2f00be2715ff77b7c1c08bb02b05a8f8a33ccf0d17424d8a343a6441c4dad877"),
        "rdfs": (f"{RDFS}/LTDS_SCR_RDFSv2020_v4-0-0.rdf",
                 "d888156226798b6228e0f6af768ab0afd1b8c8110bebbcead60bf23604028b28"),
    },
    "SYSCAP": {
        "iri": LTDS + "SYSCAP/6.0",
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
SELECT ?severity ?shape (COUNT(?result) AS ?results) (COUNT(DISTINCT ?focus) AS ?objects)
       (SAMPLE(?text) AS ?message)
WHERE {
  ?result a sh:ValidationResult ; sh:resultSeverity ?severity ;
          sh:sourceShape ?shape ; sh:focusNode ?focus .
  OPTIONAL { ?result sh:resultMessage ?text }
}
GROUP BY ?severity ?shape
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


def case_files(case, workdir, member_directory=None):
    case = Path(case)
    if case.suffix.lower() == ".zip":
        with zipfile.ZipFile(case) as archive:
            archive.extractall(workdir / "case")
        case = workdir / "case"
    if member_directory is not None:
        relative = PurePosixPath(member_directory)
        if relative.is_absolute() or ".." in relative.parts or "\\" in member_directory:
            raise ValueError("Expected a relative case member directory")
        case = case.joinpath(*relative.parts)
    files = {}
    for path in sorted(case.rglob("*.xml")):
        if "__MACOSX" in path.parts:
            continue
        if path.stem.upper() in files:
            raise SystemExit(f"The case holds more than one {path.stem.upper()} file.")
        files[path.stem.upper()] = path
    return files


def validate(profile, declaration, files, release, mapping, workdir, output):
    """Build the data graph for one profile, validate it, and keep the findings."""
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

    report = output / f"{profile}-report.ttl"  # full report: large, not committed
    with report.open("w", encoding="utf-8") as stream:
        jena("shacl", "validate", "--shapes", str(shapes), "--data", str(merged), stdout=stream)

    # The committed findings: the native SHACL report, Violations and Warnings only.
    findings_query = workdir / "findings.rq"
    findings_query.write_text(FINDINGS_QUERY, encoding="utf-8")
    findings = jena("arq", "--query", str(findings_query), "--data", str(report),
                    "--results", "ttl", stdout=subprocess.PIPE).stdout
    (output / f"{profile}-findings.ttl").write_text(canonical_findings(findings), encoding="utf-8")

    summary_query = workdir / "summary.rq"
    summary_query.write_text(SUMMARY_QUERY, encoding="utf-8")
    table = jena("arq", "--query", str(summary_query), "--data", str(report), "--data", str(shapes),
                 "--results", "tsv", stdout=subprocess.PIPE).stdout
    rows = []
    for line in table.splitlines()[1:]:
        severity, shape, results, objects, message = (line.split("\t") + [""] * 5)[:5]
        rows.append(dict(severity=local(severity), shape=shape.strip("<>"),
                         results=int(local(results)), objects=int(local(objects))))
    return dict(profile=profile, file=files[profile].name, sha256=sha256(files[profile]),
                declared=[declaration], expected=PROFILES[profile]["iri"], validated=True, error=None,
                shapes=PROFILES[profile]["shapes"], fixed=bool(SHAPE_FIXES.get(profile)),
                rows=rows)


def not_validated(files, checks):
    """Results for a case the preflight refused: no SHACL run, so no rows."""
    return [dict(profile=profile, file=files[profile].name, sha256=sha256(files[profile]),
                 declared=check["declared"], expected=check["expected"], validated=False,
                 error=check["error"] or "another profile in the case did not match",
                 shapes=PROFILES[profile]["shapes"], fixed=False, rows=[])
            for profile, check in checks.items()]


FINDINGS_QUERY = """
PREFIX sh: <http://www.w3.org/ns/shacl#>
CONSTRUCT {
  ?report a sh:ValidationReport ; sh:conforms ?conforms ; sh:result ?result .
  ?result ?p ?o . ?node ?q ?v .
}
WHERE {
  ?report a sh:ValidationReport ; sh:conforms ?conforms .
  OPTIONAL {
    ?report sh:result ?result .
    ?result sh:resultSeverity ?severity .
    FILTER (?severity IN (sh:Violation, sh:Warning))
    { ?result ?p ?o }
    UNION
    { ?result (<urn:x:any>|!<urn:x:any>)+ ?node . FILTER (isBlank(?node)) ?node ?q ?v }
  }
}
"""


def canonical_findings(text):
    """Serialise a findings graph the same way on every run.

    Jena nests results as anonymous blank nodes in no fixed order, so a rerun
    rewrote whole files. Each blank node is labelled by a hash of its content
    and, when it has a single parent, of that parent's label and the linking
    predicate. Identical nested nodes, such as the same sh:inversePath under
    many results, therefore stay distinct, and the graph is unchanged.
    """
    from rdflib import BNode, Graph

    def sha(value):
        return hashlib.sha256(value.encode("utf-8")).hexdigest()

    graph = Graph().parse(data=text, format="turtle")
    content, labels = {}, {}

    def digest(node, path=()):
        if not isinstance(node, BNode):
            return node.n3()
        if node not in content:
            if node in path:
                raise SystemExit("The findings contain a blank node cycle.")
            content[node] = sha("\n".join(sorted(f"{p.n3()} {digest(o, path + (node,))}"
                                                 for p, o in graph.predicate_objects(node))))
        return "_:" + content[node]

    def label(node):
        if not isinstance(node, BNode):
            return node.n3()
        if node not in labels:
            key, parents = digest(node), list(graph.subject_predicates(node))
            if len(parents) == 1:
                (parent, predicate), = parents
                key = f"{label(parent)} {predicate.n3()} {key}"
            labels[node] = sha(key)[:32]
        return labels[node]

    for node in {n for triple in graph for n in (triple[0], triple[2]) if isinstance(n, BNode)}:
        label(node)
    if len(set(labels.values())) != len(labels):
        raise SystemExit("The findings contain identical blank nodes that cannot be told apart.")
    canonical = Graph(bind_namespaces="none")
    for prefix, namespace in graph.namespaces():
        canonical.bind(prefix, namespace)
    for triple in graph:
        canonical.add(tuple(BNode(labels[n]) if isinstance(n, BNode) else n for n in triple))
    return canonical.serialize(format="turtle")

def profile_preflight(files):
    """A missing, ambiguous or incompatible declaration is not a SHACL failure."""
    checks = {}
    for profile, config in PROFILES.items():
        if profile not in files:
            continue
        expected = config["iri"]
        try:
            declared = declared_profiles(files[profile])
        except ValueError as error:
            checks[profile] = {"declared": [], "expected": expected, "error": str(error)}
            continue
        checks[profile] = {"declared": declared, "expected": expected,
                           "error": None if declared == [expected] else "profile/version mismatch"}
    return checks


def profile_passes(result):
    """The LTDS release treats only Violation results as must-fix."""
    return result["validated"] and not any(row["severity"] == "Violation" for row in result["rows"])


def outcome(result):
    """EARL outcome of one profile: untested when the preflight refused the case."""
    if not result["validated"]:
        return "untested"
    return "passed" if profile_passes(result) else "failed"


def local(term):
    term = term.strip()
    if term.startswith("<"):
        return re.split(r"[#/]", term.strip("<>"))[-1]
    return term.split("^^")[0].strip('"')


def assessment_graph(case, case_sha, results, release_files, engine, started, ended, commit=None):
    """Describe the run in EARL, DQV and PROV-O, using only standard terms.

    Each profile file gets one EARL assertion: the test is the profile IRI the
    pinned shapes expect, and the outcome is passed, failed, or untested when
    the preflight refused the case. Each official SHACL shape is the DQV
    metric. Each measurement counts the objects that fail that shape. A shape
    with no failing object has no measurement. Files are identified by their
    SHA-256. `case_sha` is the case ZIP's hash, or None for a folder.
    """
    from rdflib import BNode, Graph, Literal, Namespace, URIRef
    from rdflib.namespace import DCTERMS, PROV, RDF, RDFS, SH, XSD

    dqv = Namespace("http://www.w3.org/ns/dqv#")
    earl = Namespace("http://www.w3.org/ns/earl#")
    spdx = Namespace("http://spdx.org/rdf/terms#")
    pub = Namespace("https://busbar.example/publishing#")
    run_id = case_sha or results[0]["sha256"]
    base = Namespace(f"https://busbar.example/id/quality/ltds/{run_id[:16]}/")
    graph = Graph()
    for prefix, namespace in (("dqv", dqv), ("prov", PROV), ("dcterms", DCTERMS), ("sh", SH),
                              ("run", base), ("pub", pub), ("spdx", spdx), ("earl", earl)):
        graph.bind(prefix, namespace)

    def entity(sha, title):
        node = URIRef(f"urn:sha256:{sha}")
        graph.add((node, RDF.type, PROV.Entity))
        graph.add((node, DCTERMS.title, Literal(title)))
        # Same checksum form as the catalogue's pub:FileArtifact, so a SPARQL
        # join on spdx:checksumValue reaches every recorded occurrence of these bytes.
        if (node, spdx.checksum, None) not in graph:
            checksum = BNode()
            graph.add((node, spdx.checksum, checksum))
            graph.add((checksum, RDF.type, spdx.Checksum))
            graph.add((checksum, spdx.algorithm, spdx.checksumAlgorithm_sha256))
            graph.add((checksum, spdx.checksumValue, Literal(sha)))
        return node

    activity = base.run
    graph.add((activity, RDF.type, PROV.Activity))
    graph.add((activity, RDFS.label, Literal(f"LTDS SHACL conformance check of {case}")))
    graph.add((activity, PROV.startedAtTime, Literal(started, datatype=XSD.dateTime)))
    graph.add((activity, PROV.endedAtTime, Literal(ended, datatype=XSD.dateTime)))
    case_node = entity(case_sha, case) if case_sha else None
    if case_node:
        graph.add((activity, PROV.used, case_node))
    for title, sha in release_files:
        graph.add((activity, PROV.used, entity(sha, title)))
    def software(name, label):
        agent = base[name]  # named within the run so reruns serialise the same way
        graph.add((agent, RDF.type, PROV.SoftwareAgent))
        graph.add((agent, RDFS.label, Literal(label)))
        graph.add((activity, PROV.wasAssociatedWith, agent))
        return agent

    if engine:
        software("engine", engine)
    runner = software("runner", f"conformance/ltds/run.py at commit {commit}" if commit else "conformance/ltds/run.py")

    measurements = set()
    for result in results:
        data = entity(result["sha256"], result["file"])
        if case_node:
            graph.add((data, DCTERMS.isPartOf, case_node))
        for declaration in result["declared"]:
            graph.add((data, pub.declaredProfile, URIRef(declaration)))
        expected = URIRef(result["expected"])
        if profile_passes(result):
            graph.add((data, DCTERMS.conformsTo, expected))
        graph.add((activity, PROV.used, data))

        assertion, verdict = base[f'{result["profile"]}/assertion'], base[f'{result["profile"]}/result']
        graph.add((assertion, RDF.type, earl.Assertion))
        graph.add((assertion, earl.assertedBy, runner))
        graph.add((assertion, earl.subject, data))
        graph.add((assertion, earl.test, expected))
        graph.add((assertion, earl.mode, earl.automatic))
        graph.add((assertion, earl.result, verdict))
        graph.add((assertion, PROV.wasGeneratedBy, activity))
        graph.add((verdict, RDF.type, earl.TestResult))
        graph.add((verdict, earl.outcome, earl[outcome(result)]))
        if not result["validated"]:
            graph.add((verdict, DCTERMS.description, Literal(
                f'Not validated: {result["error"]}. Declared: '
                f'{", ".join(result["declared"]) or "none"}; expected: {result["expected"]}.')))
            continue

        shapes = entity(result["shapes"][1], result["shapes"][0].split("/")[-1])
        if result["fixed"]:
            graph.add((shapes, RDFS.comment, Literal(
                "Used with the correction listed in conformance/ltds/README.md.")))
        for row in result["rows"]:
            metric = URIRef(row["shape"])
            graph.add((metric, RDF.type, dqv.Metric))
            graph.add((metric, DCTERMS.isPartOf, shapes))
            name = re.split(r"[#/]", row["shape"])[-1]
            measurement = base[f'{result["profile"]}/{name}']
            if measurement in measurements:
                raise SystemExit(f"Two reported shapes share the local name {name}; measurement IRIs would merge.")
            measurements.add(measurement)
            graph.add((measurement, RDF.type, dqv.QualityMeasurement))
            graph.add((measurement, dqv.isMeasurementOf, metric))
            graph.add((measurement, dqv.computedOn, data))
            graph.add((measurement, dqv.value, Literal(row["objects"], datatype=XSD.integer)))
            graph.add((measurement, SH.resultSeverity, SH[row["severity"]]))
            graph.add((measurement, PROV.wasGeneratedBy, activity))
    return graph


def write_assessment(output, case_name, case_sha, results, engine, started, release_files, ended=None):
    ended = ended or datetime.now(timezone.utc).isoformat(timespec="seconds")
    commit = subprocess.run(["git", "-C", str(HERE), "rev-parse", "--short", "HEAD"],
                            capture_output=True, text=True).stdout.strip() or None
    graph = assessment_graph(case_name, case_sha, results, release_files, engine, started, ended, commit)
    output.mkdir(parents=True, exist_ok=True)
    graph.serialize(output / "assessment.ttl", format="turtle")


def invoke(case_name, case_sha, files, checks, release, workdir, output):
    """Run the pinned bundle for already identified and checked case members."""
    if not checks or checks != profile_preflight(files) or any(check["error"] for check in checks.values()):
        raise ValueError("Cannot validate without a matching profile preflight")
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    mapping = read_datatype_map(release_file(release, RELEASE["datatypes"]))
    output.mkdir(parents=True, exist_ok=True)
    results = [validate(profile, check["declared"][0], files, release, mapping, workdir, output)
               for profile, check in checks.items()]
    ended = datetime.now(timezone.utc).isoformat(timespec="seconds")
    probe = jena("riot", "--version", stdout=subprocess.PIPE)
    engine = (probe.stdout + probe.stderr).strip().splitlines()[0].replace(" RIOT", "")
    release_files = [(path.split("/")[-1], sha) for path, sha in RELEASE.values()]
    release_files += [(PROFILES[r["profile"]]["rdfs"][0].split("/")[-1], PROFILES[r["profile"]]["rdfs"][1])
                      for r in results]
    write_assessment(output, case_name, case_sha, results, engine, started, release_files, ended)
    return engine, results


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("case", type=Path, help="folder or ZIP holding EQ.xml and other profile files")
    parser.add_argument("--release", type=Path, required=True, help="unpacked LTDS Grid Modelling v2-1-1 folder")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--member-directory", help="Relative directory holding the profiles")
    args = parser.parse_args()

    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    case_sha = sha256(args.case) if args.case.is_file() else None
    with tempfile.TemporaryDirectory() as tmp:
        workdir = Path(tmp)
        files = case_files(args.case, workdir, args.member_directory)
        if "EQ" not in files:
            raise SystemExit("The case has no EQ.xml.")
        checks = profile_preflight(files)
        errors = [f"{profile}: {check['error']}; expected {check['expected']}; "
                  f"declared {', '.join(check['declared']) or '(none)'}"
                  for profile, check in checks.items() if check["error"]]
        if errors:
            print("NOT VALIDATED:\n" + "\n".join(errors), file=sys.stderr)
            results = not_validated(files, checks)
            write_assessment(args.output, args.case.name, case_sha, results, None, started, [])
            return 2
        _, results = invoke(args.case.name, case_sha, files, checks, args.release, workdir, args.output)

    for result in results:
        objects = {severity: sum(r["objects"] for r in result["rows"] if r["severity"] == severity)
                   for severity in ("Violation", "Warning", "Info")}
        # A profile passes when no object fails a Violation, which the release
        # defines as "must be fixed". sh:conforms is false as soon as any result
        # exists, Info included, so it is not used as the verdict.
        print(f'{result["profile"]:<7} {"PASS" if profile_passes(result) else "FAIL"}  '
              + "  ".join(f"{key}={value:,}" for key, value in objects.items()))


if __name__ == "__main__":
    sys.exit(main())
