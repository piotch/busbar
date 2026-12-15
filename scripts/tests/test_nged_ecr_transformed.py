import unittest
from datetime import date

from scripts.nged_ecr_transformed import conversion_outcomes


class TransformedECRTest(unittest.TestCase):
    def test_conversion_distinguishes_retained_lost_changed_and_absent_values(self):
        result = conversion_outcomes(
            ["18/11/2011 00:00", "01/12/2026", "02/12/2026", ""],
            [None, date(2026, 12, 1), date(2026, 12, 3), None],
            "date",
        )
        self.assertEqual(result["counts"], {"lost": 1, "retained": 1, "changed": 1, "absent": 1})
        self.assertEqual(result["examples"][0], (2, "18/11/2011 00:00", "null"))
