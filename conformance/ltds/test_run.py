import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("ltds_run", Path(__file__).with_name("run.py"))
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


class AssessmentTest(unittest.TestCase):
    def test_measurement_uses_official_shape_and_file_hash(self):
        from rdflib import Literal, Namespace, URIRef
        from rdflib.namespace import PROV, SH, XSD
        dqv = Namespace("http://www.w3.org/ns/dqv#")
        shape = "http://ofgem.gov.uk/ns/CIM/LTDS/Equipment/Complex/Manual/Constraints#Switch.aggregate-trueRequired"
        result = dict(profile="EQ", file="EQ.xml", sha256="ab" * 32,
                      conforms_to="http://ofgem.gov.uk/ns/CIM/LTDS/Equipment/8.0",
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


if __name__ == "__main__":
    unittest.main()
