"""Offline integration checks for saved evidence; no originals or Jena required."""
import json
from pathlib import Path
import re
import unittest

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCAT, DCTERMS, PROV, RDF, SH

ROOT = Path(__file__).resolve().parents[1]
LTDS = ROOT / "conformance/ltds"
SPDX = Namespace("http://spdx.org/rdf/terms#")
DQV = Namespace("http://www.w3.org/ns/dqv#")
EARL = Namespace("http://www.w3.org/ns/earl#")
PUB = Namespace("https://busbar.example/publishing#")


def catalogue_query():
    blocks = re.findall(r"```sparql\n(.*?)```", (LTDS / "README.md").read_text(), re.S)
    return next(q for q in blocks if "SELECT DISTINCT ?edition ?distribution" in q)


def checksum_nodes(graph, sha):
    return {node for checksum in graph.subjects(SPDX.checksumValue, Literal(sha))
            if (checksum, SPDX.algorithm, SPDX.checksumAlgorithm_sha256) in graph
            for node in graph.subjects(SPDX.checksum, checksum)}


class SavedEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = Graph().parse(ROOT / "model/files.ttl")
        cls.documents = Graph().parse(ROOT / "model/data/documents.ttl")

    def test_six_manifests_match_saved_reports_and_current_catalogue(self):
        manifests = sorted((LTDS / "rollout/manifests").glob("*.json"))
        self.assertEqual(len(manifests), 6)
        self.assertEqual({p.name for p in manifests},
                         {p.name for p in (LTDS / "rollout/results").glob("*.json")})
        totals = {"npg-blyth-faultlevel": 6, "npg-blyth-capacity": 6,
                  "ssen-shepd-capacity": 142, "ssen-sepd-faultlevel": 1,
                  "ssen-sepd-capacity-existing": 1, "ssen-sepd-capacity-future": 1}
        for path in manifests:
            with self.subTest(case=path.stem):
                pins = json.loads(path.read_text())
                report = json.loads((LTDS / "rollout/results" / path.name).read_text())
                for key in ("id", "edition", "kind", "package", "case", "applicability"):
                    self.assertEqual(pins[key], report[key], key)
                self.assertTrue(checksum_nodes(self.files, pins["package"]["sha256"]))
                self.assertTrue(checksum_nodes(self.documents, pins["package"]["sha256"]))
                self.assertEqual(set(pins["members"]), set(report["profiles"]))
                self.assertEqual(report["presence"], "pass")
                for profile, member in pins["members"].items():
                    saved = report["profiles"][profile]
                    for key in ("path", "sha256"):
                        self.assertEqual(member[key], saved[key])
                    self.assertEqual(saved["declared"], [saved["expected"]])
                    self.assertIsNone(saved["error"])
                    occurrences = checksum_nodes(self.documents, member["sha256"])
                    self.assertTrue(occurrences)
                    for occurrence in occurrences:
                        self.assertIn((occurrence, RDF.type, DCAT.Distribution), self.documents)
                        self.assertIn((occurrence, DCTERMS.conformsTo,
                                       URIRef(saved["expected"])), self.documents)
                    failed = any(r["severity"] == "Violation" for r in saved["shape_results"])
                    self.assertEqual(saved["outcome"], "fail" if failed else "pass")
                self.assertEqual(report["outcome"], "fail")
                self.assertEqual(sum(r["objects"] for r in report["profiles"]["EQ"]["shape_results"]
                                     if r["severity"] == "Violation"), totals[path.stem])

    def test_documented_join_reaches_every_saved_measurement(self):
        assessments = sorted((LTDS / "results").rglob("assessment.ttl"))
        self.assertEqual(len(assessments), 8)
        for path in assessments:
            with self.subTest(assessment=str(path.relative_to(LTDS))):
                assessment = Graph().parse(path)
                combined = self.documents + assessment
                rows = list(combined.query(catalogue_query()))
                measured = {(rule, value) for measurement, rule in
                            assessment.subject_objects(DQV.isMeasurementOf)
                            for value in assessment.objects(measurement, DQV.value)
                            if (measurement, SH.resultSeverity, None) in assessment}
                self.assertEqual({(r.rule, r.objects) for r in rows}, measured)
                for assertion, file in assessment.subject_objects(EARL.subject):
                    profile = assessment.value(assertion, EARL.test)
                    result = assessment.value(assertion, EARL.result)
                    outcome = assessment.value(result, EARL.outcome)
                    self.assertIn(outcome, (EARL.passed, EARL.failed, EARL.untested))
                    # The retired Blyth workflow moved conformsTo to the
                    # occurrence, while retaining EARL on the checksum entity.
                    subjects = {file, *assessment.subjects(PROV.specializationOf, file)}
                    self.assertEqual(any((s, DCTERMS.conformsTo, profile) in assessment
                                         for s in subjects), outcome == EARL.passed)
                    self.assertTrue(list(assessment.objects(file, PUB.declaredProfile)))
                    # Declarations in the catalogue must not turn an untested
                    # assessment into a pass when graphs are combined.
                    if outcome == EARL.untested:
                        self.assertFalse(list(assessment.subjects(DQV.computedOn, file)))
                # The native findings retain their published severities.
                for severity in assessment.objects(None, SH.resultSeverity):
                    self.assertIn(severity, (SH.Violation, SH.Warning, SH.Info))

    def test_documented_join_requires_sha256_and_preserves_occurrences(self):
        graph = Graph().parse(data='''
            @prefix spdx: <http://spdx.org/rdf/terms#> .
            @prefix dcat: <http://www.w3.org/ns/dcat#> .
            @prefix dqv: <http://www.w3.org/ns/dqv#> .
            @prefix sh: <http://www.w3.org/ns/shacl#> .
            <urn:m> dqv:isMeasurementOf <urn:rule>; dqv:value 1;
                dqv:computedOn <urn:bytes>; sh:resultSeverity sh:Violation .
            <urn:bytes> spdx:checksum [spdx:algorithm spdx:checksumAlgorithm_sha256; spdx:checksumValue "abc"] .
            <urn:edition> dcat:distribution <urn:first>, <urn:second>, <urn:wrong> .
            <urn:first> a dcat:Distribution; spdx:checksum [spdx:algorithm spdx:checksumAlgorithm_sha256; spdx:checksumValue "abc"] .
            <urn:second> a dcat:Distribution; spdx:checksum [spdx:algorithm spdx:checksumAlgorithm_sha256; spdx:checksumValue "abc"] .
            <urn:wrong> a dcat:Distribution; spdx:checksum [spdx:algorithm spdx:checksumAlgorithm_sha1; spdx:checksumValue "abc"] .
        ''', format="turtle")
        self.assertEqual({str(r.distribution) for r in graph.query(catalogue_query())},
                         {"urn:first", "urn:second"})
        measured_checksum = graph.value(URIRef("urn:bytes"), SPDX.checksum)
        graph.set((measured_checksum, SPDX.algorithm, SPDX.checksumAlgorithm_sha1))
        self.assertEqual(list(graph.query(catalogue_query())), [])
