"""Catalogue IRIs recorded under a former base still name today's catalogues."""
import unittest

from busbar.identifiers import current, path_of

ID = "https://busbar.example/id/"


class IdentifierTests(unittest.TestCase):
    CASES = [
        # (as recorded,                                   as named today)
        (ID + "grid/uk/dno/enwl/catalogue",               ID + "uk/dno/enwl/catalogue"),
        (ID + "grid/uk/dno/ukpn/catalogue/captures/dcat", ID + "uk/dno/ukpn/catalogue/captures/dcat"),
        (ID + "uk/dno/enwl/catalogue",                    ID + "uk/dno/enwl/catalogue"),
        ("https://source.example/catalog",                "https://source.example/catalog"),
    ]

    def test_former_bases_map_to_the_current_one(self):
        for recorded, today in self.CASES:
            with self.subTest(recorded):
                self.assertEqual(current(recorded), today)

    def test_paths_are_the_same_under_either_base(self):
        self.assertEqual(path_of(ID + "grid/uk/dno/npg/catalogue"), "uk/dno/npg/catalogue")
        self.assertEqual(path_of(ID + "uk/dno/npg/catalogue"), "uk/dno/npg/catalogue")

    def test_a_foreign_iri_has_no_path(self):
        with self.assertRaises(ValueError):
            path_of("https://source.example/catalog")


if __name__ == "__main__":
    unittest.main()
