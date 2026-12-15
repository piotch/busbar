"""Render source checks for the pinned August 2026 NGED ECR release."""
import argparse
import csv
import hashlib
import io
import math
import re
from collections import Counter
from datetime import datetime
from html import escape
from pathlib import Path

DIGEST = "d2b5606f15eb968f3f6cf2160338010bf0a038eac0820e8050cc7022c022e10a"
MISSING = {"", "-", "data not available", "data not applicable", "--redacted--"}
STATUSES = {
    "connected": "already_connected_registered_capacity(mw)",
    "accepted to connect": "accepted_to_connect_registered_capacity(mw)",
}
CAPACITIES = {
    "registered-connected": ("Registered capacity, connected (MW)", STATUSES["connected"]),
    "registered-accepted": ("Registered capacity, accepted (MW)", STATUSES["accepted to connect"]),
    "export-connected": ("Maximum export, connected (MVA)", "connected_maximum_export_capacity(mva)"),
    "export-change": ("Change in maximum export, accepted (MVA)", "accepted_change_to_maximum_export_capacity(mva)"),
    "import-change": ("Change in maximum import, accepted (MVA)", "accepted_change_to_maximum_import_capacity(mva)"),
}
PROJECT_LABELS = {
    "customer_name": "Customer name",
    "customer_site": "Site name",
    "postcode": "Postcode",
}
OTHER_NUMBERS = {
    "voltage": ("Connection voltage (kV)", "point_of_connection(poc)_voltage(kv)"),
    "latitude": ("Latitude", "lat"),
    "longitude": ("Longitude", "lon"),
}
DATES = {"accepted-date": ("Acceptance date", "date_accepted"),
         "connected-date": ("Connection date", "date_connected")}
HEADERS = set((
    "customer_name", "customer_site", "address_line_1", "address_line_2", "county",
    "postcode", "Town/City", "grid_supply_point", "bulk_supply_point", "primary",
    "energy_source_1", "connection_status", "licence_area",
)) | {field for _, field in (CAPACITIES | OTHER_NUMBERS | DATES).values()}
GRADE = {
    "pass": ("green", "Passed"),
    "info": ("blue", "Information"),
    "warning": ("amber", "Warning"),
    "violation": ("red", "Violation"),
    "unassessed": ("neutral", "Not assessed"),
}
NUMBER_RULE = "Accept a decimal point and optional sign or exponent. Currency, units, grouping separators and non-finite values are excluded."
DATE_RULE = "Accept DD/MM/YYYY or DD/MM/YYYY HH:MM with a valid calendar date and time."
SOURCE_FORMAT = "NGED catalogue resource, declared as CSV."
SCHEMA = "Integration contract: the NGEDEcr input schema at revision 6c27fee."
BUSINESS = "Busbar pilot rule for an initial review of the published register."


def supplied(value):
    return value.strip().casefold() not in MISSING


def parse_number(value):
    return bool(re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", value)) and math.isfinite(float(value))


def parse_date(value):
    for pattern in ("%d/%m/%Y", "%d/%m/%Y %H:%M"):
        try:
            datetime.strptime(value, pattern)
        except ValueError:
            continue
        return True
    return False


def assess_values(values, predicate):
    result = dict(passed=0, total=0, missing=0, examples=[])
    for line, value in values:
        if not supplied(value):
            result["missing"] += 1
            continue
        result["total"] += 1
        if predicate(value.strip()):
            result["passed"] += 1
        elif len(result["examples"]) < 5:
            result["examples"].append((line, value))
    return result


def display_assertion(key, label, status, rule, source, result, examples=()):
    color, grade = GRADE[status]
    identifier = f"nged-ecr-source-{key}"
    items = "".join(f"<li>CSV record {line:,}, including header · <code>{escape(value or '(blank)')}</code></li>"
                    for line, value in examples)
    evidence = f"<ul>{items}</ul>" if items else ""
    return (
        f'<details class="assertion" id="{identifier}" data-status="{status}">\n'
        f'<summary><span class="status {color}">{grade}</span> {escape(label)}</summary>\n'
        f'<p><strong>ID</strong> <code>{identifier}</code></p>\n'
        f'<p><strong>Rule</strong> {escape(rule)}</p>\n'
        f'<p><strong>Basis</strong> {escape(source)}</p>\n'
        f'<p><strong>Result</strong> {escape(result)}</p>\n{evidence}</details>'
    )


def group(label, hint, assertions):
    return (f'<details class="object">\n<summary><strong>{escape(label)}</strong>'
            f'<span>{escape(hint)}</span></summary>\n' + "\n".join(assertions) + "\n</details>")


def run(content):
    reader = csv.reader(io.StringIO(content.decode("utf-8-sig"), newline=""), strict=True)
    headers = next(reader)
    rows = list(enumerate(reader, start=2))
    counts = Counter(headers)
    malformed = [(index, str(len(values))) for index, values in rows if len(values) != len(headers)]
    mismatched = sorted(field for field in HEADERS if counts[field] != 1)
    if malformed or mismatched:
        raise ValueError("Pinned CSV no longer matches the expected record structure and integration columns.")
    records = [(index, dict(zip(headers, row))) for index, row in rows]

    def values(field):
        return ((index, record[field]) for index, record in records)

    def format_check(key, label, field, predicate, rule):
        result = assess_values(values(field), predicate)
        passed, total = result["passed"], result["total"]
        status = "unassessed" if not total else "pass" if passed == total else "warning"
        return display_assertion(
            key, label + (" · supplied values parse as dates" if predicate is parse_date else " · supplied values parse as finite numbers"), status,
            f"Check populated values in {field}. {rule}", f"{SCHEMA} {BUSINESS}",
            f"{passed:,} of {total:,} supplied values are readable. "
            f"{result['missing']:,} records have no supplied value.", result["examples"],
        )

    delivery = group("Delivery format and readability", "The CSV is readable and the expected integration fields are present.", [
        display_assertion("readable", "The entire file parses as CSV", "pass",
                          "Decode as UTF-8 (with or without BOM) and read the complete comma-separated file.",
                          SOURCE_FORMAT, f"{len(records):,} records and {len(headers):,} columns were read."),
        display_assertion("row-width", "Each record has the same number of fields as the header", "pass",
                          "Each data record has as many values as the header has fields.", BUSINESS,
                          f"{len(records):,} of {len(records):,} data records match the header."),
        display_assertion("required-columns", "Each required integration column appears exactly once", "pass",
                          "Each source header used by the NGED input schema is present exactly once.",
                          SCHEMA, f"{len(HEADERS)} of {len(HEADERS)} integration columns appear exactly once."),
    ])
    recognized = [(index, row) for index, row in records if row["connection_status"].strip().casefold() in STATUSES]
    bad_status = [(index, row["connection_status"]) for index, row in records
                  if row["connection_status"].strip().casefold() not in STATUSES]
    identifiers = sum(supplied(row["reference"]) for _, row in records)
    identity = group("Project identification and connection status",
                     f"{identifiers:,} of {len(records):,} records have a usable candidate reference.", [
        display_assertion("connection-status", "Every record has a recognized connection status",
                          "warning" if bad_status else "pass",
                          "After trimming and case normalization, the status is connected or accepted to connect.",
                          "NGED describes the register as connected or accepted-to-connect resources.",
                          f"{len(recognized):,} of {len(records):,} records have a recognized status.", bad_status[:5]),
        display_assertion("project-id-present", "The candidate project reference field is populated",
                          "warning" if identifiers < len(records) else "pass",
                          "Check the availability of values in the candidate reference field "
                          "for project matching.",
                          f"{BUSINESS} This is an availability check for matching, not a publisher requirement.",
                          f"{identifiers:,} of {len(records):,} records have a supplied reference value. "
                          "The field's role as a project identifier is unconfirmed."),
        display_assertion("project-id", "Project tracking across editions has an identifier to use",
                          "warning" if identifiers == 0 else "unassessed",
                          "Tracking a project across editions requires a stable identifier and a "
                          "confirmed project-level matching rule.",
                          "Busbar pilot requirement for tracking changes between register editions.",
                          "This edition supplies no values in the candidate reference field, so it "
                          "cannot support identifier-based matching. Within-edition uniqueness "
                          "and identifier stability across editions have not been verified."
                          if identifiers == 0 else
                          "Confirm the identifier and its granularity, then validate its stability "
                          "against a second edition."),
    ])
    label_checks = []
    for field, label in PROJECT_LABELS.items():
        field_values = [value for _, value in values(field)]
        present = sum(supplied(value) for value in field_values)
        masked = sum(value.strip().casefold() == "--redacted--" for value in field_values)
        label_checks.append(display_assertion(
            f"{field.replace('_', '-')}-coverage", f"{label} coverage in the source", "info",
            f"Count supplied, masked and other unavailable values in {field}.", BUSINESS,
            f"{present:,} supplied · {masked:,} masked · "
            f"{len(records) - present - masked:,} blank or otherwise unavailable.",
        ))
    capacity_checks = [format_check(key, label, field, parse_number, NUMBER_RULE)
                       for key, (label, field) in CAPACITIES.items()]
    for status, field in STATUSES.items():
        applicable = [(index, row[field]) for index, row in recognized
                      if row["connection_status"].strip().casefold() == status]
        missing = [(index, value) for index, value in applicable if not supplied(value)]
        total = len(applicable)
        capacity_checks.append(display_assertion(
            f"capacity-present-{status.replace(' ', '-')}",
            f"Registered capacity is supplied for records marked {status}",
            "unassessed" if not total else "warning" if missing else "pass",
            f"Check presence in {field} for this status only.", BUSINESS,
            f"{total - len(missing):,} of {total:,} applicable records supply the value.", missing[:5],
        ))
    dates = [format_check(key, label, field, parse_date, DATE_RULE) for key, (label, field) in DATES.items()]
    date_example = next((value for _, value in values("date_accepted") if supplied(value)), None)
    if date_example:
        dates[0] = dates[0].replace(
            "</details>", f"<p><strong>Source example</strong> <code>{escape(date_example)}</code></p>\n</details>"
        )
    return "\n".join([
        '<section class="assessment stage" aria-labelledby="published">',
        '<header><h2 id="published">As published</h2><p>We check the files and data supplied by the network operator.</p>'
        f'<p class="stage-count">Source CSV · {len(records):,} records</p></header>',
        delivery, identity,
        group("Customer and site information", "Coverage of names and postcodes, including masked values.", label_checks),
        group("Declared capacities", "Registered capacity coverage and readability by published field.", capacity_checks),
        group("Connection voltage and coordinates", "Readability of the supplied voltage and coordinate values.", [
            format_check(key, label, field, parse_number, NUMBER_RULE)
            for key, (label, field) in OTHER_NUMBERS.items()
        ]),
        group("Acceptance and connection dates", "Date formats in the original delivery.", dates),
        "</section>",
    ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", type=Path)
    args = parser.parse_args()
    content = args.csv_file.read_bytes()
    if hashlib.sha256(content).hexdigest() != DIGEST:
        parser.error("The CSV does not match the pinned NGED release SHA-256.")
    print(run(content))


if __name__ == "__main__":
    main()
