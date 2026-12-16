"""Regression checks for the Blyth publication and report (no publisher bytes)."""
import importlib.util
import json
from pathlib import Path
import sys
import unittest

from rdflib import Graph, Literal, Namespace, RDF, URIRef
from rdflib.namespace import DCTERMS as DCT, FOAF, PROV, SH

from busbar.build_observations import DCAT, PUB
from busbar.resources import load_graph, load_recorded_editions

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/publication-model"
spec = importlib.util.spec_from_file_location("blyth_example", EXAMPLE / "assess_blyth.py")
blyth = importlib.util.module_from_spec(spec)
sys.path.insert(0, str(EXAMPLE))
try:
    spec.loader.exec_module(blyth)
finally:
    sys.path.pop(0)

NPG = "https://busbar.example/id/grid/uk/dno/npg"
SERIES = URIRef(f"{NPG}/series/ltds-cim-northeast")
EDITION = URIRef(f"{NPG}/editions/ltds-cim-northeast/2026-11")
SPDX = Namespace("http://spdx.org/rdf/terms#")
DOC = URIRef("https://busbar.example/id/references/npg/northeast-ltds/2026-11")
CASES = {"blyth-fault-level": {"EQ.xml": False, "SC.xml": True, "SCR.xml": True},
         "blyth-system-capacity": {"EQ.xml": False, "SYSCAP.xml": True}}


class RecordedBlythTests(unittest.TestCase):
    def test_active_catalogue_and_exact_case_scope(self):
        catalogue = load_graph("catalogue.ttl")
        cat = URIRef("https://busbar.example/id/grid/catalogues/busbar")
        self.assertIn((cat, DCAT.dataset, SERIES), catalogue)
        self.assertIn((cat, DCAT.dataset, URIRef("https://busbar.example/id/npg.cim.yorkshire")), catalogue)
        for triple in catalogue:
            self.assertTrue(all(not str(term).startswith("https://busbar.example/id/npg.cim.northeast") for term in triple))
        graph = load_recorded_editions()
        self.assertEqual(set(graph.subjects(DCAT.inSeries, SERIES)), {EDITION})
        self.assertIn((EDITION, DCT.references, DOC), graph)
        self.assertEqual(set(graph.objects(EDITION, DCT.relation)), {blyth.report_iri(slug) for slug in CASES})
        dist, = graph.objects(EDITION, DCAT.distribution)
        outer, = graph.objects(dist, PUB.artifact)
        names = set()
        for case in graph.objects(outer, PUB.archiveMember):
            files = set(graph.objects(case, PUB.archiveMember))
            names.add(frozenset(str(graph.value(file, PUB.memberPath)).rsplit("/", 1)[-1] for file in files))
            self.assertTrue(all((file, DCT.conformsTo, None) not in graph for file in files))
        self.assertEqual(names, {frozenset(files) for files in CASES.values()})
        document = load_graph("definitions/references/npg-northeast-ltds-november-2026.ttl")
        self.assertIn((DOC, RDF.type, FOAF.Document), document)
        self.assertIn((DOC, DCT.references,
                       URIRef("https://cim.bsigroup.com/releases/ltds/ltds-grid-modelling-v2-1-1-r15/")), document)

    def test_case_manifests_pin_the_recorded_edition(self):
        pins = json.loads(blyth.PINS.read_text())
        entry, = pins["editions"]
        cases = blyth.load_cases(pins, entry, pins_document_sha())
        self.assertEqual({case["slug"] for case in cases}, set(CASES))
        broken = json.loads(json.dumps(pins))
        broken["editions"][0]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "recorded edition package"):
            blyth.load_cases(broken, broken["editions"][0], pins_document_sha())

    def test_reports_link_exact_artifacts_and_separate_presence_from_conformance(self):
        for slug, expected in CASES.items():
            with self.subTest(slug):
                self.check_report(slug, expected)

    def check_report(self, slug, expected):
        g = Graph().parse(blyth.RESULTS / slug / "assessment.ttl")
        report = blyth.report_iri(slug)
        d = blyth.DQV
        run, = g.objects(report, PROV.wasGeneratedBy)
        self.assertIn((run, PROV.used, DOC), g)
        self.assertIn((report, DCT.subject, EDITION), g)
        presence, = g.subjects(d.isMeasurementOf, blyth.PRESENCE_METRIC)
        self.assertEqual(g.value(presence, d.value), Literal(True))
        case, = g.objects(presence, d.computedOn)
        editions = load_recorded_editions()
        self.assertIn((case, RDF.type, PUB.ArchiveArtifact), editions)
        verdicts = {}
        for verdict in g.subjects(d.isMeasurementOf, blyth.VERDICT_METRIC):
            file, = g.objects(verdict, d.computedOn)
            self.assertIn((case, PUB.archiveMember, file), editions)
            self.assertIn((run, PROV.used, file), g)
            path, = editions.objects(file, PUB.memberPath)
            verdicts[str(path).rsplit("/", 1)[-1]] = g.value(verdict, d.value).toPython()
            profile, = editions.objects(file, PUB.declaredProfile)
            self.assertEqual((file, DCT.conformsTo, profile) in g, verdicts[str(path).rsplit("/", 1)[-1]])
        self.assertEqual(verdicts, expected)
        self.assertEqual(sum(int(g.value(row, d.value)) for row in g.subjects(SH.resultSeverity, SH.Violation)), 350)
        # The runner's checksum form lets the catalogue join reach these files.
        self.assertIn((None, SPDX.checksumValue, None), g)


def pins_document_sha():
    document = load_graph("definitions/references/npg-northeast-ltds-november-2026.ttl")
    checksum = document.value(DOC, SPDX.checksum)
    return str(document.value(checksum, SPDX.checksumValue))


if __name__ == "__main__":
    unittest.main()
