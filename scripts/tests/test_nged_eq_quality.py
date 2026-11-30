import unittest

from rdflib import Graph

from scripts.nged_eq_quality import assess, colour


class EQPilotTest(unittest.TestCase):
    def test_missing_relationship_is_distinct_from_missing_target(self):
        graph = Graph().parse(data="""
            @prefix cim: <http://iec.ch/TC57/CIM100#> .
            @prefix ex: <https://example.org/> .
            ex:t1 a cim:Terminal ; cim:Terminal.ConductingEquipment ex:equipment .
            ex:t2 a cim:Terminal ;
                cim:Terminal.ConductingEquipment ex:missing ;
                cim:Terminal.ConnectivityNode ex:node .
            ex:equipment a cim:ACLineSegment .
            ex:node a cim:ConnectivityNode .
        """, format="turtle")
        metrics = {metric["id"]: metric for metric in assess(graph)}
        for key, counts in {"terminal-equipment": (2, 2), "terminal-node": (1, 2),
                            "local-equipment-target": (1, 2)}.items():
            self.assertEqual((metrics[key]["passed"], metrics[key]["total"]), counts)
        self.assertIsNone(metrics["local-equipment-target"]["colour"])

    def test_zero_length_is_an_operational_warning_not_a_shacl_result(self):
        graph = Graph().parse(data="""
            @prefix cim: <http://iec.ch/TC57/CIM100#> .
            @prefix ex: <https://example.org/> .
            ex:line a cim:ACLineSegment ; cim:Conductor.length "0.0" .
        """, format="turtle")
        metrics = {metric["id"]: metric for metric in assess(graph)}
        check = metrics["positive-line-length"]
        self.assertEqual((check["passed"], check["total"], check["colour"]), (0, 1, "red"))
        self.assertIsNone(metrics["official-shacl"]["colour"])

    def test_thresholds_and_empty_population(self):
        self.assertEqual([colour(n, 100) for n in (99, 98, 90, 89)],
                         ["green", "amber", "amber", "red"])
        self.assertEqual(colour(0, 0), "not-assessed")
