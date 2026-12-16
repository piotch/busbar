from contextlib import redirect_stderr
import importlib.util
from io import StringIO
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

RUN = Path(__file__).resolve().parents[1] / "conformance" / "ltds" / "run.py"
spec = importlib.util.spec_from_file_location("ltds_run", RUN)
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)

XSD = "http://www.w3.org/2001/XMLSchema#"
CIM = "http://iec.ch/TC57/CIM100#"


class DatatypeTest(unittest.TestCase):
    def test_reads_java_properties_datatype_map(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "map.properties"
            path.write_text(
                "#comment\n"
                "http\\://iec.ch/TC57/CIM100\\#PowerTransformerEnd.ratedS="
                "Datatype[http\\://www.w3.org/2001/XMLSchema\\#float -> class java.lang.Float]\n"
                "http\\://iec.ch/TC57/CIM100\\#X.day=Datatype[http\\://www.w3.org/2001/XMLSchema\\#gMonthDay]\n",
                encoding="utf-8")
            self.assertEqual(run.read_datatype_map(path), {
                CIM + "PowerTransformerEnd.ratedS": XSD + "float",
                CIM + "X.day": XSD + "gMonthDay",
            })

    def test_types_only_mapped_plain_literals(self):
        mapping = {CIM + "PowerTransformerEnd.ratedS": XSD + "float"}
        lines = [
            f'<urn:a> <{CIM}PowerTransformerEnd.ratedS> "100.0" .\n',
            f'<urn:a> <{CIM}IdentifiedObject.name> "T1" .\n',
            f'<urn:a> <{CIM}PowerTransformerEnd.ratedS> "1"^^<{XSD}integer> .\n',
        ]
        self.assertEqual(list(run.type_literals(lines, mapping)), [
            f'<urn:a> <{CIM}PowerTransformerEnd.ratedS> "100.0"^^<{XSD}float> .\n',
            lines[1],
            lines[2],
        ])


class ShapeFixTest(unittest.TestCase):
    def test_fix_applies_once_and_fails_loudly_when_stale(self):
        self.assertIn("GROUP BY $this\n", run.fix_shapes("GROUP BY $this ?typesall\n", "EQ"))
        with self.assertRaises(SystemExit):
            run.fix_shapes("already fixed", "EQ")
        self.assertEqual(run.fix_shapes("untouched", "SC"), "untouched")


class CaseLayoutTest(unittest.TestCase):
    def test_can_select_nested_directory_without_changing_case_zip(self):
        from zipfile import ZipFile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            case = root / "case.zip"
            with ZipFile(case, "w") as z:
                z.writestr("case/EQ.xml", "example")
            self.assertEqual(run.case_files(case, root, "case")["EQ"].read_text(), "example")
            with self.assertRaises(ValueError):
                run.case_files(root, root, "../other")


class PreflightTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def header(self, name, markup):
        file = self.root / f"{name}.xml"
        file.write_text(f'''<r:RDF xmlns:r="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
          xmlns:m="http://iec.ch/TC57/61970-552/ModelDescription/1#">
          <m:FullModel>{markup}</m:FullModel></r:RDF>''', encoding="utf-8")
        return file

    def test_detects_profile_by_namespace_from_literal_and_resource(self):
        expected = run.PROFILES["EQ"]["iri"]
        for value in (f"<m:Model.profile>{expected}</m:Model.profile>",
                      f'<m:Model.profile r:resource="{expected}"/>'):
            checks = run.profile_preflight({"EQ": self.header("EQ", value)})
            self.assertEqual(checks["EQ"], {"declared": [expected], "expected": expected, "error": None})

    def test_missing_or_ambiguous_profile_is_not_matched(self):
        checks = run.profile_preflight({"EQ": self.header("EQ", "")})
        self.assertEqual(checks["EQ"]["declared"], [])
        self.assertIn("no valid profile", checks["EQ"]["error"])
        ambiguous = (f'<m:Model.profile>{run.PROFILES["EQ"]["iri"]}</m:Model.profile>'
                     '<m:Model.profile>https://example.org/another-profile</m:Model.profile>')
        checks = run.profile_preflight({"EQ": self.header("EQ", ambiguous)})
        self.assertEqual(checks["EQ"]["error"], "profile/version mismatch")

    def test_a_mismatch_in_a_companion_aborts_before_loading_the_release_or_running_jena(self):
        expected = run.PROFILES["EQ"]["iri"]
        self.header("EQ", f"<m:Model.profile>{expected}</m:Model.profile>")
        self.header("SC", f"<m:Model.profile>{run.LTDS}ShortCircuit/3.0</m:Model.profile>")
        output = self.root / "output"
        args = ["run.py", str(self.root), "--release", str(self.root / "absent"), "--output", str(output)]
        with patch.object(sys, "argv", args), patch.object(run, "jena") as jena, redirect_stderr(StringIO()) as stderr:
            self.assertEqual(run.main(), 2)
        jena.assert_not_called()
        self.assertFalse(output.exists())
        self.assertIn("NOT VALIDATED", stderr.getvalue())
        self.assertIn("ShortCircuit/3.0", stderr.getvalue())
        self.assertIn("ShortCircuit/4.0", stderr.getvalue())


class CaseFilesTest(unittest.TestCase):
    def test_finds_profiles_in_subfolders_and_rejects_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "EMIDS").mkdir()
            (root / "EMIDS" / "EQ.xml").write_text("")
            (root / "__MACOSX").mkdir()
            (root / "__MACOSX" / "SC.xml").write_text("")
            self.assertEqual(run.case_files(root, root), {"EQ": root / "EMIDS" / "EQ.xml"})
            (root / "eq.xml").write_text("")
            with self.assertRaises(SystemExit):
                run.case_files(root, root)


class AssessmentTest(unittest.TestCase):
    def test_measurement_uses_official_shape_and_file_hash(self):
        from rdflib import Literal, Namespace, URIRef
        from rdflib.namespace import DCTERMS, PROV, SH, XSD
        dqv = Namespace("http://www.w3.org/ns/dqv#")
        shape = "http://ofgem.gov.uk/ns/CIM/LTDS/Equipment/Complex/Manual/Constraints#Switch.aggregate-trueRequired"
        result = dict(profile="EQ", file="EQ.xml", sha256="ab" * 32,
                      declared_profile=run.PROFILES["EQ"]["iri"],
                      shapes=("x/LTDS_Complete_EQ_SHACL_v8.ttl", "cd" * 32), fixed=True,
                      rows=[dict(severity="Violation", shape=shape, results=2971, objects=2971)])
        graph = run.assessment_graph("case.zip", "ef" * 32, [result], [], "Apache Jena version 6.3.0",
                                     "2026-12-01T00:00:00+00:00", "2026-12-01T00:01:00+00:00", "abc1234")
        measurement = next(graph.subjects(dqv.isMeasurementOf, URIRef(shape)))
        self.assertEqual(graph.value(measurement, dqv.value), Literal(2971, datatype=XSD.integer))
        self.assertEqual(graph.value(measurement, dqv.computedOn), URIRef("urn:sha256:" + "ab" * 32))
        self.assertEqual(graph.value(measurement, SH.resultSeverity), SH.Violation)
        activity = graph.value(measurement, PROV.wasGeneratedBy)
        self.assertIn((activity, PROV.used, URIRef("urn:sha256:" + "ef" * 32)), graph)
        entity = URIRef("urn:sha256:" + "ab" * 32)
        pub = Namespace("https://busbar.example/publishing#")
        profile = URIRef(result["declared_profile"])
        self.assertIn((entity, pub.declaredProfile, profile), graph)
        self.assertNotIn((entity, DCTERMS.conformsTo, profile), graph)
        spdx = Namespace("http://spdx.org/rdf/terms#")
        checksum = graph.value(entity, spdx.checksum)
        self.assertEqual(graph.value(checksum, spdx.algorithm), spdx.checksumAlgorithm_sha256)
        self.assertEqual(graph.value(checksum, spdx.checksumValue), Literal("ab" * 32))
        passed = dict(result, rows=[dict(result["rows"][0], severity="Warning")])
        graph = run.assessment_graph("case.zip", "ef" * 32, [passed], [], "Jena",
                                     "2026-12-01T00:00:00Z", "2026-12-01T00:01:00Z")
        self.assertIn((entity, pub.declaredProfile, profile), graph)
        self.assertIn((entity, DCTERMS.conformsTo, profile), graph)


    def result(self, **rows):
        shape = "http://ofgem.gov.uk/ns/CIM/LTDS/Equipment/Complex/Manual/Constraints#Switch.aggregate-trueRequired"
        return dict(profile="EQ", file="EQ.xml", sha256="ab" * 32, declared_profile=run.PROFILES["EQ"]["iri"],
                    shapes=("x/LTDS_Complete_EQ_SHACL_v8.ttl", "cd" * 32), fixed=False,
                    rows=rows.get("rows", [dict(severity="Violation", shape=shape, results=1, objects=1)]))

    def test_a_case_folder_has_no_case_entity(self):
        from rdflib import URIRef
        from rdflib.namespace import DCTERMS, PROV
        graph = run.assessment_graph("case", None, [self.result()], [], "Jena",
                                     "2026-12-01T00:00:00Z", "2026-12-01T00:01:00Z")
        eq = URIRef("urn:sha256:" + "ab" * 32)
        self.assertIn((None, PROV.used, eq), graph)
        self.assertIsNone(graph.value(eq, DCTERMS.isPartOf))

    def test_shapes_sharing_a_local_name_fail_loudly(self):
        rows = [dict(severity="Violation", shape=f"http://example.org/{ns}#Same", results=1, objects=1)
                for ns in ("a", "b")]
        with self.assertRaises(SystemExit):
            run.assessment_graph("case.zip", "ef" * 32, [self.result(rows=rows)], [], "Jena",
                                 "2026-12-01T00:00:00Z", "2026-12-01T00:01:00Z")


if __name__ == "__main__":
    unittest.main()
