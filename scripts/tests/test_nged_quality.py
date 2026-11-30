import unittest

from scripts.nged_quality import CAPACITY, FIELDS, assess, colour


class NGEDQualityTest(unittest.TestCase):
    def test_distinguishes_missing_invalid_and_negative_capacity(self):
        data = [
            ["connected", "4", "", "01/02/2026", ""],
            ["connected", "", "", "", ""],
            ["connected", "nan", "", "", ""],
            ["accepted to connect", "", "-1", "", "01/01/2026 00:00"],
        ]
        metrics = {x["id"]: x for x in assess(FIELDS, data)}
        for name, expected in {
            "capacity-present": (3, 4),
            "capacity-number": (2, 3),
            "capacity-admissible": (1, 2),
            "date-order": (0, 0),
        }.items():
            self.assertEqual((metrics[name]["passed"], metrics[name]["total"]), expected)
        self.assertEqual(metrics["date-order"]["colour"], "not-assessed")

    def test_thresholds_and_empty_population(self):
        self.assertEqual([colour(n, 100) for n in (99, 98, 90, 89)],
                         ["green", "amber", "amber", "red"])
        self.assertEqual(colour(0, 0), "not-assessed")

    def test_missing_column_is_reported_as_contract_failure(self):
        fields = tuple(field for field in FIELDS if field != CAPACITY["connected"])
        metrics = {x["id"]: x for x in assess(fields, [list(fields)])}
        self.assertEqual(metrics["schema"]["colour"], "red")
        self.assertEqual(metrics["capacity-present"]["colour"], "not-assessed")
