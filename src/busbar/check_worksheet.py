"""Check a single XLSX worksheet without coercing cell types or changing the file."""
from collections import Counter
from datetime import date, datetime, time
from io import BytesIO
import math
from warnings import catch_warnings, filterwarnings
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException
from rdflib import RDF

from .capture_catalogue import PUB
from .check_edition import constraint_problem, load_column_rules, locate_columns, normalise


def load_worksheet_schema(graph, schema):
    if (schema, RDF.type, PUB.WorksheetSchema) not in graph:
        raise ValueError(f"No worksheet schema declared as {schema}")
    columns = load_column_rules(graph, schema, native=True)
    sheet = graph.value(schema, PUB.worksheet)
    header = graph.value(schema, PUB.headerRow)
    if not sheet or header is None or int(header) < 1 or not columns["columns"]:
        raise ValueError(f"Worksheet schema {schema} needs a sheet, header row and columns")
    return {**columns, "worksheet": str(sheet), "header_row": int(header)}


def is_blank(value):
    return value is None or (isinstance(value, str) and not value.strip())


def cell_problem(column, cell, nulls):
    value = cell.value
    if cell.data_type == "f":
        return "formula cell"
    if cell.data_type == "e":
        return "Excel error cell"
    if is_blank(value) or (isinstance(value, str) and normalise(value) in nulls):
        return "missing" if column["required"] else None
    base = column["base"]
    if base == "integer" and type(value) is not int:
        return "not an integer cell"
    if base == "decimal" and not (type(value) is int or (type(value) is float and math.isfinite(value))):
        return "not a numeric cell"
    if base == "string" and not isinstance(value, str):
        return "not a text cell"
    if base == "datetime" and not isinstance(value, datetime):
        return "not a date-time cell"
    if base == "date":
        # openpyxl can return a date-only Excel serial as midnight datetime.
        if isinstance(value, datetime) and value.time() == time():
            value = value.date()
        if type(value) is not date:
            return "not a date cell"
    return constraint_problem(column, value.isoformat() if isinstance(value, date) else str(value))


def check_sheet(schema, sheet, report):
    header_row = schema["header_row"]
    # Publisher sheets can declare a formatted dimension thousands of columns
    # wide. Use the actual header and stream only that width for data rows.
    sheet.reset_dimensions()
    header = next(sheet.iter_rows(min_row=header_row, max_row=header_row, values_only=True), ())
    width = max((i + 1 for i, value in enumerate(header) if not is_blank(value)), default=0)
    positions, problems = locate_columns(schema, [value if isinstance(value, str) else "" for value in header[:width]])
    report["header"] = problems
    if problems:
        return report
    counts = {column["name"]: Counter() for column in schema["columns"]}
    report["rows"] = 0
    for row in sheet.iter_rows(min_row=header_row + 1, max_col=width):
        if all(is_blank(cell.value) for cell in row):
            continue
        report["rows"] += 1
        for position, column in zip(positions, schema["columns"]):
            if problem := cell_problem(column, row[position], schema["nulls"]):
                counts[column["name"]][problem] += 1
    report["columns"] = {name: dict(issues) for name, issues in counts.items() if issues}
    if not report["rows"]:
        report["error"] = "No data rows found"
    report["conforms"] = bool(report["rows"]) and not report["columns"]
    return report


def check_workbook(schema, content):
    sheet_name = schema["worksheet"]
    report = {"schema": schema["schema"], "worksheet": sheet_name,
              "header_row": schema["header_row"], "conforms": False}
    try:
        with BytesIO(content) as stream, catch_warnings():
            # We don't read or apply Excel's Data Validation extension, and
            # never save the workbook. Keep reports about the declared rules.
            filterwarnings("ignore", message="Data Validation extension is not supported.*", category=UserWarning)
            book = load_workbook(stream, read_only=True, data_only=False, keep_links=False)
            try:
                sheet = next((sheet for sheet in book.worksheets if sheet.title == sheet_name), None)
                if sheet is None:
                    return {**report, "error": "Configured worksheet is missing"}
                return check_sheet(schema, sheet, report)
            finally:
                book.close()
    except (BadZipFile, InvalidFileException, KeyError, ParseError, ValueError):
        # Do not include parser exceptions that may contain workbook cell text.
        return {**report, "error": "Cannot read the XLSX workbook"}
