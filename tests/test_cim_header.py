from io import BytesIO
import unittest

from busbar.cim_header import declared_profiles

EQ = "http://ofgem.gov.uk/ns/CIM/LTDS/Equipment/8.0"


def cim(header, payload=""):
    return BytesIO(f'''<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
      xmlns:md="http://iec.ch/TC57/61970-552/ModelDescription/1#">{header}{payload}</rdf:RDF>'''.encode())


class DeclaredProfilesTest(unittest.TestCase):
    def test_reads_profile_as_text_or_resource(self):
        for markup in (f"<md:Model.profile>{EQ}</md:Model.profile>",
                       f'<md:Model.profile rdf:resource="{EQ}"/>'):
            self.assertEqual(declared_profiles(cim(f"<md:FullModel>{markup}</md:FullModel>")), [EQ])

    def test_returns_every_declared_profile_sorted(self):
        header = ("<md:FullModel><md:Model.profile>https://example.org/b</md:Model.profile>"
                  f"<md:Model.profile>{EQ}</md:Model.profile></md:FullModel>")
        self.assertEqual(declared_profiles(cim(header)), [EQ, "https://example.org/b"])

    def test_rejects_missing_invalid_or_misplaced_headers(self):
        for source in (
            cim("<md:FullModel/>"),
            cim("<md:FullModel><md:Model.profile>not-an-iri</md:Model.profile></md:FullModel>"),
            cim("<other/>", f"<md:FullModel><md:Model.profile>{EQ}</md:Model.profile></md:FullModel>"),
            BytesIO(b"<rdf:RDF"),
            BytesIO(b'<!DOCTYPE r [<!ENTITY e "x">]><r>&e;</r>'),
        ):
            with self.assertRaises(ValueError):
                declared_profiles(source)


if __name__ == "__main__":
    unittest.main()
