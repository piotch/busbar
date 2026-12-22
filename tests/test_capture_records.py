"""model/build.py reads catalogue captures from the bucket: a record outside Busbar's IRIs is skipped, not fatal."""
import io
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "model"))
import build  # noqa: E402

from busbar import identifiers  # noqa: E402


class StubBucket:
    def __init__(self, records):
        self.objects = {f"catalogue-history/observations/{i}.json": r for i, r in enumerate(records)}

    def get_paginator(self, _name):
        objects = self.objects

        class Paginator:
            def paginate(self, **_):
                return [{"Contents": [{"Key": k} for k in objects]}]

        return Paginator()

    def get_object(self, Bucket, Key):
        return {"Body": io.BytesIO(json.dumps(self.objects[Key]).encode())}


class CaptureRecordsTest(unittest.TestCase):
    def test_a_record_outside_busbar_iris_is_skipped_with_a_warning(self):
        busbar = identifiers.ID + "uk/dno/enwl/catalogue"
        bucket = StubBucket([
            {"status": "success", "catalog": busbar, "observed_at": "2026-12-22T00:00:00+00:00"},
            {"status": "success", "catalog": "https://source.example/catalog", "observed_at": "2026-12-22T00:00:00+00:00"},
        ])
        build.warnings.clear()

        records = build.capture_records(bucket, "bucket")

        self.assertEqual(list(records), ["uk/dno/enwl/catalogue"])
        self.assertEqual(len(build.warnings), 1)
        self.assertIn("https://source.example/catalog", build.warnings[0])


if __name__ == "__main__":
    unittest.main()
