"""Assess the pinned August 2026 NGED ECR delivery and generate public summaries."""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from html import escape
from pathlib import Path

SOURCE = (
    "https://connecteddata.nationalgrid.co.uk/dataset/"
    "55621879-bd56-48d8-8179-36daa38ede99/resource/"
    "82a4ae83-77a3-4e7b-9060-8072ed96de9d/download/nged_ecr_aug_2026.csv"
)
SHA256 = "d2b5606f15eb968f3f6cf2160338010bf0a038eac0820e8050cc7022c022e10a"
EDITION = "August 2026"
METHOD = "nged-ecr-pilot-v1"
CAPACITY = {
    "connected": "already_connected_registered_capacity(mw)",
    "accepted to connect": "accepted_to_connect_registered_capacity(mw)",
}
FIELDS = ("connection_status", *CAPACITY.values(), "date_connected", "date_accepted")
MISSING = {"", "-", "data not available", "data not applicable", "--redacted--"}
RULES = (
    ("schema", "Delivery conformance", "Expected headers occur exactly once and all records match the header width."),
    ("capacity-present", "Completeness", "Applicable registered capacity is supplied, among records with a recognised status."),
    ("capacity-number", "Technical validity", "Supplied applicable registered capacity parses as a finite number in MW."),
    ("status", "Business validity", "Status is recognised as connected or accepted to connect."),
    ("capacity-admissible", "Business validity", "Finite applicable registered capacity is zero or positive."),
    ("date-order", "Consistency", "Acceptance precedes or coincides with connection where both dates describe the same connection event."),
)
LABELS = {"green": "Green", "amber": "Amber", "red": "Red", "not-assessed": "Not assessed"}
RANK = {"green": 0, "amber": 1, "red": 2}


def colour(passed, total):
    if not total:
        return "not-assessed"
    if passed * 100 >= total * 99:
        return "green"
    if passed * 100 >= total * 90:
        return "amber"
    return "red"


def number(value):
    try:
        parsed = Decimal(value)
    except InvalidOperation:
        return None
    return parsed if parsed.is_finite() else None


def assess(headers, rows):
    counts = Counter(headers)
    schema_ok = all(counts[field] == 1 for field in FIELDS) and all(
        len(row) == len(headers) for row in rows
    )
    results = {"schema": (int(schema_ok), 1)}
    paired_dates = 0
    if schema_ok:
        statuses = []
        supplied = []
        numbers = []
        for values in rows:
            row = dict(zip(headers, values))
            paired_dates += all(
                row[field].strip().casefold() not in MISSING
                for field in ("date_connected", "date_accepted")
            )
            status = row["connection_status"].strip().casefold()
            if status not in CAPACITY:
                continue
            statuses.append(status)
            capacity = row[CAPACITY[status]].strip()
            if capacity.casefold() in MISSING:
                continue
            supplied.append(capacity)
            parsed = number(capacity)
            if parsed is not None:
                numbers.append(parsed)
        results.update({
            "status": (len(statuses), len(rows)),
            "capacity-present": (len(supplied), len(statuses)),
            "capacity-number": (len(numbers), len(supplied)),
            "capacity-admissible": (sum(value >= 0 for value in numbers), len(numbers)),
        })
    metrics = []
    for key, category, rule in RULES:
        passed, total = results.get(key, (0, 0))
        metric = dict(id=key, category=category, rule=rule,
                      passed=passed, total=total, colour=colour(passed, total))
        if key == "date-order" and schema_ok:
            metric["reason"] = (
                f"{paired_dates:,} records have both dates. A common connection event "
                "must be established before assessing their order."
            )
        elif not total:
            metric["reason"] = "The required schema or eligible population is unavailable."
        metrics.append(metric)
    return metrics


def html_report(report):
    rows = []
    for category in dict.fromkeys(metric["category"] for metric in report["metrics"]):
        metrics = [metric for metric in report["metrics"] if metric["category"] == category]
        colours = [metric["colour"] for metric in metrics if metric["total"]]
        grade = max(colours, key=RANK.get) if colours else "not-assessed"
        details = []
        for metric in metrics:
            if metric["total"]:
                result = f'{metric["passed"]:,} / {metric["total"]:,} ({metric["passed"] / metric["total"]:.2%})'
            else:
                result = metric["reason"]
            details.append(f'<li>{escape(metric["rule"])} <strong>{escape(result)}</strong></li>')
        rows.append(
            f'<tr><th scope="row">{escape(category)}</th>'
            f'<td class="{grade}"><details><summary>{LABELS[grade]}</summary>'
            f'<ul>{"".join(details)}</ul></details></td>'
            + '<td>Not assessed</td>' * 5 + '</tr>'
        )
    return """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ECR data quality pilot</title>
<style>
body{font:16px/1.55 system-ui,sans-serif;color:#192936;background:#f5f7fa;margin:0}
main{max-width:70rem;margin:auto;padding:2rem 1rem}
h1{line-height:1.15}.table{overflow:auto}table{border-collapse:collapse;background:white;width:100%}
th,td{padding:.85rem;border:1px solid #d5dce3;text-align:left;vertical-align:top}
thead{background:#e7edf3}tbody th{min-width:10rem}td{min-width:6rem}
.green{background:#daefe2}.amber{background:#ffe9b5}.red{background:#f9d8d8}
summary{cursor:pointer;font-weight:700}code{overflow-wrap:anywhere}
</style></head><body><main>
<h1>Embedded Capacity Register quality</h1>
<p>NGED pilot · August 2026 delivery · """ + f'{report["records"]:,}' + """ records</p>
<p>Checks support an initial review of the records in the published register. Select an NGED result for the rule and counts.</p>
<div class="table"><table><thead><tr><th scope="col">Quality category</th><th scope="col">NGED</th>
<th scope="col">ENWL</th><th scope="col">NPG</th><th scope="col">SPEN</th><th scope="col">SSEN</th><th scope="col">UKPN</th>
</tr></thead><tbody>""" + "".join(rows) + """</tbody></table></div>
<p>Pilot thresholds are provisional. Green at 99% or above, amber from 90%, and red below 90%.
Each row takes the lowest grade among its assessed checks.</p>
<p><a href="report.json">Measurements and provenance (JSON)</a> · <a href="assessment.ttl">RDF assessment</a></p>
<p><a href="""" + escape(SOURCE, quote=True) + """">NGED source CSV</a></p></main></body></html>
"""


def turtle(report):
    def quote(value):
        return json.dumps(value, ensure_ascii=False)

    nodes = [
        "@prefix dcat: <http://www.w3.org/ns/dcat#> .",
        "@prefix dqv: <http://www.w3.org/ns/dqv#> .",
        "@prefix prov: <http://www.w3.org/ns/prov#> .",
        "@prefix dct: <http://purl.org/dc/terms/> .",
        "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .",
        "@prefix ex: <https://busbar.example/id/quality/nged-ecr/2026-08/> .",
        f'ex:artifact a dcat:Distribution, prov:Entity ; dcat:downloadURL <{SOURCE}> ; '
        f'dct:identifier "{SHA256}" .',
        'ex:edition a dcat:Dataset ; dcat:inSeries <https://busbar.example/id/nged.ecr> ; dcat:distribution ex:artifact .',
        f'ex:assessment a prov:Activity ; prov:used ex:artifact ; '
        f'prov:endedAtTime {quote(report["assessed_at"])}^^xsd:dateTime ; dct:identifier "{METHOD}" .',
    ]
    dimensions = {}
    for metric in report["metrics"]:
        key = metric["id"]
        dimension = metric["category"].lower().replace(" ", "-")
        dimensions[dimension] = metric["category"]
        nodes.append(f'ex:{key} a dqv:Metric ; dqv:inDimension ex:{dimension} ; '
                     f'dct:description {quote(metric["rule"])} .')
        if metric["total"]:
            value = f'{metric["passed"] / metric["total"]:.10f}'
            nodes.append(f'ex:{key}-result a dqv:QualityMeasurement ; dqv:computedOn ex:artifact ; '
                         f'dqv:isMeasurementOf ex:{key} ; dqv:value {value} ; '
                         f'prov:wasGeneratedBy ex:assessment ; '
                         f'dct:description {quote(str(metric["passed"]) + "/" + str(metric["total"]))} .')
    for slug, label in dimensions.items():
        nodes.append(f'ex:{slug} a dqv:Dimension ; dct:title {quote(label)} .')
    return "\n".join(nodes) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    content = args.csv_file.read_bytes()
    digest = hashlib.sha256(content).hexdigest()
    if digest != SHA256:
        parser.error(f"Unexpected SHA-256 for the pinned NGED delivery: {digest}")
    reader = csv.reader(io.StringIO(content.decode("utf-8-sig"), newline=""), strict=True)
    headers = next(reader)
    rows = [row for row in reader if row]
    report = dict(source=SOURCE, sha256=digest, edition=EDITION, method=METHOD,
                  assessed_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                  records=len(rows), metrics=assess(headers, rows))
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (args.output / "index.html").write_text(html_report(report), encoding="utf-8")
    (args.output / "assessment.ttl").write_text(turtle(report), encoding="utf-8")


if __name__ == "__main__":
    main()
