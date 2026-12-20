"""Build the real Busbar graph from everything we hold.

Sources, in model/sources.ttl: for each series, its Tour items (files in Tour's
inventory, read-only: SQLite and files) and the files held only in our bucket archive;
plus editions/grid/uk/dno/enwl/ecr.ttl (an ENWL edition known only by checksum) and the
catalogue observations the VM job stores under catalogue-history/.

Writes model/data/{documents.ttl, schemas.ttl, observations.trig, private/copies.ttl,
build-report.json}.

  --upload           put every file we hold into the bucket under archive/sha256/<sha256>.<ext>
                     and verify it (the bucket's MD5 ETag and our SHA-256 must both match)

    uv run --extra s3 python model/build.py [--upload]
"""
import argparse
import csv
import hashlib
import io
import json
import logging
import re
import sqlite3
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from rdflib import BNode, Dataset, Graph, Literal, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.namespace import DCTERMS as DCT, PROV, RDF, XSD

logging.getLogger("rdflib").setLevel(logging.ERROR)  # publishers' DCAT holds malformed IRIs we do not keep

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "model" / "data"
TOUR = REPO.parent / "tour"
TOUR_DB = TOUR / "backend" / "db.sqlite3"
TOUR_ROOTS = {"tour/data": TOUR / "data", "tour/backend/data": TOUR / "backend" / "data"}
ARCHIVE = "archive/sha256/"

ID = Namespace("https://busbar.example/id/")
DEF = Namespace("https://busbar.example/def#")
DCAT = Namespace("http://www.w3.org/ns/dcat#")  # rdflib's closed DCAT namespace lacks DCAT 3 terms
CSVW = Namespace("http://www.w3.org/ns/csvw#")
SPDX = Namespace("http://spdx.org/rdf/terms#")
GRID = Namespace("https://busbar.example/grid#")
NOW = datetime.now(timezone.utc).replace(microsecond=0)
KIND = {DEF.table: "table", DEF.document: "document", DEF.cimPackages: "ltds-cim"}  # def:kind in sources.ttl
LTDS_PROFILE = "http://ofgem.gov.uk/ns/CIM/LTDS/"

AREAS = {"spenw", "emids", "wmids", "swales", "swest", "npgn", "npgy", "spd", "spm", "shepd", "sepd", "epn", "lpn", "spn"}
MEDIA = {"csv": "text/csv", "zip": "application/zip", "xml": "application/xml", "pdf": "application/pdf",
         "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
         "xlsm": "application/vnd.ms-excel.sheet.macroEnabled.12", "gpkg": "application/geopackage+sqlite3"}
PART = {"Equipment": "eq", "ShortCircuit": "sc", "ShortCircuitResult": "scr", "SYSCAP": "syscap",
        "SteadyStateHypothesis": "ssh", "Topology": "tp", "StateVariables": "sv",
        "GeographicalLocation": "gl", "DiagramLayout": "dl"}
LTDS_NAME = re.compile(r"ltds_[a-z]+_(\d{4})[-_](0[12])_.*?_v(\d+)", re.I)
PROFILE = re.compile(rb'<(?:dcterms:conformsTo|dcat:conformsTo|md:Model\.profile)[^>]*?(?:rdf:resource="([^"]+)"|>([^<]+)<)')

# ECR columns whose concept we know, by field name. Applied to ECR series only.
ECR_CONCEPTS = {
    "customer_name": DEF.CustomerName, "address_line_1": DEF.AddressLine1,
    "address_line_2": DEF.AddressLine2, "postcode": DEF.Postcode,
    "grid_supply_point": DEF.UpstreamGridSupplyPoint,
    "point_of_connection_poc_voltage_kv": DEF.ConnectionVoltage,
    "maximum_export_capacity_mva": DEF.ConnectedExportCapacity,
}
OLD_TO_NEW = {GRID[k]: DEF[k] for k in ("CustomerName", "AddressLine1", "AddressLine2", "Postcode",
                                        "UpstreamGridSupplyPoint", "ConnectionVoltage", "ConnectedExportCapacity")}

warnings = []


def warn(message):
    warnings.append(message)
    print("  !", message)


# ── Dates ─────────────────────────────────────────────────────────

def parse_date(text):
    """A publisher date as a typed literal, or None when it cannot be read."""
    if not text:
        return None
    text = text.strip()
    try:
        moment = datetime.fromisoformat(text)
        if len(text) == 10:
            return Literal(text, datatype=XSD.date)
        moment = moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)
        return Literal(moment.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"), datatype=XSD.dateTime)
    except ValueError:
        pass
    for fmt in ("%d %b %Y", "%a, %d %b %Y %H:%M:%S GMT"):
        try:
            return Literal(datetime.strptime(text, fmt).date().isoformat(), datatype=XSD.date)
        except ValueError:
            pass
    m = re.fullmatch(r"(\d{4})\D+0*(\d{1,2})\D+0*(\d{1,2})", text)  # "2026 03 17", "2025 010 01"
    if m:
        return Literal(f"{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}", datatype=XSD.date)
    return None


def day(literal):
    return str(literal)[:10]


# ── Collecting what we hold ───────────────────────────────────────

@dataclass
class Held:
    """One file we hold, whatever its source: identified by its bytes."""
    sha: str
    ext: str
    name: str
    size: int
    series: str
    kind: str
    title: str
    first_seen: str                      # date we first had it
    published: Literal = None            # the publisher's date, if any
    url: str = None
    tour: list = field(default_factory=list)       # (root, relative path)

    def read(self, s3=None, bucket=None):
        if self.tour:
            root, path = self.tour[0]
            return (TOUR_ROOTS[root] / path).read_bytes()
        return s3.get_object(Bucket=bucket, Key=f"{ARCHIVE}{self.sha}.{self.ext}")["Body"].read()


def collect(sources, s3, bucket):
    held = {}

    def add(h):
        if h.sha in held:
            known = held[h.sha]
            if known.series != h.series:
                warn(f"{h.name}: same bytes listed under {known.series} and {h.series}; kept {known.series}")
            known.tour += h.tour
            known.first_seen = min(known.first_seen, h.first_seen)
            known.published = known.published or h.published
            known.url = known.url or h.url
        else:
            held[h.sha] = h

    con = sqlite3.connect(f"file:{TOUR_DB}?mode=ro", uri=True)
    for s in sorted(sources.subjects(DEF.kind, None)):
        series, kind, title = path_of(s), KIND[sources.value(s, DEF.kind)], str(sources.value(s, DCT.title))
        for ref in sorted(map(str, sources.objects(s, DEF.tourItem))):
            rows = con.execute(
                "select f.file, f.original_filename, f.date_modified, f.downloaded_at, f.file_url, f.file_hash "
                "from inventory_inventoryfile f join inventory_inventoryitem i on f.item_id = i.id "
                "where i.key = ? and f.download_status = 'success'", (ref,)).fetchall()
            if not rows:
                warn(f"no files in Tour for {ref}")
            for path, name, modified, downloaded, url, recorded in rows:
                copies = [(root, path) for root, base in TOUR_ROOTS.items() if (base / path).is_file()]
                if not copies:
                    warn(f"Tour file missing on disk: {path}")
                    continue
                data = (TOUR_ROOTS[copies[0][0]] / path).read_bytes()
                sha = hashlib.sha256(data).hexdigest()
                if recorded and recorded != sha:
                    warn(f"Tour checksum differs from its record for {path}; using the bytes")
                published = parse_date(modified)
                if modified and published is None:
                    warn(f"unreadable publisher date {modified!r} for {path}")
                if published is not None and url is None and day(published) == downloaded[:10]:
                    published = None  # manual upload: its "publisher date" is the upload date
                ext = (PurePosixPath(name).suffix if name else "").lstrip(".").lower() or PurePosixPath(path).suffix.lstrip(".").lower()
                add(Held(sha, ext, name or PurePosixPath(path).name, len(data), series, kind,
                         title, downloaded[:10], published, url, tour=copies))
        for f in sources.objects(s, DEF.archiveFile):
            name, issued = str(sources.value(f, DCT.identifier)), sources.value(f, DCT.issued)
            add(Held(checksum_of(sources, f), PurePosixPath(name).suffix.lstrip(".").lower(), name,
                     int(sources.value(f, DCAT.byteSize)), series, kind, title,
                     str(sources.value(f, DEF.firstSeen)), parse_date(str(issued)) if issued else None))
    return held


def checksum_of(g, node):
    return str(g.value(g.value(node, SPDX.checksum), SPDX.checksumValue))


def reject_dates(held, sources):
    """Publisher dates we know to be wrong (def:wrongIssued in model/sources.ttl): use first-seen dates instead."""
    wrong = {(path_of(s), str(d)) for s, d in sources.subject_objects(DEF.wrongIssued)}
    for h in held.values():
        if h.published is not None and (h.series, day(h.published)) in wrong:
            h.published = None


MONTHS = {m: i for i, m in enumerate(("january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"), 1)}


def label_of(name):
    """A month and year in a file name ("ecr-september-2026") is the publisher's own label."""
    m = re.search(r"(?i)(" + "|".join(MONTHS) + r")[-_ ]?(\d{4})", name)
    return f"{m[2]}-{MONTHS[m[1].lower()]:02d}" if m else None


def edition_key(h):
    if h.published is not None:
        return day(h.published)
    return (label_of(h.name) if h.kind != "ltds-cim" else None) or h.first_seen


# ── Graph ─────────────────────────────────────────────────────────

class Builder:
    def __init__(self):
        self.g = Graph()
        for prefix, ns in (("def", DEF), ("dcat", DCAT), ("dct", DCT), ("spdx", SPDX), ("prov", PROV)):
            self.g.bind(prefix, ns)
        self.schemas = Graph()
        for prefix, ns in (("csvw", CSVW), ("dct", DCT), ("def", DEF)):
            self.schemas.bind(prefix, ns)
        self.schema_ids = {}
        self.taken = set()
        self.editions = {}   # series path -> [(date, iri text, iri)]
        self.profiles = set()

    def unique(self, path):
        base, n = path, 2
        while path in self.taken:
            path = f"{base}-{n}"
            n += 1
        if path != base:
            warn(f"identifier {base} already used; used {path}")
        self.taken.add(path)
        return ID[path]

    def series(self, path, title, kind):
        s = ID[path]
        if (s, RDF.type, DCAT.DatasetSeries) not in self.g:
            parts = path.split("/")
            self.g.add((s, RDF.type, DCAT.DatasetSeries))
            self.g.add((s, DCT.title, Literal(title)))
            self.g.add((s, DCT.publisher, ID[publisher_of(path)]))
            area = parts[4] if kind == "ltds-cim" else parts[-1]
            if area in AREAS:
                self.g.add((s, DCT.spatial, ID[f"uk/licence-areas/{area}"]))
        return s

    def edition(self, series_path, key, date, published, first_seen):
        iri = self.unique(f"{series_path}/{key}")
        self.g.add((iri, RDF.type, DCAT.Dataset))
        self.g.add((iri, DCAT.inSeries, ID[series_path]))
        if published is not None:
            self.g.add((iri, DCT.issued, published))
        else:
            self.g.add((iri, DEF.firstSeen, Literal(first_seen, datatype=XSD.date)))
        self.editions.setdefault(series_path, []).append((date, str(iri), iri))
        return iri

    def file(self, iri, size, sha, ext, edition=None, part_of=None, conforms=None, url=None, name=None):
        g = self.g
        g.add((iri, RDF.type, DCAT.Distribution))
        g.add((iri, DCAT.mediaType, Literal(MEDIA.get(ext, "application/octet-stream"))))
        g.add((iri, DCAT.byteSize, Literal(size, datatype=XSD.nonNegativeInteger)))
        c = BNode()
        g.add((iri, SPDX.checksum, c))
        g.add((c, SPDX.algorithm, SPDX.checksumAlgorithm_sha256))
        g.add((c, SPDX.checksumValue, Literal(sha)))
        if edition is not None:
            g.add((edition, DCAT.distribution, iri))
        if part_of is not None:
            g.add((iri, DCT.isPartOf, part_of))
        if conforms is not None:
            g.add((iri, DCT.conformsTo, conforms))
        if url:
            g.add((iri, DCAT.downloadURL, URIRef(url)))
        if name:
            g.add((iri, DCT.identifier, Literal(name)))

    def schema(self, series_path, header):
        """The layout of a CSV file, from its header row: one schema per distinct header."""
        key = (series_path, tuple(header))
        if key in self.schema_ids:
            return self.schema_ids[key]
        n = 1 + sum(1 for k in self.schema_ids if k[0] == series_path)
        owner = publisher_of(series_path)
        s = ID[owner + "/schemas/" + series_path[len(owner) + 1:].replace("/", "-") + f"-{n}"]
        g = self.schemas
        g.add((s, RDF.type, CSVW.Schema))
        g.add((s, RDF.type, DCT.Standard))
        columns = []
        for name in header:
            column = BNode()
            g.add((column, CSVW.name, Literal(name)))
            if series_path.endswith("/ecr") and name.lower() in ECR_CONCEPTS:
                g.add((column, DCT.subject, ECR_CONCEPTS[name.lower()]))
            columns.append(column)
        head = BNode()
        Collection(g, head, columns)
        g.add((s, CSVW.column, head))
        self.schema_ids[key] = s
        return s

    def chain(self):
        for items in self.editions.values():
            items.sort()
            for (_, _, earlier), (_, _, later) in zip(items, items[1:]):
                self.g.add((later, DCAT.prev, earlier))


def publishers():
    """The organisations we describe (model/data/reference.ttl), as paths."""
    g = Graph().parse(OUT / "reference.ttl")
    return [path_of(o) for o in g.subjects(RDF.type, URIRef("http://www.w3.org/ns/org#Organization"))]


def publisher_of(path):
    """The organisation whose path a series path starts with: uk/bsi/... is BSI's, uk/dno/npg/... NPG's."""
    found = [p for p in PUBLISHERS if path.startswith(p + "/")]
    if len(found) != 1:
        raise ValueError(f"{path}: no single publisher in model/data/reference.ttl")
    return found[0]


def path_of(iri):
    return str(iri)[len(ID):]


PUBLISHERS = publishers()


def csv_header(data):
    first = data.split(b"\n", 1)[0].decode("utf-8-sig", errors="replace").strip("\r")
    delimiter = max(";,\t", key=first.count)
    return next(csv.reader([first], delimiter=delimiter))


# ── Tables and documents: one file per edition ────────────────────

def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def build_files(b, items, s3, bucket):
    """One edition per series and date; usually one file, sometimes several (e.g. a manual variant)."""
    groups = {}
    for h in items:
        groups.setdefault((h.series, edition_key(h)), []).append(h)
    for (series, day_key), group in sorted(groups.items()):
        b.series(series, group[0].title, group[0].kind)
        for key, files in releases(day_key, group):
            yield from build_release(b, series, key, files, s3, bucket)


def releases(day_key, group):
    """Files of one series and day form one release (e.g. a CSV and its manual), unless some
    of them share a name: then the publisher re-published that day. Each file whose name
    repeats is its own release, keyed by the publisher's time when known, else by the order
    we saw them; the files whose names do not repeat (a manual) join the latest release."""
    count = {}
    for h in group:
        count[h.name] = count.get(h.name, 0) + 1
    if all(n == 1 for n in count.values()):
        return [(day_key, group)]
    repeated = [h for h in group if count[h.name] > 1]
    companions = [h for h in group if count[h.name] == 1]
    ordered = sorted(repeated, key=lambda h: (str(h.published or ""), h.first_seen, h.sha))
    times = [str(h.published)[11:16].replace(":", "") if h.published is not None else "" for h in ordered]
    if all(times) and len(set(times)) == len(times):
        result = [(f"{day_key}T{t}", [h]) for t, h in zip(times, ordered)]
    else:
        result = [(day_key if i == 0 else f"{day_key}-{i + 1}", [h]) for i, h in enumerate(ordered)]
    result[-1][1].extend(companions)
    return result


def build_release(b, series, key, files, s3, bucket):
    published = next((h.published for h in files if h.published is not None), None)
    edition = b.edition(series, key, key, published, min(h.first_seen for h in files))
    for h in sorted(files, key=lambda h: h.name):
        conforms = None
        if h.ext == "csv" and h.kind == "table":
            try:
                conforms = b.schema(series, csv_header(h.read(s3, bucket)))
            except Exception as e:  # one unreadable file must not stop the build
                warn(f"{h.name} ({series}): header not read ({type(e).__name__}: {e}); no schema recorded")
        leaf = h.ext if len(files) == 1 else slug(h.name)
        iri = b.unique(f"{path_of(edition)}/{leaf}")
        b.file(iri, h.size, h.sha, h.ext, edition=edition, conforms=conforms, url=h.url, name=h.name)
        yield h, path_of(iri)


# ── LTDS CIM packages ─────────────────────────────────────────────

# Limits on what a package may unpack to: far above any real LTDS package (the largest
# file we hold is about 70 MB), low enough that a zip bomb cannot exhaust memory.
MAX_MEMBER = 1 << 30      # bytes, one unpacked file
MAX_PACKAGE = 4 << 30     # bytes, everything unpacked from one package
MAX_DEPTH = 4             # zips within zips


def walk(data, path, container, depth=0, budget=None):
    """Every zip and XML in a package, with its path and the innermost zip holding it (None: the package)."""
    budget = budget if budget is not None else [MAX_PACKAGE]
    z = zipfile.ZipFile(io.BytesIO(data))
    for info in z.infolist():
        name = info.filename
        if name.endswith("/") or "__MACOSX" in name:
            continue
        full = f"{path}/{name}"
        if info.file_size > MAX_MEMBER or info.file_size > budget[0]:
            warn(f"{full}: unpacks to {info.file_size} bytes, over the limit; skipped")
            continue
        budget[0] -= info.file_size
        inner = z.read(name)
        if name.lower().endswith(".zip"):
            if depth + 1 >= MAX_DEPTH:
                warn(f"{full}: zips nested more than {MAX_DEPTH} deep; skipped")
                continue
            yield ("zip", full, inner, container)
            yield from walk(inner, full, full, depth + 1, budget)
        elif name.lower().endswith(".xml"):
            yield ("xml", full, inner, container)


def case_of(path):
    p = path.lower().replace("_", " ")
    if "fault" in p:
        return "fault-level-existing"
    if "future" in p or re.search(r"fy\s?\d{4}", p):
        return "system-capacity-future-year-1"
    if "systemcapacity" in p.replace(" ", "") or "syscap" in p:
        return "system-capacity-existing"
    return None


def site_of(path):
    """NPG publishes one model per GSP group: find its name in the path."""
    for pattern in (r"NPg[NY]?[ _-]+([A-Za-z][A-Za-z -]*?)(?:[ _]V\d|[ _](?:Existing|existing|Future)|\.zip|/)",
                    r"/([A-Za-z][A-Za-z -]*?) CIM Export",
                    r"(?:Northeast|Yorkshire) May ?26/([^/]+)/"):
        m = re.search(pattern, path)
        if m:
            return re.sub(r"[^a-z0-9]+", "-", m[1].strip().lower()).strip("-")
    return None


def profile_of(xml):
    found = {(a or b).decode() for a, b in PROFILE.findall(xml[:20000])}
    found = [p for p in found if p.startswith(LTDS_PROFILE)]
    return found[0] if len(found) == 1 else None


def build_cim(b, items, s3, bucket):
    for h in sorted(items, key=lambda h: (h.series, edition_key(h), h.sha)):
        area_path = h.series
        npg = area_path.startswith("uk/dno/npg/")
        date = edition_key(h)
        package = b.unique(f"{area_path}/packages/{date}/{slug(h.name)}")
        b.file(package, h.size, h.sha, h.ext, url=h.url, name=h.name)
        if h.published is not None:
            b.g.add((package, DCT.issued, h.published))
        else:
            b.g.add((package, DEF.firstSeen, Literal(h.first_seen, datatype=XSD.date)))
        yield h, path_of(package)

        try:
            data = h.read(s3, bucket)
            entries = list(walk(data, h.name, None)) if h.ext == "zip" else [("xml", h.name, data, None)]
        except Exception as e:  # one unreadable package must not stop the build
            warn(f"{h.name} ({area_path}): package not read ({type(e).__name__}: {e}); kept as a file, without its parts")
            continue
        zips = {path: inner for kind, path, inner, _ in entries if kind == "zip"}
        # The same XML can sit in several places. Keep one entry per case it belongs to;
        # a copy whose path names no case is kept only when no copy names one.
        best = {}
        for kind, path, inner, container in entries:
            if kind != "xml":
                continue
            sha = hashlib.sha256(inner).hexdigest()
            score = (LTDS_NAME.search(path) is not None, container is not None)
            slot = (sha, case_of(path))
            if slot not in best or score > best[slot][0]:
                best[slot] = (score, path, inner, container)
        cased = {sha for sha, case in best if case is not None}
        best = {slot: v for slot, v in best.items() if slot[1] is not None or slot[0] not in cased}
        unclassified, editions, placed = 0, {}, []
        for (sha, _), (_, path, inner, container) in sorted(best.items(), key=lambda x: x[1][1]):
            profile = profile_of(inner)
            part = PART.get(profile[len(LTDS_PROFILE):].split("/")[0]) if profile else None
            case = case_of(path) or ("equipment" if part == "eq" else None)
            if part is None or case is None:
                unclassified += 1
                continue
            b.profiles.add(profile)
            series_path = f"{area_path}/{case}"
            b.series(series_path, f"{h.title}, {case.replace('-', ' ')}", "ltds-cim")
            name = LTDS_NAME.search(path)
            key = f"{name[1]}-{name[2]}-v{int(name[3])}" if name else date
            if (series_path, key) not in editions:
                edition = b.edition(series_path, key, date, h.published, h.first_seen)
                if name:
                    b.g.add((edition, DEF.ltdsCycle, Literal(f"{name[1]}-{name[2]}")))
                    b.g.add((edition, DEF.ltdsVersion, Literal(int(name[3]), datatype=XSD.positiveInteger)))
                fy = re.search(r"FY ?(\d{4}) ?to ?(\d{4})", path, re.I)
                if fy:
                    b.g.add((edition, DCT.temporal, Literal(f"{fy[1]}-04-01/{fy[2]}-03-31")))
                editions[(series_path, key)] = edition
            edition = editions[(series_path, key)]
            site = site_of(path) if npg else None
            if npg and site is None:
                warn(f"{path}: no GSP group found in the path")
            prefix = path_of(edition) + (f"/{site}" if site else "")
            placed.append((sha, path, inner, container, part, profile, edition, prefix))

        # An inner zip belongs to an edition (and NPG site) only when every XML in it does;
        # a zip mixing several is part of the package alone.
        owners = {}
        for *_, container, _, _, edition, prefix in placed:
            if container is not None:
                owners.setdefault(container, set()).add((edition, prefix))
        zip_iris = {}
        for sha, path, inner, container, part, profile, edition, prefix in placed:
            holder = package
            if container is not None:
                if container not in zip_iris:
                    inner_zip, zip_name = zips[container], container.split("/", 1)[1]
                    if len(owners[container]) == 1:
                        zip_iris[container] = b.unique(f"{prefix}/zip")
                        zip_edition = edition
                    else:
                        warn(f"{container}: holds files of {len(owners[container])} editions or sites; "
                             "recorded as part of the package only")
                        zip_iris[container] = b.unique(f"{path_of(package)}/{slug(zip_name)}")
                        zip_edition = None
                    b.file(zip_iris[container], len(inner_zip), hashlib.sha256(inner_zip).hexdigest(), "zip",
                           edition=zip_edition, part_of=package, name=zip_name)
                holder = zip_iris[container]
            b.file(b.unique(f"{prefix}/{part}"), len(inner), sha, "xml", edition=edition, part_of=holder,
                   conforms=URIRef(profile), name=path.split("/", 1)[1] if "/" in path else path)
        if unclassified:
            warn(f"{h.name} ({area_path}): {unclassified} XML files without a readable LTDS profile or case, left in the package only")


# ── ENWL ECR: the edition known only by checksum, and its layout ──

def enwl_known_edition(b):
    old = Graph().parse(REPO / "editions/grid/uk/dno/enwl/ecr.ttl")
    for edition_old in old.subjects(RDF.type, DCAT.Dataset):
        published = parse_date(str(old.value(edition_old, DCT.modified)))
        edition = b.edition("uk/dno/enwl/ecr", day(published), day(published), published, None)
        dist = old.value(edition_old, DCAT.distribution)
        sha = str(old.value(old.value(dist, SPDX.checksum), SPDX.checksumValue))
        url = old.value(old.value(dist, PROV.wasDerivedFrom), DCAT.downloadURL)
        b.file(b.unique(f"uk/dno/enwl/ecr/{day(published)}/csv"), int(old.value(dist, DCAT.byteSize)), sha, "csv",
               edition=edition, conforms=ID["uk/dno/enwl/schemas/ecr-labels-1"], url=str(url))

    legacy = Graph().parse(REPO / "definitions/grid/uk/dno/enwl/schemas/ecr.ttl")
    old_schema = next(legacy.subjects(RDF.type, CSVW.Schema))
    s = ID["uk/dno/enwl/schemas/ecr-labels-1"]
    g = b.schemas
    g.add((s, RDF.type, CSVW.Schema))
    g.add((s, RDF.type, DCT.Standard))
    columns = []
    for old_column in Collection(legacy, legacy.value(old_schema, CSVW.column)):
        column = BNode()
        g.add((column, CSVW.titles, legacy.value(old_column, CSVW.titles)))
        subject = OLD_TO_NEW.get(legacy.value(old_column, DCT.subject))
        if subject:
            g.add((column, DCT.subject, subject))
        columns.append(column)
    head = BNode()
    Collection(g, head, columns)
    g.add((s, CSVW.column, head))


# ── Catalogue observations ────────────────────────────────────────

def build_observations(s3, bucket, since):
    data = Dataset()
    for prefix, ns in (("def", DEF), ("dcat", DCAT), ("dct", DCT), ("prov", PROV)):
        data.bind(prefix, ns)
    keys = []
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix="catalogue-history/observations/"):
        keys += [o["Key"] for o in page.get("Contents", [])]
    by_catalogue = {}
    for key in sorted(keys):
        record = json.loads(s3.get_object(Bucket=bucket, Key=key)["Body"].read())
        if record.get("status") == "success":
            by_catalogue.setdefault(record["catalog"].split("/id/grid/")[-1], []).append(record)
    for slug, records in by_catalogue.items():
        records.sort(key=lambda r: r["observed_at"])  # the baseline is the latest in time, whatever the key order
        before = [r for r in records if r["observed_at"] < since]
        for r in before[-1:] + [r for r in records if r["observed_at"] >= since]:
            snapshot = Graph()
            if "rdf" in (r.get("content_type") or ""):
                try:
                    body = s3.get_object(Bucket=bucket, Key="catalogue-history/" + r["artifact_path"])["Body"].read()
                    snapshot.parse(data=body, format="xml")
                except Exception as e:  # one unreadable snapshot must not stop the build
                    warn(f"{slug} observation {r['observed_at']}: snapshot not read ({type(e).__name__}: {e}); left out")
                    continue
            stamp = datetime.fromisoformat(r["observed_at"]).strftime("%Y%m%dT%H%M%SZ")
            obs = ID[f"{slug}/observations/{stamp}"]
            data.add((obs, RDF.type, DEF.CatalogueObservation))
            data.add((obs, DEF.ofCatalogue, ID[slug]))
            data.add((obs, PROV.generatedAtTime, parse_date(r["observed_at"])))
            graph = data.graph(obs)
            listed = set(snapshot.subject_objects(DCAT.dataset))
            for c, d in listed:
                graph.add((c, DCAT.dataset, d))
                for m in snapshot.objects(d, DCT.modified):
                    graph.add((d, DCT.modified, m))
            if not listed:
                for iri in r.get("dataset_iris", []):
                    graph.add((URIRef(r["source_url"]), DCAT.dataset, URIRef(iri)))
    return data


# ── Bucket ────────────────────────────────────────────────────────

def bucket_client():
    import boto3
    from botocore.config import Config
    from dotenv import dotenv_values
    env = dotenv_values(REPO / ".env")
    url = env["BUCKET_URL"] if "://" in env["BUCKET_URL"] else "https://" + env["BUCKET_URL"]
    s3 = boto3.client("s3", endpoint_url=url, region_name=env.get("BUCKET_REGION", "fsn1"),
                      aws_access_key_id=env["BUCKET_ACCESS_KEY"], aws_secret_access_key=env["BUCKET_SECRET_KEY"],
                      config=Config(s3={"addressing_style": "path"}, request_checksum_calculation="when_required",
                                    response_checksum_validation="when_required"))
    return s3, env.get("BUCKET_NAME", "busbar")


def archive(held, file_of, private, s3, bucket, upload):
    from botocore.exceptions import ClientError
    stamp = Literal(NOW.isoformat().replace("+00:00", "Z"), datatype=XSD.dateTime)

    def copy(iri, archive_id, location, verified):
        c = BNode()
        private.add((c, RDF.type, DEF.Copy))
        private.add((c, DEF["of"], iri))
        private.add((c, DEF["in"], ID[archive_id]))
        private.add((c, DEF.location, Literal(location)))
        if verified:
            private.add((c, DEF.verifiedAt, stamp))

    uploaded = 0
    for sha, h in held.items():
        iri = ID[file_of[sha]]
        for root, path in h.tour:
            copy(iri, "archives/tour", f"{root}/{path}", True)  # hashed when collected
        key = f"{ARCHIVE}{sha}.{h.ext}"
        data = None
        try:
            etag = s3.head_object(Bucket=bucket, Key=key)["ETag"].strip('"')
        except ClientError:
            etag = None
        if etag is None and upload:
            data = h.read(s3, bucket)
            if hashlib.sha256(data).hexdigest() != sha:
                warn(f"bytes of {h.name} do not match {sha}; not uploaded")
                continue
            metadata = {"sha256": sha, "original-filename": h.name.encode("ascii", "replace").decode()}
            if h.url:
                metadata["source-url"] = h.url
            s3.put_object(Bucket=bucket, Key=key, Body=data, Metadata=metadata,
                          ContentType=MEDIA.get(h.ext, "application/octet-stream"))
            etag = s3.head_object(Bucket=bucket, Key=key)["ETag"].strip('"')
            uploaded += 1
        if etag is None:
            continue
        data = data if data is not None else h.read(s3, bucket)
        verified = hashlib.md5(data).hexdigest() == etag and hashlib.sha256(data).hexdigest() == sha
        if not verified:
            warn(f"bucket object {key} does not match {h.name}")
        copy(iri, "archives/bucket", f"s3://{bucket}/{key}", verified)
    print(f"  uploaded {uploaded}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--upload", action="store_true")
    parser.add_argument("--observations-since", default="2026-12-07T00:00:00+00:00")
    args = parser.parse_args()

    sources = Graph().parse(REPO / "model" / "sources.ttl")
    s3, bucket = bucket_client()
    print("Collecting")
    held = collect(sources, s3, bucket)
    reject_dates(held, sources)

    print("Building")
    b = Builder()
    file_of = {}
    for h, path in build_files(b, [h for h in held.values() if h.kind in ("table", "document")], s3, bucket):
        file_of[h.sha] = path
    for h, path in build_cim(b, [h for h in held.values() if h.kind == "ltds-cim"], s3, bucket):
        file_of[h.sha] = path
    enwl_known_edition(b)
    b.chain()

    print("Archiving")
    private = Graph()
    private.bind("def", DEF)
    archive(held, file_of, private, s3, bucket, args.upload)
    print("Catalogue observations")
    observations = build_observations(s3, bucket, args.observations_since)

    (OUT / "private").mkdir(parents=True, exist_ok=True)
    note = f"# Generated by model/build.py on {NOW.date()}. Do not edit.\n"
    for graph, name in ((b.g, "documents.ttl"), (b.schemas, "schemas.ttl"), (private, "private/copies.ttl")):
        (OUT / name).write_text(note + graph.serialize(format="turtle", base=str(ID)))
    (OUT / "observations.trig").write_text(note + observations.serialize(format="trig", base=str(ID)))
    report = {"files held": len(held), "series": len(set(b.g.subjects(RDF.type, DCAT.DatasetSeries))),
              "editions": len(set(b.g.subjects(RDF.type, DCAT.Dataset))),
              "profiles": sorted(b.profiles), "observations since": args.observations_since,
              "warnings": warnings}
    (OUT / "build-report.json").write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "warnings"}, indent=1), f"\n{len(warnings)} warnings")


if __name__ == "__main__":
    main()
