import hashlib
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from rdflib import BNode, Graph, Literal, URIRef

from conformance.ltds import record_preflight as pilot


def zip_bytes(files):
    with BytesIO() as buffer:
        with ZipFile(buffer, "w") as archive:
            for name, data in files.items():
                archive.writestr(name, data)
        return buffer.getvalue()


class RecordedPreflightTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.notes = self.folder / "notes.pdf"
        self.notes.write_bytes(b"example notes")
        self.archive = self.folder / "publication.zip"
        self.editions = self.folder / "editions.ttl"
        self.graph = Graph()
        self.case = URIRef("urn:example:case")
        self.eq = URIRef("urn:example:EQ")
        self.root = URIRef("urn:example:archive")
        distribution = URIRef("urn:example:distribution")
        self.graph.add((pilot.EDITION, pilot.DCAT.distribution, distribution))
        self.graph.add((distribution, pilot.DCAT.downloadURL, URIRef("https://example.org/publication.zip")))
        self.graph.add((distribution, pilot.PUB.artifact, self.root))
        self.graph.add((self.root, pilot.PUB.archiveMember, self.case))
        self.graph.add((self.case, pilot.PUB.memberPath, Literal(pilot.CASE)))
        self.write_inputs()
        notes_hash = hashlib.sha256(self.notes.read_bytes()).hexdigest()
        self.addCleanup(patch.stopall)
        patch.object(pilot, "NOTES_HASH", notes_hash).start()
        patch.object(pilot, "release_file", side_effect=lambda _, entry: Path(entry[0])).start()

    def describe_bytes(self, node, content):
        checksum = BNode()
        self.graph.add((node, pilot.SPDX.checksum, checksum))
        self.graph.add((checksum, pilot.SPDX.algorithm, pilot.SPDX.checksumAlgorithm_sha256))
        self.graph.add((checksum, pilot.SPDX.checksumValue, Literal(hashlib.sha256(content).hexdigest())))

    def write_inputs(self):
        files = {}
        for profile in pilot.CASE_PROFILES:
            iri = "https://example.org/older/" + profile if profile == "EQ" else pilot.PROFILES[profile]["iri"]
            data = f'''<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
                           xmlns:md="http://iec.ch/TC57/61970-552/ModelDescription/1#">
                         <md:FullModel><md:Model.profile>{iri}</md:Model.profile></md:FullModel>
                       </rdf:RDF>'''.encode()
            name, node = profile + ".xml", URIRef("urn:example:" + profile)
            files[name] = data
            self.graph.add((self.case, pilot.PUB.archiveMember, node))
            self.graph.add((node, pilot.PUB.memberPath, Literal(name)))
            self.graph.add((node, pilot.PUB.declaredProfile, URIRef(iri)))
            self.describe_bytes(node, data)
        case_bytes = zip_bytes(files)
        self.describe_bytes(self.case, case_bytes)
        package_bytes = zip_bytes({pilot.CASE: case_bytes})
        self.describe_bytes(self.root, package_bytes)
        self.archive.write_bytes(package_bytes)
        self.graph.serialize(self.editions, format="turtle")

    def record(self):
        return pilot.record(self.editions, self.archive, self.notes, self.folder)

    def test_mismatched_case_reports_each_linked_artifact_as_not_validated(self):
        report = self.record()
        self.assertEqual(report["edition"], str(pilot.EDITION))
        self.assertEqual(report["case"]["artifact"], str(self.case))
        self.assertEqual(report["outcome"], "not-validated")
        self.assertIsNone(report["shacl_engine"])
        eq = report["profiles"]["EQ"]
        self.assertEqual(eq["artifact"], str(self.eq))
        self.assertEqual(eq["error"], "profile/version mismatch")
        self.assertEqual(eq["candidate_shapes"]["sha256"], pilot.PROFILES["EQ"]["shapes"][1])
        self.assertIsNone(report["profiles"]["SC"]["error"])
        self.assertTrue(all(profile["outcome"] == "not-validated" for profile in report["profiles"].values()))

    def test_rejects_changed_package_before_trying_to_read_its_contents(self):
        self.archive.write_bytes(b"not the recorded file")
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch for recorded artifact"):
            self.record()

    def test_rejects_edition_metadata_that_disagrees_with_the_header(self):
        self.graph.set((self.eq, pilot.PUB.declaredProfile, URIRef(pilot.PROFILES["EQ"]["iri"])))
        self.graph.serialize(self.editions, format="turtle")
        with self.assertRaisesRegex(ValueError, "EQ header does not match"):
            self.record()
