from contextlib import redirect_stdout
from datetime import date, datetime
from io import BytesIO, StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from openpyxl import Workbook
from rdflib import Graph, URIRef

from busbar.check_edition import main
from busbar.check_worksheet import check_workbook, load_worksheet_schema

SCHEMA = URIRef("https://example.org/worksheet/v1")
FIELDS = ("Export capacity", "Identifier", "Last updated", "Commissioned")
DATE = datetime(2026, 10, 20, 13, 15)
RULES = '''
@prefix pub: <https://busbar.example/publishing#> .
@prefix csvw: <http://www.w3.org/ns/csvw#> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix ex: <https://example.org/> .

<https://example.org/worksheet/v1> a pub:WorksheetSchema ;
    pub:worksheet "Target" ; pub:headerRow 2 ; csvw:null "Not available" ;
    csvw:column (ex:capacity ex:id ex:updated ex:commissioned) .
ex:capacity csvw:titles "Capacity (MW)", "Export capacity" ; csvw:datatype xsd:decimal ;
    sh:minInclusive 0 .
ex:id csvw:titles "Identifier" ; csvw:required true ; csvw:datatype xsd:string .
ex:updated csvw:titles "Last updated" ; csvw:required true ; csvw:datatype xsd:dateTime .
ex:commissioned csvw:titles "Commissioned" ; csvw:datatype xsd:date .
ex:csv a csvw:Schema .
'''


def workbook_bytes(headers, records, name="Target"):
    book = Workbook()
    book.active.title = "Ignored"
    book.active.append(["Other sheets are out of scope"])
    sheet = book.create_sheet(name)
    sheet.append(["Heading group"])
    sheet.append(headers)
    for values in records:
        sheet.append(values)
    with BytesIO() as stream:
        book.save(stream)
        return stream.getvalue()


class WorksheetCheckTests(unittest.TestCase):
    def setUp(self):
        self.graph = Graph().parse(data=RULES, format="turtle")
        self.schema = load_worksheet_schema(self.graph, SCHEMA)

    def check(self, records, headers=FIELDS):
        return check_workbook(self.schema, workbook_bytes(headers, records))

    def test_configured_sheet_header_aliases_order_and_native_values(self):
        report = self.check([
            ("001", DATE, 5.25, date(2026, 1, 23), "ignored"),
            (None, None, None, None, None),
            ("002", DATE, " Not   Available ", None, None),
        ], (" Identifier ", "Last updated", "EXPORT CAPACITY", "Commissioned", "Extra"))
        self.assertTrue(report["conforms"], report)
        self.assertEqual(report["rows"], 2)
        self.assertEqual(report["worksheet"], "Target")
        self.assertEqual(report["header_row"], 2)

    def test_type_errors_formulas_errors_nulls_and_ranges_are_reported_without_samples(self):
        report = self.check([
            ("12.5", 1, "2026-10-20", DATE),
            (True, "Not available", DATE, None),
            ("=1+2", "#DIV/0!", DATE, None),
            (-3, "legitimate text", DATE, None),
            (None, None, None, None),
        ])
        self.assertFalse(report["conforms"])
        self.assertEqual(report["rows"], 4)
        self.assertEqual(report["columns"], {
            "capacity": {"not a numeric cell": 2, "formula cell": 1, "below 0": 1},
            "id": {"not a text cell": 1, "missing": 1, "Excel error cell": 1},
            "updated": {"not a date-time cell": 1},
            "commissioned": {"not a date cell": 1},
        })
        self.assertNotIn("12.5", json.dumps(report))
        self.assertNotIn("#DIV/0!", json.dumps(report))

    def test_missing_and_duplicate_headers_do_not_validate(self):
        report = self.check([], ("Export capacity", "Capacity (MW)", "Last updated", "Commissioned"))
        self.assertFalse(report["conforms"])
        self.assertEqual(report["header"], [
            {"column": "capacity", "found": "several times"}, {"column": "id", "found": "missing"},
        ])

    def test_missing_sheet_no_rows_and_invalid_workbook_are_distinct_failures(self):
        for content, message in (
            (workbook_bytes(FIELDS, [], name="Wrong"), "Configured worksheet is missing"),
            (workbook_bytes(FIELDS, []), "No data rows found"),
            (b"not xlsx", "Cannot read the XLSX workbook"),
        ):
            with self.subTest(message=message):
                report = check_workbook(self.schema, content)
                self.assertFalse(report["conforms"])
                self.assertEqual(report["error"], message)

    def test_cli_dispatches_xlsx_and_uses_only_the_worksheet_schema(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "sample.XLSX"
            file.write_bytes(workbook_bytes(FIELDS, [(5, "id", DATE, None)]))
            with patch("busbar.check_edition.load_declarations", return_value=(self.graph, {})), \
                    redirect_stdout(StringIO()) as output:
                self.assertEqual(main([str(file)]), 0)
            self.assertEqual(json.loads(output.getvalue())["schema"], str(SCHEMA))
