"""Run the pinned NGED ECR through the actual Tour pipeline and render the checks."""
import argparse
import csv
import hashlib
import math
import subprocess
import sys
import warnings
from collections import Counter
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from scripts.nged_ecr_published import (
    CAPACITIES, DATES, DIGEST, OTHER_NUMBERS, PROJECT_LABELS, display_assertion, group, supplied,
)

REVISION = "6c27fee"
KEY = "nationalgrid.co.uk/ecr"
NUMERIC_OUTPUTS = {
    "registered-connected": "registered_capacity_connected",
    "registered-accepted": "registered_capacity_accepted",
    "export-connected": "connected_export",
    "export-change": "accepted_export",
    "import-change": "accepted_import",
    "voltage": "voltage", "latitude": "latitude", "longitude": "longitude",
}


def source_date(value):
    for pattern in ("%d/%m/%Y", "%d/%m/%Y %H:%M"):
        try:
            return datetime.strptime(value, pattern).date()
        except ValueError:
            continue
    return None


def conversion_outcomes(source, output, kind):
    counts = Counter()
    examples = []
    for ordinal, (raw, actual) in enumerate(zip(source, output, strict=True), start=2):
        if not supplied(raw):
            outcome = "absent" if actual is None else "changed"
        elif actual is None:
            outcome = "lost"
        elif kind == "date":
            outcome = "retained" if source_date(raw.strip()) == actual else "changed"
        else:
            try:
                unchanged = math.isclose(float(raw), float(actual), rel_tol=1e-12, abs_tol=0.0)
            except ValueError:
                unchanged = False
            outcome = "retained" if unchanged else "changed"
        counts[outcome] += 1
        if outcome in {"lost", "changed"} and len(examples) < 5:
            examples.append((ordinal, raw, "null" if actual is None else str(actual)))
    return {"counts": dict(counts), "examples": examples}


def assertion(key, *args, **kwargs):
    return display_assertion("converted-" + key, *args, **kwargs).replace(
        "nged-ecr-source-converted-", "nged-ecr-transformed-"
    )


def native_run(tour, source, output):
    import pandas as pd

    sys.path[:0] = [str(tour), str(tour / "workflows/etl")]
    from workflows.etl import intermediate_ecr as pipeline, inventory_client
    from workflows.tests.intermediate import test_ecr

    (output / "intermediate").mkdir(parents=True, exist_ok=True)
    item = {"key": KEY, "current_file": source.name, "schema": "NGEDEcr"}
    stages = {}

    def read(key):
        frame = inventory_client.get_df(key)
        stages["converted"] = frame.copy()
        return frame

    original_filter = pipeline.drop_sub_threshold_nged_projects

    def track_filter(frame):
        capacities = frame[list(pipeline._NGED_REGISTERED_CAPACITY_COLS)].max(axis=1)
        stages["kept"] = ~(capacities < pipeline._NGED_MIN_REGISTERED_CAPACITY_MW)
        return original_filter(frame)

    with (
        patch.object(inventory_client, "_load_items", return_value=[item]),
        patch.object(inventory_client, "_resolve_inventory_file_path", return_value=source),
        patch.object(pipeline, "get_df", side_effect=read),
        patch.object(pipeline, "drop_sub_threshold_nged_projects", side_effect=track_filter),
        patch.object(pipeline, "DATA_PATH", output),
    ):
        pipeline.main("nged")

    parquet = output / "intermediate/nged_ecr.parquet"
    frame = pd.read_parquet(parquet)
    test_results = {}
    for test in (test_ecr.test_ecr_project_id_unique, test_ecr.test_capacity_non_negative,
                 test_ecr.test_location_strings_normalised):
        failure = False
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter("always")
            try:
                test(lambda _: [parquet])
            except AssertionError:
                failure = True
        test_results[test.__name__] = (failure, [
            str(item.message).splitlines()[0] for item in captured if item.category is UserWarning
        ])
    return stages["converted"], stages["kept"], frame, parquet, test_results


def render(source, converted, kept, frame, test_results, parquet):
    import pandas as pd

    with source.open(encoding="utf-8-sig", newline="") as stream:
        raw = list(csv.DictReader(stream, strict=True))
    if len(raw) != len(converted) or int(kept.sum()) != len(frame):
        raise ValueError("The pipeline output cannot be aligned to the source records.")
    basis = "The NGED preparation workflow and its input and output contracts."
    tests_basis = "Validation checks applied to the generated Parquet."
    conversion = []
    lost_acceptance = 0
    for key, (label, field) in (CAPACITIES | OTHER_NUMBERS | DATES).items():
        target = NUMERIC_OUTPUTS.get(key, field)
        values = [None if pd.isna(value) else value for value in converted[target]]
        kind = "date" if key in DATES else "number"
        result = conversion_outcomes([row[field] for row in raw], values, kind)
        counts = result["counts"]
        lost = counts.get("lost", 0)
        changed = counts.get("changed", 0)
        retained = counts.get("retained", 0)
        total = retained + lost + changed
        if key == "accepted-date":
            lost_acceptance = lost
        conversion.append(assertion(
            key, f"{label} · supplied values survive conversion",
            "warning" if lost or changed else "pass" if total else "unassessed",
            f"Compare {field} before filtering with its converted value. "
            + ("Compare the calendar date; the output stores dates without times. Record values lost to null and values changed during conversion." if kind == "date"
               else "Compare numeric values to a relative tolerance of 10⁻¹²."),
            basis,
            f"{retained:,} retained · {lost:,} lost · {changed:,} changed · "
            f"{counts.get('absent', 0):,} already absent in the source.",
            [(ordinal, f"{before} → {after}") for ordinal, before, after in result["examples"]],
        ))

    normalization = []
    for key, source_field, target, label, rule in (
        ("status-standardization", "connection_status", "connection_status",
         "Connection status labels changed during standardization", "Trim and lowercase source status labels."),
        ("licence-mapping", "licence_area", "licence",
         "Licence area labels changed during mapping", "Map recognized licence-area names to short codes."),
    ):
        changed = sum(row[source_field] != actual for row, actual in zip(raw, converted[target], strict=True))
        normalization.append(assertion(
            key, label, "info", rule, basis,
            f"{changed:,} of {len(raw):,} source labels changed representation.",
        ))
    conversion.extend(normalization)

    def measured(key, label, passed, total, rule, severity="warning", evidence=()):
        status = "unassessed" if not total else "pass" if passed == total else severity
        return assertion(key, label, status, rule, tests_basis,
                         f"{passed:,} of {total:,} applicable records meet the rule.", evidence)

    accepted = frame.connection_status.eq("accepted to connect")
    accepted_missing = int((accepted & frame.date_accepted.isna()).sum())
    scope = [
        assertion("capacity-scope", "Records removed by the 1 MW registered-capacity filter", "info",
                  "Exclude records whose highest registered capacity is below 1 MW. "
                  "Keep records with no comparable registered capacity.",
                  basis, f"{len(raw) - len(frame):,} records excluded; {len(frame):,} retained."),
        assertion("acceptance-date-output", "Acceptance dates missing from retained accepted-to-connect records", "info",
                  "Count prepared records marked accepted to connect with no acceptance date.", basis,
                  f"{accepted_missing:,} of {int(accepted.sum()):,} records have no acceptance date."),
    ]
    identifiers = frame.ecr_project_id
    missing_ids = identifiers.isna() | identifiers.astype(str).isin(["", "0"])
    duplicates = identifiers[identifiers.duplicated(keep=False) & identifiers.notna()]
    id_failure, _ = test_results["test_ecr_project_id_unique"]
    if id_failure != bool(missing_ids.any() or not duplicates.empty):
        raise ValueError("The reported identifier checks disagree with the native assertion.")
    identity = [
        measured("identifier-present", "Prepared project identifiers are present",
                 len(frame) - int(missing_ids.sum()), len(frame),
                 "Reject null, empty and zero identifiers.", "violation"),
        measured("identifier-unique", "Prepared project identifiers are unique",
                 len(frame) - len(duplicates), len(frame),
                 "Reject repeated non-null identifiers. Every row carrying a repeated ID is counted.", "violation"),
        assertion("group-counter", "Prepared records with a sequence number", "info",
                  "Assign a running count within source, site, postcode and licence area after sorting.",
                  basis, f"{int(frame['count'].notna().sum()):,} prepared records have a sequence number."),
    ]
    project_labels = []
    retained_source = [row for row, keep in zip(raw, kept, strict=True) if keep]
    for field, label in PROJECT_LABELS.items():
        expected = [row[field].strip().lower() for row in retained_source]
        actual = ["" if pd.isna(value) else str(value).strip().lower() for value in frame[field]]
        supplied_pairs = [(before, after) for before, after in zip(expected, actual, strict=True)
                          if supplied(before)]
        preserved = sum(before == after for before, after in supplied_pairs)
        project_labels.append(measured(
            f"{field.replace('_', '-')}-preservation", f"{label} · supplied values survive normalization on retained records",
            preserved, len(supplied_pairs),
            "Compare supplied values on retained records after trimming and lowercasing.",
        ))
        masked = sum(value == "--redacted--" for value in actual)
        absent = sum(not supplied(value) for value in actual) - masked
        project_labels.append(assertion(
            f"{field.replace('_', '-')}-coverage", f"{label} coverage after preparation", "info",
            "Count masked values separately from blank or otherwise unavailable values.",
            "Busbar coverage check on the prepared Parquet.",
            f"{len(frame) - masked - absent:,} supplied · {masked:,} masked as text · "
            f"{absent:,} blank or otherwise unavailable.",
        ))

    group_keys = ["source", "customer_site", "postcode", "licence"]
    sort_keys = group_keys + ["customer_name", "energy_source", "accepted_export"]
    ordered = frame.sort_values(sort_keys, kind="stable")
    expected = ordered.groupby(group_keys, dropna=False).cumcount().reindex(frame.index)
    ties = int(frame.duplicated(sort_keys, keep=False).sum())
    identity.extend([
        measured("sequence-order", "Sequence numbers match the stable sort within each project group",
                 int(frame["count"].eq(expected).sum()), len(frame),
                 "Within each source, site, postcode and licence area, compare the sequence "
                 "with the zero-based number after the stable project sort."),
        assertion("sequence-ties", "Records tied on every sequence sort key", "info",
                  "Count all records that share a complete sort key with another record. "
                  "Their relative order follows the input order.",
                  "Busbar check of the prepared sequence convention.",
                  f"{ties:,} of {len(frame):,} prepared records share all sort keys with another record."),
    ])
    capacity = []
    failure, capacity_warnings = test_results["test_capacity_non_negative"]
    for column, label in (("accepted_export", "Accepted export"), ("accepted_import", "Accepted import"),
                          ("connected_export", "Connected export")):
        values = pd.to_numeric(frame[column], errors="coerce")
        bad = values.lt(0)
        if failure or bool(bad.any()) != any(f".{column}:" in msg for msg in capacity_warnings):
            raise ValueError(f"Native capacity check and measurement disagree for {column}.")
        capacity.append(measured(f"{column.replace('_', '-')}-sign", f"Numeric {label.lower()} capacity values are non-negative",
                                 int(values.notna().sum() - bad.sum()), int(values.notna().sum()),
                                 f"Flag negative {column} after numeric conversion. Null values do not trigger this rule."))
    locations = []
    failure, location_warnings = test_results["test_location_strings_normalised"]
    for level, label in (("gsp", "GSP"), ("bsp", "BSP"), ("primary", "Primary substation")):
        location = frame[f"{level}_location"]
        applicable = frame[level].notna() & frame[level].astype(str).ne("")
        bad = applicable & (location.isna() | location.astype(str).eq(""))
        if failure or bool(bad.any()) != any(repr(level) in msg for msg in location_warnings):
            raise ValueError(f"Native location check and measurement disagree for {level}.")
        total = int(applicable.sum())
        locations.append(measured(f"{level}-location", f"Supplied {label} names have a standardized value",
                                  total - int(bad.sum()), total,
                                  "A non-empty name in the prepared data must have a standardized name."))
    delivery = [
        assertion("input-contract", "The source CSV passes the input schema", "pass",
                  "Read the CSV and validate the source schema, including columns, types, "
                  "allowed statuses and licence areas.", basis,
                  f"Input validation accepted {len(converted):,} records."),
        assertion("output-contract", "The prepared data passes the output schema and the Parquet can be read", "pass",
                  "Validate the prepared columns, types and nullability before writing the Parquet.",
                  basis, f"{len(frame):,} records were written and read back. "
                  f"SHA-256 {hashlib.sha256(parquet.read_bytes()).hexdigest()}."),
    ]
    return "\n".join([
        '<section class="assessment stage" aria-labelledby="prepared">',
        '<header><h2 id="prepared">From source to a common format</h2><p>We check how values are carried across and whether the resulting data meets the expected rules.</p>'
        f'<p class="stage-count">Prepared Parquet · {len(frame):,} records</p></header>',
        group("Schema and file production", "The source was accepted and the prepared file was produced.", delivery),
        group("Preservation during conversion", f"{lost_acceptance:,} acceptance dates lost during conversion.", conversion),
        group("Project coverage and dates", f"{len(frame):,} records retained after the capacity filter.", scope),
        group("Project identifiers and sequence", "Generated identifiers and ordering within project groups.", identity),
        group("Customer and site information", "Preservation and coverage of names and postcodes.", project_labels),
        group("Capacity signs", "Sign checks on the prepared export and import values.", capacity),
        group("Substation name standardization", "Coverage of standardized names at three network levels.", locations),
        "</section>",
    ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", type=Path)
    parser.add_argument("--tour", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    source = args.csv_file.resolve()
    tour = args.tour.resolve()
    revision = subprocess.check_output(["git", "-C", str(tour), "rev-parse", "HEAD"], text=True).strip()
    if not revision.startswith(REVISION) or hashlib.sha256(source.read_bytes()).hexdigest() != DIGEST:
        parser.error("Use the documented Tour revision and pinned NGED release.")
    converted, kept, frame, parquet, results = native_run(tour, source, args.output.resolve())
    print(render(source, converted, kept, frame, results, parquet))


if __name__ == "__main__":
    main()
