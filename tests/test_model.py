"""The model's acceptance tests: docs/model.md as checks.

Each question in model/questions/ is a SPARQL query. Each data folder holds the
expected answers for its own data in expected/<question>.csv. Each rule in
model/rules/ returns violations and must return none.

Runs on model/sample/, and on model/data/ (the real graph built by
model/build.py) when it has been built.
"""
import csv
import json
import os
import re
import unittest
from datetime import datetime
from pathlib import Path

from rdflib import Dataset, Literal, URIRef

MODEL = Path(__file__).resolve().parent.parent / "model"
DATA = Path(os.environ["BUSBAR_MODEL_DATA"]) if "BUSBAR_MODEL_DATA" in os.environ else None
SHORT = {
    "https://busbar.example/id/": "",
    "https://busbar.example/def#": "def:",
    "http://iec.ch/TC57/CIM100#": "cim:",
    "http://ofgem.gov.uk/ns/CIM/LTDS/Extensions#": "gb:",
}


def load(folder, include_private):
    graph = Dataset(default_union=True)
    graph.parse(MODEL / "def.ttl")
    for path in sorted(folder.rglob("*")):
        if path.suffix not in (".ttl", ".trig"):
            continue
        if "private" in path.relative_to(folder).parts and not include_private:
            continue
        graph.parse(path)
    return graph


def show(value):
    if value is None:
        return ""
    if isinstance(value, URIRef):
        text = str(value)
        for long, short in SHORT.items():
            if text.startswith(long):
                return short + text[len(long):]
        return text
    if isinstance(value, Literal):
        return str(value).lower() if isinstance(value.toPython(), bool) else str(value)
    return str(value)


def answer(graph, query_path):
    result = graph.query(query_path.read_text())
    return [[show(row[v]) for v in result.vars] for row in result]


class ModelChecks:
    """The questions return the expected answers, and every rule returns no violations."""

    folder = None

    @classmethod
    def setUpClass(cls):
        if not (cls.folder / "expected").is_dir():
            raise unittest.SkipTest(f"{cls.folder} has not been built")
        cls.public = load(cls.folder, include_private=False)
        # private/ is git-ignored: without it only the answers about what we hold are skipped.
        cls.full = load(cls.folder, include_private=True) if (cls.folder / "private").is_dir() else None

    def test_questions(self):
        for query in sorted((MODEL / "questions").glob("*.rq")):
            with self.subTest(query.stem):
                if self.full is None and "def:verifiedAt" in query.read_text():
                    self.skipTest(f"{self.folder}/private is not here (git-ignored): {query.stem} needs it")
                with (self.folder / "expected" / f"{query.stem}.csv").open(newline="") as f:
                    expected = list(csv.reader(f))[1:]
                self.assertEqual(sorted(answer(self.full or self.public, query)), sorted(expected))

    def test_q2_week_is_within_the_stored_observations(self):
        report = self.folder / "build-report.json"
        if not report.is_file():
            self.skipTest("no build report: observations were not cut by a build")
        since = json.loads(report.read_text()).get("observations since")
        query = (MODEL / "questions" / "q2-catalogue-changes-this-week.rq").read_text()
        week = re.search(r'FILTER \(\?t < "([^"]+)"', query)[1]
        self.assertIsNotNone(since, "build-report.json does not say from when observations were kept")
        self.assertGreaterEqual(datetime.fromisoformat(week), datetime.fromisoformat(since),
                                "Q2's week starts before the observations the build kept")

    def test_rules(self):
        for query in sorted((MODEL / "rules").glob("*.rq")):
            with self.subTest(query.stem):
                graph = self.public if query.stem.startswith("public-") or self.full is None else self.full
                self.assertEqual(answer(graph, query), [])


class Sample(ModelChecks, unittest.TestCase):
    folder = DATA or MODEL / "sample"


class RealData(ModelChecks, unittest.TestCase):
    folder = MODEL / "data"


if __name__ == "__main__":
    unittest.main()
