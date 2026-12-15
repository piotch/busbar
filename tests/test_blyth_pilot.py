"""Regression checks for the Blyth publication and report (no publisher bytes)."""
import importlib.util
from io import BytesIO
from pathlib import Path
import sys
import unittest
import warnings
from zipfile import ZipFile

from rdflib import Graph, Literal, RDF, URIRef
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
DOC = URIRef("https://busbar.example/id/references/npg/northeast-ltds/2026-11")
PATHS = [f"case/{name}" for name in sorted(blyth.EXPECTED)]


def zipped(paths):
    buffer = BytesIO()
    with ZipFile(buffer, "w") as z:
        for path in paths:
            z.writestr(path, "synthetic file")
    return buffer.getvalue()


class CasePresenceTests(unittest.TestCase):
    def test_checks_exact_required_members(self):
        directory, content = blyth.case_members(zipped(PATHS), PATHS)
        self.assertEqual(directory, "case")
        self.assertEqual(set(content), set(PATHS))
        with self.assertRaisesRegex(ValueError, "found 0"):
            blyth.case_members(zipped(PATHS[:-1]), PATHS)
        with self.assertRaisesRegex(ValueError, "must pin EQ.xml, SC.xml and SCR.xml"):
            blyth.case_members(zipped(PATHS[:-1]), PATHS[:-1])
        with self.assertRaisesRegex(ValueError, "unexpected XML"):
            blyth.case_members(zipped(PATHS + ["elsewhere/EQ.xml"]), PATHS)

    def test_rejects_duplicate_zip_entries(self):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            content = zipped(PATHS + PATHS[:1])
        with self.assertRaisesRegex(ValueError, "found 2"):
            blyth.case_members(content, PATHS)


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
        self.assertIn((EDITION, DCT.relation, blyth.REPORT), graph)
        dist, = graph.objects(EDITION, DCAT.distribution)
        outer, = graph.objects(dist, PUB.artifact)
        case, = graph.objects(outer, PUB.archiveMember)
        files = set(graph.objects(case, PUB.archiveMember))
        self.assertEqual({str(graph.value(file, PUB.memberPath)).rsplit("/", 1)[-1] for file in files}, blyth.EXPECTED)
        self.assertTrue(all((file, DCT.conformsTo, None) not in graph for file in files))
        document = load_graph("definitions/references/npg-northeast-ltds-november-2026.ttl")
        self.assertIn((DOC, RDF.type, FOAF.Document), document)
        self.assertIn((DOC, DCT.references,
                       URIRef("https://cim.bsigroup.com/releases/ltds/ltds-grid-modelling-v2-1-1-r15/")), document)

    def test_report_links_exact_artifacts_and_separates_presence_from_conformance(self):
        g = Graph().parse(ROOT / "conformance/ltds/results/npg-northeast-2026-11/blyth-fault-level/assessment.ttl")
        d = blyth.DQV
        run, = g.objects(blyth.REPORT, PROV.wasGeneratedBy)
        self.assertIn((run, PROV.used, DOC), g)
        self.assertIn((blyth.REPORT, DCT.subject, EDITION), g)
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
        self.assertEqual(verdicts, {"EQ.xml": False, "SC.xml": True, "SCR.xml": True})
        self.assertEqual(sum(int(g.value(row, d.value)) for row in g.subjects(SH.resultSeverity, SH.Violation)), 350)


if __name__ == "__main__":
    unittest.main()
