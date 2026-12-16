import csv
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from openpyxl import Workbook
from pyshacl import validate
from rdflib import Dataset, Graph, Literal, RDF, URIRef
from rdflib.namespace import DCTERMS as DCT, PROV

from busbar.build_observations import DCAT, DEFINITIONS, METADATA, PUB
from busbar.capture_catalogue import load_declarations
from busbar.cim_header import MD
from busbar.resources import load_catalogue, load_graph, load_recorded_editions

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/publication-model"
ID = "https://busbar.example/id/grid/uk/dno"
NPG = URIRef(f"{ID}/npg/series/ecr")
NPG_WORKSHEET = URIRef(f"{ID}/npg/schemas/ecr-register/v1")
NGED = URIRef(f"{ID}/nged/series/ltds-cim-east-midlands")
NGED_SLUG = URIRef("https://connecteddata.nationalgrid.co.uk/dataset/ltds-common-information-model")


def example_module(name):
    spec = spec_from_file_location(name, EXAMPLE / f"{name}.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


record_editions = example_module("record_editions")
check_catalogue_links = example_module("check_catalogue_links")
SPDX = record_editions.SPDX


def checksum(graph, artifact):
    return graph.value(graph.value(artifact, SPDX.checksum), SPDX.checksumValue)


class PublicationModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.declarations, _ = load_declarations()
        cls.shapes = load_graph("shapes/publication-artifacts.ttl")
        cls.editions = load_recorded_editions()

    def test_recorded_editions_validate_alongside_legacy_enwl(self):
        graph = self.declarations + self.editions
        conforms, _, report = validate(graph, shacl_graph=self.shapes)
        self.assertTrue(conforms, report)
        self.assertIn((URIRef(f"{ID}/enwl/editions/ecr/2026-10-20/csv"),
                       DCT.conformsTo, URIRef(f"{ID}/enwl/schemas/ecr/v1")), graph)

    def test_six_dno_ecr_series_are_curated_and_have_recorded_editions(self):
        catalogue = load_catalogue()
        catalog = URIRef("https://busbar.example/id/grid/catalogues/busbar")
        for dno in ("enwl", "nged", "npg", "spen", "ssen", "ukpn"):
            series = URIRef(f"{ID}/{dno}/series/ecr")
            with self.subTest(dno=dno):
                self.assertIn((catalog, DCAT.dataset, series), catalogue)
                self.assertIsNotNone(self.editions.value(series, DCAT.last))

    def test_archived_csv_records_match_manifest_and_only_assert_passing_checks(self):
        groups = json.loads((EXAMPLE / "ecr-rollout.json").read_text())
        for group in groups:
            series, schema = (URIRef(group[key]) for key in ("series", "csv_schema"))
            entry, = group["editions"]
            with self.subTest(series=series):
                self.assertIn((series, PUB.fileSchema, schema), self.declarations)
                self.assertNotIn((series, PUB.rollingCsvCapture, None), self.declarations)
                edition, = self.editions.subjects(DCAT.inSeries, series)
                self.assertTrue(str(edition).endswith("/" + entry["key"]))
                self.assertNotIn((edition, DCT.issued, None), self.editions)
                dist, = self.editions.objects(edition, DCAT.distribution)
                artifact, = self.editions.objects(dist, PUB.artifact)
                self.assertEqual(str(checksum(self.editions, artifact)), entry["sha256"])
                self.assertIn((dist, DCAT.downloadURL, URIRef(entry["url"])), self.editions)
                self.assertEqual((artifact, DCT.conformsTo, schema) in self.editions, "/ssen/" not in series)

    def test_csv_recording_checks_bytes_and_keeps_failed_editions(self):
        group = json.loads((EXAMPLE / "ecr-rollout.json").read_text())[0]
        schema = URIRef(group["csv_schema"])
        entry, = group["editions"]
        rules = record_editions.load_schema(self.declarations, schema)
        header = ",".join(sorted(c["titles"])[0] for c in rules["columns"]).encode() + b"\n"
        cells = ["11" if c["base"] == "decimal" else "Example" for c in rules["columns"]]
        valid = header + ",".join(cells).encode() + b"\n"
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / entry["file"]
            for content, expected in ((valid, True), (b"wrong,headers\n1,2\n", False), (header, False)):
                with self.subTest(expected=expected, content=content):
                    file.write_bytes(content)
                    entry["sha256"] = sha256(content).hexdigest()
                    graph = record_editions.record(group, file.parent, self.declarations)
                    artifact, = graph.objects(None, PUB.artifact)
                    self.assertEqual((artifact, DCT.conformsTo, schema) in graph, expected)
            file.write_bytes(valid)
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                record_editions.record(group, file.parent, self.declarations)

    def test_workbooks_have_distinct_editions_and_share_layout_and_column_schemas(self):
        graph = self.editions
        first, last = (graph.value(NPG, p) for p in (DCAT.first, DCAT.last))
        self.assertEqual({first, last}, set(graph.subjects(DCAT.inSeries, NPG)))
        self.assertTrue(str(first).endswith("/2026-09"))
        self.assertTrue(str(last).endswith("/2026-10"))
        self.assertIn((last, DCAT.prev, first), graph)
        artifacts = [graph.value(graph.value(edition, DCAT.distribution), PUB.artifact)
                     for edition in (first, last)]
        self.assertEqual(len({checksum(graph, file) for file in artifacts}), 2)
        self.assertIn((NPG, PUB.worksheetSchema, NPG_WORKSHEET), self.declarations)
        for file in artifacts:
            self.assertEqual(set(graph.objects(file, DCT.conformsTo)),
                             {URIRef(f"{ID}/npg/schemas/ecr-workbook/v1"), NPG_WORKSHEET})
        self.assertTrue(all((file, PUB.archiveMember, None) not in graph for file in artifacts))
        self.assertTrue(all((edition, DCT.issued, None) not in graph for edition in (first, last)))

    def test_matching_workbook_layout_without_columns_cannot_generate_conformance(self):
        group = json.loads((EXAMPLE / "editions.json").read_text())[0]
        entry = group["editions"][0]
        book = Workbook()
        book.remove(book.active)
        for title in group["sheets"]:
            book.create_sheet(title)
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / entry["file"]
            book.save(file)
            entry["sha256"] = sha256(file.read_bytes()).hexdigest()
            group["editions"] = [entry]
            with self.assertRaisesRegex(ValueError, "Worksheet schema check failed"):
                record_editions.record(group, file.parent, self.declarations)

    def test_cim_members_are_occurrences_not_alternative_distributions(self):
        graph = self.editions
        edition, = graph.subjects(DCAT.inSeries, NGED)
        dist, = graph.objects(edition, DCAT.distribution)
        outer, = graph.objects(dist, PUB.artifact)
        cases = set(graph.objects(outer, PUB.archiveMember))
        self.assertEqual(len(cases), 3)
        files = {file for case in cases for file in graph.objects(case, PUB.archiveMember)}
        self.assertEqual(len(files), 7)
        equipment = {file for file in files if str(graph.value(file, PUB.memberPath)) == "EQ.xml"}
        self.assertEqual(len(equipment), 3)
        self.assertEqual(len({checksum(graph, file) for file in equipment}), 2)
        for file in equipment:
            case, = graph.subjects(PUB.archiveMember, file)
            self.assertIn((file, PROV.wasDerivedFrom, case), graph)
            self.assertNotIn((file, RDF.type, DCAT.Distribution), graph)
            self.assertIn((file, PUB.declaredProfile, URIRef("http://ofgem.gov.uk/ns/CIM/LTDS/Equipment/7.0")), graph)
            self.assertNotIn((file, DCT.conformsTo, None), graph)
        self.assertIn((dist, DCT.modified, None), graph)
        self.assertNotIn((edition, DCT.modified, None), graph)
        self.assertIn((outer, PROV.generatedAtTime, None), graph)

    def test_shacl_rejects_a_member_without_path_or_valid_checksum(self):
        member = next(self.editions.objects(None, PUB.archiveMember))
        graph = self.declarations + self.editions
        graph.remove((member, PUB.memberPath, None))
        result = validate(graph, shacl_graph=self.shapes)
        self.assertFalse(result[0])
        self.assertIn("memberPath", result[2])
        graph = self.declarations + self.editions
        graph.set((graph.value(member, SPDX.checksum), SPDX.checksumValue, Literal("not-a-sha256")))
        result = validate(graph, shacl_graph=self.shapes)
        self.assertFalse(result[0])
        self.assertIn("checksumValue", result[2])

    def test_example_generator_checks_bytes_before_parsing_archive_and_reads_profile_header(self):
        profile = URIRef("https://publisher.example/profile/1")
        xml = f'''<rdf:RDF xmlns:md="{MD[1:-1]}" xmlns:rdf="{RDF}">
          <md:FullModel><md:Model.profile rdf:resource="{profile}"/></md:FullModel>
        </rdf:RDF>'''.encode()
        stream = BytesIO()
        with ZipFile(stream, "w") as package:
            package.writestr("profile.xml", xml)
        content = stream.getvalue()
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "case.zip"
            file.write_bytes(b"not a zip")
            group = {"series": str(NGED), "kind": "zip", "editions": [{
                "key": "synthetic", "title": "Example", "file": file.name,
                "sha256": sha256(content).hexdigest(), "url": "https://publisher.example/case.zip",
                "retrieved": "2026-01-01T00:00:00Z",
            }]}
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                record_editions.record(group, file.parent, self.declarations)
            file.write_bytes(content)
            graph = record_editions.record(group, file.parent, self.declarations)
        member, = graph.objects(None, PUB.archiveMember)
        self.assertIn((member, PUB.declaredProfile, profile), graph)
        self.assertEqual(str(checksum(graph, member)), sha256(xml).hexdigest())


class CatalogueLinkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.checks = json.loads((EXAMPLE / "catalogue_checks.json").read_text())
        cls.declarations, _ = load_declarations()

    def setUp(self):
        self.dataset = Dataset(default_union=False).parse(EXAMPLE / "catalogue-excerpts.trig", format="trig")
        for triple in self.declarations:
            self.dataset.graph(DEFINITIONS).add(triple)
        self.nged_check = self.checks[-1]
        self.observation = URIRef(f"{self.nged_check['catalogue']}/observations/{self.nged_check['id']}")

    def test_public_excerpts_reproduce_exact_result_rows_and_match_pinned_hashes(self):
        rows = check_catalogue_links.queries(self.dataset, self.checks)
        columns = ("result", "series", "observation", "tracked_dataset_iri")
        with (EXAMPLE / "catalogue-results.tsv").open() as file:
            expected = [tuple(row[name] for name in columns) for row in csv.DictReader(file, delimiter="\t")]
        self.assertEqual([tuple(map(str, (row.result, row.series, row.observation, row.source)))
                          for row in rows], expected)
        for check, row in zip(self.checks, rows):
            self.assertEqual(str(row.result), "matched")
            self.assertEqual(self.dataset.graph(METADATA).value(row.observation, PUB.contentHash),
                             Literal(check["content_hash"]))

    def result(self, check=None):
        row, = check_catalogue_links.queries(self.dataset, [check or self.nged_check])
        return str(row.result)

    def test_a_real_landing_page_is_not_an_exact_dataset_iri_match(self):
        graph = self.dataset.graph(DEFINITIONS)
        uuid = graph.value(NGED, PUB.tracksSourceDataset)
        self.assertIn((uuid, DCAT.landingPage, NGED_SLUG), graph)
        graph.set((NGED, PUB.tracksSourceDataset, NGED_SLUG))
        self.assertEqual(self.result(), "unresolved-dataset")

    def test_match_requires_membership_in_the_selected_snapshot(self):
        self.dataset.graph(self.observation).remove((None, DCAT.dataset, None))
        self.assertEqual(self.result(), "unresolved-dataset")

    def test_missing_failed_or_wrong_catalogue_are_not_unresolved_datasets(self):
        self.assertEqual(self.result({**self.nged_check, "id": "missing"}), "missing-observation")
        metadata = self.dataset.graph(METADATA)
        metadata.set((self.observation, PUB.status, Literal("failed")))
        self.assertEqual(self.result(), "failed-observation")
        metadata.set((self.observation, PUB.status, Literal("success")))
        metadata.set((self.observation, PUB.observedCatalog, URIRef(f"{ID}/npg/catalogue")))
        self.assertEqual(self.result(), "wrong-catalogue")

    def test_success_metadata_without_publisher_catalogue_is_not_a_match(self):
        self.dataset.graph(self.observation).remove((None, None, None))
        self.assertEqual(self.result(), "missing-snapshot-catalogue")
