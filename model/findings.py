"""Write docs/producer-findings.md from the findings in model/data/findings.ttl.

The page is a view of the graph: Q5 gives each finding's publisher; the rest is read
from the finding itself. Edit findings.ttl, never the page. Fails if a finding reaches
no publisher, rather than leave it off the page.

    uv run python model/findings.py
"""
from pathlib import Path

from rdflib import Dataset, Namespace
from rdflib.namespace import DCTERMS as DCT, RDF, SKOS

MODEL = Path(__file__).resolve().parent
DATA = MODEL / "data"
PAGE = MODEL.parent / "docs" / "producer-findings.md"
ID = "https://busbar.example/id/"
DEF = Namespace("https://busbar.example/def#")
DQV = Namespace("http://www.w3.org/ns/dqv#")
OA = Namespace("http://www.w3.org/ns/oa#")

g = Dataset(default_union=True)
for name in ("../def.ttl", "reference.ttl", "documents.ttl", "findings.ttl"):
    g.parse(DATA / name)


def label(term):
    return str(g.value(term, SKOS.prefLabel) or term)


by_publisher = {}
for row in g.query((MODEL / "questions" / "q5-findings-by-publisher.rq").read_text()):
    by_publisher.setdefault(row.publisher, []).append(row.finding)

# A finding Q5 cannot place under a publisher would be left off the page: refuse instead.
placed = {f for found in by_publisher.values() for f in found}
missing = sorted(set(g.subjects(RDF.type, DQV.QualityAnnotation)) - placed)
if missing:
    raise SystemExit("findings that reach no publisher, so would be left off the page:\n"
                     + "\n".join(f"  {str(f)[len(ID):]}" for f in missing))

lines = [
    "# What we found in publishers' data",
    "",
    "Generated from `model/data/findings.ttl` by `model/findings.py`. Do not edit by hand.",
    "",
    "Each finding was checked against the files in our archive on the date given.",
    "Status: **open** (not yet raised with the publisher), **reported**, **resolved**.",
    "",
]
for publisher in sorted(by_publisher, key=label):
    lines += [f"## {label(publisher)}", ""]
    for finding in sorted(set(by_publisher[publisher])):
        lines += [
            f"### {g.value(finding, DCT.title)}",
            "",
            f"*{label(g.value(finding, DQV.inDimension))} · {label(g.value(finding, DEF.status))}"
            f" · found {g.value(finding, DCT.created)}* · `{str(finding)[len(ID):]}`",
            "",
            str(g.value(finding, OA.bodyValue)).replace("<", "\\<"),
            "",
            "About:",
            "",
        ]
        lines += [f"- `{str(t)[len(ID):]}`" for t in sorted(g.objects(finding, OA.hasTarget))]
        lines.append("")

PAGE.write_text("\n".join(lines))
print(f"wrote {PAGE.relative_to(MODEL.parent)}: {sum(len(set(v)) for v in by_publisher.values())} findings")
