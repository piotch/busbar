"""The native-CIM decision in docs/cim-ltds-alignment.md, as checks.

CIM data keeps native CIM/LTDS terms; busbar: record classes describe table
rows; the two are joined only by evidenced bridge properties, never by
equivalence axioms.
"""
import unittest

from rdflib import Graph, RDF, RDFS, URIRef
from rdflib.namespace import OWL, SKOS

from busbar.resources import load_graph, load_ontology

CIM_NAMESPACES = (
    "http://iec.ch/TC57/CIM100#",
    "http://iec.ch/TC57/CIM100-European#",
    "http://ofgem.gov.uk/ns/CIM/LTDS/",
    "http://iec.ch/TC57/61970-552/",
)
BUSBAR = "https://busbar.example/"
LTDS_PROFILE = "http://ofgem.gov.uk/ns/CIM/LTDS/"
EQUIVALENCE = (OWL.equivalentClass, OWL.equivalentProperty, OWL.sameAs,
               SKOS.exactMatch, SKOS.closeMatch)
TABLE_RECORD_CLASSES = ("Circuit", "Transformer", "Node", "SeasonalRating",
                        "SubstationLoad", "DemandForecast")


def is_cim(term):
    return isinstance(term, URIRef) and str(term).startswith(CIM_NAMESPACES)


class NativeCIMTermsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.declarations = load_graph("vocabulary/cim-ltds-terms.ttl")
        cls.busbar = Graph()
        cls.busbar += load_ontology()
        cls.busbar += load_graph("vocabulary/grid-concepts.ttl")

    def test_no_equivalence_between_busbar_and_cim_terms(self):
        for graph in (self.busbar, self.declarations):
            for predicate in EQUIVALENCE:
                for subject, obj in graph.subject_objects(predicate):
                    pair = (str(subject), str(obj))
                    self.assertFalse(
                        any(p.startswith(BUSBAR) for p in pair) and (is_cim(subject) or is_cim(obj)),
                        f"{subject} {predicate} {obj}")

    def test_declared_cim_terms_are_exactly_those_busbar_refers_to(self):
        declared = {s for s in self.declarations.subjects(RDF.type, None) if is_cim(s)}
        referenced = {o for o in self.busbar.objects() if is_cim(o)}
        self.assertEqual(declared, referenced)

    def test_each_declared_cim_term_names_the_ltds_profile_that_defines_it(self):
        for term in self.declarations.subjects(RDF.type, None):
            profiles = set(self.declarations.objects(term, RDFS.isDefinedBy))
            self.assertTrue(profiles, term)
            self.assertTrue(all(str(p).startswith(LTDS_PROFILE) for p in profiles), term)

    def test_table_record_classes_point_to_the_native_cim_alternative(self):
        for name in TABLE_RECORD_CLASSES:
            term = URIRef(f"{BUSBAR}ns#{name}")
            comment = str(self.busbar.value(term, RDFS.comment))
            self.assertRegex(comment, r"\b(cim|lt):\w", name)

    def test_busbar_node_is_not_labelled_a_connectivity_node(self):
        labels = {str(label).lower() for label in
                  self.busbar.objects(URIRef(f"{BUSBAR}ns#Node"), SKOS.altLabel)}
        self.assertNotIn("connectivity node", labels)


if __name__ == "__main__":
    unittest.main()
