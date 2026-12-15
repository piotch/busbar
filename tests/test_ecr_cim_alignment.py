from pathlib import Path
import unittest

from pyshacl import validate
from rdflib import BNode, Graph, Literal, Namespace, RDF, RDFS
from rdflib.namespace import OWL, SH, SKOS

from busbar.resources import load_graph, load_ontology

BUSBAR = Namespace("https://busbar.example/ns#")
GRID = Namespace("https://busbar.example/grid#")
CIM = Namespace("http://iec.ch/TC57/CIM100#")
DM = Namespace("http://iec.ch/TC57/61970-552/DifferenceModel/1#")
MD = Namespace("http://iec.ch/TC57/61970-552/ModelDescription/1#")
LT = Namespace("http://ofgem.gov.uk/ns/CIM/LTDS/Extensions#")
EX = Namespace("https://example.org/ecr-cim/")
ROOT = Path(__file__).resolve().parents[1]


class ECRCIMAlignmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ontology = load_ontology()
        cls.concepts = load_graph("vocabulary/grid-concepts.ttl")
        cls.shapes = load_graph("shapes/ecr-cim.ttl")

    def setUp(self):
        self.example = Graph().parse(ROOT / "docs/examples/ecr-cim.ttl", format="turtle")

    def assert_conforms(self):
        conforms, _, text = validate(self.example, shacl_graph=self.shapes, inference="none")
        self.assertTrue(conforms, text)

    def assert_invalid_link(self, predicate):
        conforms, report, text = validate(self.example, shacl_graph=self.shapes, inference="none")
        self.assertFalse(conforms, text)
        self.assertEqual(set(report.objects(None, SH.resultPath)), {predicate}, text)

    def test_relationships_keep_nodes_projects_and_model_headers_distinct(self):
        for prop, domain, range_ in (
            (BUSBAR.plannedConnectionNode, BUSBAR.DistributionProject, CIM.ConnectivityNode),
            (BUSBAR.dependsOnDevelopmentProject, BUSBAR.DistributionProject, BUSBAR.NetworkDevelopmentProject),
            (BUSBAR.representedByDifferenceModel, BUSBAR.NetworkDevelopmentProject, DM.DifferenceModel),
        ):
            with self.subTest(prop=prop):
                self.assertIn((prop, RDF.type, OWL.ObjectProperty), self.ontology)
                self.assertEqual(set(self.ontology.objects(prop, RDFS.domain)), {domain})
                self.assertEqual(set(self.ontology.objects(prop, RDFS.range)), {range_})
                for relation in (OWL.equivalentProperty, RDFS.subPropertyOf):
                    self.assertNotIn((prop, relation, MD["Model.DependentOn"]), self.ontology)
        self.assertNotIn((BUSBAR.Node, OWL.equivalentClass, CIM.ConnectivityNode), self.ontology)

    def test_substation_typing_guidance_is_not_equivalence(self):
        self.assertIn((GRID.Substation, RDFS.seeAlso, CIM.Substation), self.concepts)
        self.assertIn((GRID.GridSupplyPoint, RDFS.seeAlso, LT.GridSupplyPoint), self.concepts)
        for role in (GRID.GridSupplyPoint, GRID.BulkSupplyPoint, GRID.PrimarySubstation):
            self.assertIn((role, RDF.type, SKOS.Concept), self.concepts)
            self.assertIn((role, RDFS.seeAlso, CIM["PowerSystemResource.PSRType"]), self.concepts)
        for predicate in (SKOS.mappingRelation, SKOS.exactMatch, SKOS.closeMatch,
                          SKOS.broadMatch, SKOS.narrowMatch, SKOS.relatedMatch, OWL.sameAs):
            self.assertNotIn((None, predicate, None), self.concepts)

    def test_example_conforms_with_multiple_models_or_no_links(self):
        self.assert_conforms()
        self.assertEqual(set(self.example.objects(EX.reinforcement1, BUSBAR.representedByDifferenceModel)),
                         {EX.changeEQ, EX.changeSC})
        self.assertIn((EX.connection2, BUSBAR.dependsOnDevelopmentProject, EX.reinforcement2), self.example)
        self.assertNotIn((EX.reinforcement2, BUSBAR.representedByDifferenceModel, None), self.example)
        self.assertEqual(set(self.example.predicate_objects(EX.connection3)),
                         {(RDF.type, BUSBAR.DistributionProject)})

    def test_planned_node_rejects_a_literal_or_a_substation(self):
        for value in (Literal("unscoped-mRID"), EX.substation):
            with self.subTest(value=value):
                self.example.add((EX.substation, RDF.type, CIM.Substation))
                self.example.set((EX.connection1, BUSBAR.plannedConnectionNode, value))
                self.assert_invalid_link(BUSBAR.plannedConnectionNode)

    def test_unidentified_node_and_model_header_are_not_dependency_targets(self):
        node = BNode()
        self.example.add((node, RDF.type, CIM.ConnectivityNode))
        self.example.set((EX.connection1, BUSBAR.plannedConnectionNode, node))
        self.assert_invalid_link(BUSBAR.plannedConnectionNode)
        self.example.remove((EX.connection1, BUSBAR.plannedConnectionNode, None))
        self.example.set((EX.connection1, BUSBAR.dependsOnDevelopmentProject, EX.changeEQ))
        self.assert_invalid_link(BUSBAR.dependsOnDevelopmentProject)

    def test_a_future_year_full_model_is_not_a_difference_model(self):
        self.example.add((EX.futureYear, RDF.type, MD.FullModel))
        self.example.add((EX.reinforcement2, BUSBAR.representedByDifferenceModel, EX.futureYear))
        self.assert_invalid_link(BUSBAR.representedByDifferenceModel)
