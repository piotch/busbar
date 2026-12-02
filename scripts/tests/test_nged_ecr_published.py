import unittest

from scripts.nged_ecr_published import assess_values, parse_date, parse_number


class PublishedECRTest(unittest.TestCase):
    def test_numeric_checks_distinguish_absence_and_bad_format(self):
        result = assess_values([(2, "data not available"), (3, "1.25"), (4, "NaN"),
                                (5, "12 MW"), (6, "")], parse_number)
        self.assertEqual((result["passed"], result["total"], result["missing"]), (1, 3, 2))
        self.assertEqual(result["examples"], [(4, "NaN"), (5, "12 MW")])

    def test_date_checks_accept_reported_date_with_time(self):
        result = assess_values([(2, "18/11/2011 00:00"), (3, "30/11/2026"), (4, "31/11/2026")],
                               parse_date)
        self.assertEqual((result["passed"], result["total"]), (2, 3))
        self.assertEqual(result["examples"], [(4, "31/11/2026")])
