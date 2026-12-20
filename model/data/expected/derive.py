"""Derive the expected answers for model/data/ by walking the graph in Python.

Deliberately independent of the SPARQL in model/questions/: if both agree, the queries
say what we mean. Q2 is not derived here: model/data/expected/q2-catalogue-changes-this-week.csv
is computed from the bucket's raw observations (see model/README.md).

    uv run python model/data/expected/derive.py
"""
import csv
from pathlib import Path

from rdflib import Graph, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.namespace import DCTERMS as DCT, RDF

HERE = Path(__file__).parent
DATA = HERE.parent
MODEL = DATA.parent
ID = "https://busbar.example/id/"
DCAT = Namespace("http://www.w3.org/ns/dcat#")
DEF = Namespace("https://busbar.example/def#")
CSVW = Namespace("http://www.w3.org/ns/csvw#")
SHORT = {ID: "", "https://busbar.example/def#": "def:", "http://iec.ch/TC57/CIM100#": "cim:",
         "http://ofgem.gov.uk/ns/CIM/LTDS/Extensions#": "gb:"}

g = Graph()
for name in ("documents.ttl", "schemas.ttl", "bridge.ttl", "grid.ttl", "reference.ttl", "findings.ttl", "replacements.ttl",
             "private/copies.ttl"):
    g.parse(DATA / name)


def show(term):
    text = str(term)
    for long, short in SHORT.items():
        if text.startswith(long):
            return short + text[len(long):]
    return text


verified = {g.value(c, DEF["of"]) for c in g.subjects(RDF.type, DEF.Copy) if g.value(c, DEF.verifiedAt) is not None}


def held(file):
    while file is not None:
        if file in verified:
            return True
        file = g.value(file, DCT.isPartOf)
    return False


def carries(schema):
    found = set(g.objects(schema, DCT.subject))
    columns = g.value(schema, CSVW.column)
    if columns is not None:
        found |= {g.value(c, DCT.subject) for c in Collection(g, columns)} - {None}
    return found


editions = set(g.subjects(RDF.type, DCAT.Dataset))
replaced = set(g.subjects(DCT.isReplacedBy, None))
latest = {e for e in editions if not any(g.subjects(DCAT.prev, e)) and g.value(e, DCAT.inSeries) not in replaced}


def write(name, header, rows):
    with open(HERE / f"{name}.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(sorted(rows))


# Q1: second editions (their previous edition has none) of CIM files we hold.
rows = []
for e in editions:
    first = g.value(e, DCAT.prev)
    if first is None or g.value(first, DCAT.prev) is not None:
        continue
    for f in g.objects(e, DCAT.distribution):
        profile = g.value(f, DCT.conformsTo)
        if profile is not None and str(profile).startswith("http://ofgem.gov.uk/ns/CIM/LTDS/") and held(f):
            rows.append((show(g.value(e, DCAT.inSeries)), show(e), show(f)))
write("q1-second-cim-editions-we-hold", ("series", "edition", "file"), rows)


def files_for(view, area=None):
    for concept in g.objects(URIRef(ID + view), DEF.needs):
        found = False
        for e in latest:
            if area and g.value(g.value(e, DCAT.inSeries), DCT.spatial) != URIRef(ID + area):
                continue
            for f in g.objects(e, DCAT.distribution):
                schema = g.value(f, DCT.conformsTo)
                if schema is not None and concept in carries(schema):
                    found = True
                    yield concept, f
        if not found:
            yield concept, None


# Q3: files for a substation table: per concept, files of latest editions carrying it; a gap otherwise.
write("q3-files-for-substation-table", ("concept", "file", "held"),
      [(show(c), show(f), str(held(f)).lower()) if f else (show(c), "", "")
       for c, f in files_for("views/substation-table")])

# Q4: files for a pandapower model of East Midlands.
write("q4-files-for-pandapower", ("file", "held"),
      {(show(f), str(held(f)).lower()) for _, f in files_for("views/pandapower", "uk/licence-areas/emids") if f})

# Q5: findings by publisher. Walk from each target to its series: a package's parts,
# a file's edition, an edition's series.
DQV = Namespace("http://www.w3.org/ns/dqv#")
OA = Namespace("http://www.w3.org/ns/oa#")


def publishers(node, seen=None):
    seen = seen or set()
    if node in seen:
        return set()
    seen.add(node)
    found = set(g.objects(node, DCT.publisher))
    for series in g.objects(node, DCAT.inSeries):
        found |= set(g.objects(series, DCT.publisher))
    for edition in g.subjects(DCAT.distribution, node):
        found |= publishers(edition, seen)
    for part in g.subjects(DCT.isPartOf, node):
        found |= publishers(part, seen)
    return found


rows = set()
for finding in g.subjects(RDF.type, DQV.QualityAnnotation):
    for target in g.objects(finding, OA.hasTarget):
        for publisher in publishers(target):
            rows.add((show(publisher), show(finding), show(g.value(finding, DQV.inDimension)),
                      show(g.value(finding, DEF.status)), str(g.value(finding, DCT.created))))
write("q5-findings-by-publisher", ("publisher", "finding", "dimension", "status", "found"), rows)
print("derived q1, q3, q4, q5")
