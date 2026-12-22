"""Q2's expected answer, computed from the bucket's raw catalogue observations.

Independent of model/build.py and of the SPARQL query: for each catalogue, compare the
latest observation before the week with the latest one, using the JSON records and the
publishers' own DCAT files.

    uv run --extra s3 python model/data/expected/derive_q2.py
"""
import csv
import json
import logging
import sys
from pathlib import Path

from rdflib import Graph, URIRef

from busbar.identifiers import path_of  # observations may record a former base

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from build import bucket_client  # noqa: E402  (only the bucket connection is shared)

logging.disable(logging.WARNING)
WEEK = "2026-12-14T00:00:00+00:00"
DATASET = URIRef("http://www.w3.org/ns/dcat#dataset")
MODIFIED = URIRef("http://purl.org/dc/terms/modified")

s3, bucket = bucket_client()
records = {}
for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix="catalogue-history/observations/"):
    for o in sorted(page.get("Contents", []), key=lambda o: o["Key"]):
        r = json.loads(s3.get_object(Bucket=bucket, Key=o["Key"])["Body"].read())
        if r.get("status") != "success":
            continue
        try:
            records.setdefault(path_of(r["catalog"]), []).append(r)
        except ValueError:  # not a Busbar catalogue: build.py leaves it out too
            print(f"{o['Key']}: catalogue {r['catalog']} is not a Busbar identifier; left out", file=sys.stderr)


def state(r):
    if "rdf" not in (r.get("content_type") or ""):
        return {d: set() for d in r["dataset_iris"]}  # listed, dates unknown: as in the graph
    g = Graph().parse(data=s3.get_object(Bucket=bucket, Key="catalogue-history/" + r["artifact_path"])["Body"].read(),
                      format="xml")
    return {str(d): {str(m) for m in g.objects(d, MODIFIED)} for d in g.objects(None, DATASET)}


rows = []
for slug, rs in sorted(records.items()):
    rs.sort(key=lambda r: r["observed_at"])
    before = [r for r in rs if r["observed_at"] < WEEK]
    if not before or rs[-1]["observed_at"] < WEEK:
        continue
    a, b = state(before[-1]), state(rs[-1])
    for d in sorted(set(a) | set(b)):
        change = "added" if d not in a else "removed" if d not in b else "modified" if a[d] != b[d] else None
        if change:
            rows.append((slug, d, change))
with open(Path(__file__).with_name("q2-catalogue-changes-this-week.csv"), "w", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(("catalogue", "dataset", "change"))
    w.writerows(rows)
print(f"derived q2: {len(rows)} changes")
