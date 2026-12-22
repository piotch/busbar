"""Build the real Busbar graph from everything we hold.

Reads model/series.ttl (the series and how to read their files), model/files.ttl (every
file we hold or know by checksum), the held files' bytes from the bucket archive, and
the catalogue observations the VM job stores under catalogue-history/. Nothing else:
new files are added to files.ttl and the archive first (ops/tour_import.py does this
for files Tour downloaded).

Writes model/data/{documents.ttl, schemas.ttl, observations.trig, catalogues.trig, private/copies.ttl,
build-report.json}. Files read from the bucket are cached, checked by checksum, in
model/data/private/cache/.

    uv run --extra s3 python model/build.py
"""
import argparse
import csv
import hashlib
import io
import json
import logging
import re
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from rdflib import BNode, Dataset, Graph, Literal, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.namespace import DCTERMS as DCT, PROV, RDF, XSD

from busbar import identifiers  # catalogue IRIs, including those observations recorded under a former base

logging.getLogger("rdflib").setLevel(logging.ERROR)  # publishers' DCAT holds malformed IRIs we do not keep

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "model" / "data"
CACHE = OUT / "private" / "cache"
ARCHIVE = "archive/sha256/"

ID = Namespace("https://busbar.example/id/")
DEF = Namespace("https://busbar.example/def#")
DCAT = Namespace("http://www.w3.org/ns/dcat#")  # rdflib's closed DCAT namespace lacks DCAT 3 terms
CSVW = Namespace("http://www.w3.org/ns/csvw#")
SPDX = Namespace("http://spdx.org/rdf/terms#")
NOW = datetime.now(timezone.utc).replace(microsecond=0)
KIND = {DEF.table: "table", DEF.document: "document", DEF.cimPackages: "ltds-cim"}  # def:kind in series.ttl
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

# ECR columns whose meaning we know (model/ecr-columns.ttl), matched on letters and digits
# only, so "customer_name" and "Customer Name " are one column. Applied to ECR series only.


def column_key(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def ecr_columns():
    """Column name key -> the statements to add to a column of that name."""
    g = Graph().parse(REPO / "model" / "ecr-columns.ttl")
    return {column_key(str(g.value(c, CSVW.name))): [(p, o) for p, o in g.predicate_objects(c) if p not in (RDF.type, CSVW.name)]
            for c in g.subjects(RDF.type, CSVW.Column)}


ECR_COLUMNS = ecr_columns()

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
    """One file we hold: identified by its bytes, stored in the bucket archive."""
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

    def read(self, s3, bucket, fresh=False):
        """The file's bytes: from the local cache, else (or when fresh) from the bucket. Always checked."""
        cached = CACHE / f"{self.sha}.{self.ext}"
        if cached.is_file() and not fresh:
            data = cached.read_bytes()
            if hashlib.sha256(data).hexdigest() == self.sha:
                return data
        data = s3.get_object(Bucket=bucket, Key=f"{ARCHIVE}{self.sha}.{self.ext}")["Body"].read()
        if hashlib.sha256(data).hexdigest() != self.sha:
            raise ValueError(f"bucket bytes of {self.name} do not match its checksum {self.sha}")
        CACHE.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(data)
        return data


EXT = {media: ext for ext, media in MEDIA.items()}


def collect(series, files):
    """Every file listed with def:archiveFile in model/files.ttl, with its series' kind and title."""
    held = {}
    for s, f in sorted(files.subject_objects(DEF.archiveFile), key=lambda x: (str(x[0]), checksum_of(files, x[1]))):
        path = path_of(s)
        if series.value(s, DEF.kind) is None:
            warn(f"files.ttl lists files under {path}, which series.ttl does not describe")
            continue
        if files.value(f, DEF.firstSeen) is None:
            warn(f"{files.value(f, DCT.identifier)} ({path}): no def:firstSeen in files.ttl; left out")
            continue
        issued = files.value(f, DCT.issued)
        h = Held(checksum_of(files, f), EXT[str(files.value(f, DCAT.mediaType))], str(files.value(f, DCT.identifier)),
                 int(files.value(f, DCAT.byteSize)), path, KIND[series.value(s, DEF.kind)], str(series.value(s, DCT.title)),
                 str(files.value(f, DEF.firstSeen)), parse_date(str(issued)) if issued is not None else None,
                 str(files.value(f, DCAT.downloadURL) or "") or None)
        if h.sha in held:
            warn(f"{h.name}: same bytes listed under {held[h.sha].series} and {path}; kept {held[h.sha].series}")
            continue
        held[h.sha] = h
    return held


def checksum_of(g, node):
    return str(g.value(g.value(node, SPDX.checksum), SPDX.checksumValue))


def reject_dates(held, series):
    """Publisher dates we know to be wrong (def:wrongIssued in model/series.ttl): use first-seen dates instead."""
    wrong = {(path_of(s), str(d)) for s, d in series.subject_objects(DEF.wrongIssued)}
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
        self.editions = {}   # series path -> [(date, natural key, iri)]
        self.by_key = {}     # (series path, key) -> edition, across packages and file lists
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
        self.editions.setdefault(series_path, []).append((date, natural(str(iri)), iri))
        self.by_key[(series_path, key)] = iri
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
            for p, o in ECR_COLUMNS.get(column_key(name), []) if series_path.endswith("/ecr") else []:
                g.add((column, p, o))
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


def natural(text):
    """A sort key that orders numbers by value: "...-v2" before "...-v10"."""
    return [(0, int(t), "") if t.isdigit() else (1, 0, t) for t in re.split(r"(\d+)", text) if t]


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
        for a, c in zip(ordered, ordered[1:]):
            if (str(a.published or ""), a.first_seen) == (str(c.published or ""), c.first_seen):
                warn(f"{c.name} ({c.series}, {day_key}): re-published with no time to order the copies by; "
                     "ordered by checksum, so which is latest may be wrong")
        result = [(day_key if i == 0 else f"{day_key}-{i + 1}", [h]) for i, h in enumerate(ordered)]
    result[-1][1].extend(companions)
    return result


def build_release(b, series, key, files, s3, bucket):
    # The edition's date: the most precise publisher date among its files, the earliest if several.
    dates = sorted((h.published for h in files if h.published is not None),
                   key=lambda d: (d.datatype != XSD.dateTime, str(d)))
    published = dates[0] if dates else None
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
    known = sorted(p for p in found if p.startswith(LTDS_PROFILE) and p[len(LTDS_PROFILE):].split("/")[0] in PART)
    return known[0] if len({p[len(LTDS_PROFILE):].split("/")[0] for p in known}) == 1 else None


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
        unclassified, placed = 0, []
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
            if (series_path, key) not in b.by_key:
                edition = b.edition(series_path, key, date, h.published, h.first_seen)
                if name:
                    b.g.add((edition, DEF.ltdsCycle, Literal(f"{name[1]}-{name[2]}")))
                    b.g.add((edition, DEF.ltdsVersion, Literal(int(name[3]), datatype=XSD.positiveInteger)))
                fy = re.search(r"FY ?(\d{4}) ?to ?(\d{4})", path, re.I)
                if fy:
                    b.g.add((edition, DCT.temporal, Literal(f"{fy[1]}-04-01/{fy[2]}-03-31")))
            edition = b.by_key[(series_path, key)]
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


# ── Files we know of but do not hold ───────────────────────────

def known_not_held(b, files, series_graph):
    """Files listed with def:knownFile in model/files.ttl: known by checksum and header, never archived."""
    for s, f in files.subject_objects(DEF.knownFile):
        series = path_of(s)
        issued = files.value(f, DCT.issued)
        published = parse_date(str(issued)) if issued is not None else None
        if published is None:
            warn(f"files.ttl lists a known file under {series} without a readable dct:issued; left out")
            continue
        if series_graph.value(s, DEF.kind) is None:
            warn(f"files.ttl lists a known file under {series}, which series.ttl does not describe; left out")
            continue
        b.series(series, str(series_graph.value(s, DCT.title)), KIND[series_graph.value(s, DEF.kind)])
        ext = EXT[str(files.value(f, DCAT.mediaType))]
        key = day(published)
        edition = b.by_key.get((series, key)) or b.edition(series, key, key, published, None)
        header = [str(h) for h in Collection(files, files.value(f, DEF.header))]
        conforms = b.schema(series, header) if ext == "csv" else None
        b.file(b.unique(f"{path_of(edition)}/{ext}"), int(files.value(f, DCAT.byteSize)), checksum_of(files, f), ext,
               edition=edition, conforms=conforms, url=str(files.value(f, DCAT.downloadURL)))


# ── Where series are listed in their publishers' catalogues ──────

def sources(b, series):
    """dct:source from series.ttl onto the built series: the same series, or for LTDS CIM
    each case series the build made under the licence-area entry."""
    built = set(b.g.subjects(RDF.type, DCAT.DatasetSeries))
    for s, source in series.subject_objects(DCT.source):
        targets = [s] if s in built else [x for x in built if str(x).startswith(f"{s}/")]
        if not targets:
            warn(f"series.ttl gives a source for {path_of(s)}, which has no files")
        for t in targets:
            b.g.add((t, DCT.source, source))


# ── Catalogue observations ────────────────────────────────────────

def capture_records(s3, bucket):
    """The successful catalogue captures in the bucket, per catalogue path, oldest first."""
    keys = []
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix="catalogue-history/observations/"):
        keys += [o["Key"] for o in page.get("Contents", [])]
    by_catalogue = {}
    for key in sorted(keys):
        record = json.loads(s3.get_object(Bucket=bucket, Key=key)["Body"].read())
        if record.get("status") != "success":
            continue
        try:
            path = identifiers.path_of(record["catalog"])
        except ValueError:
            warn(f"{key}: catalogue {record['catalog']} is not a Busbar identifier; capture left out")
            continue
        by_catalogue.setdefault(path, []).append(record)
    for records in by_catalogue.values():
        records.sort(key=lambda r: r["observed_at"])  # by time, whatever the key order
    return by_catalogue


def listing(s3, bucket, r):
    """What one capture listed: (catalogue, dataset) pairs, and the capture's own graph (empty if not RDF)."""
    snapshot = Graph()
    if "rdf" in (r.get("content_type") or ""):
        body = s3.get_object(Bucket=bucket, Key="catalogue-history/" + r["artifact_path"])["Body"].read()
        snapshot.parse(data=body, format="xml")
    listed = set(snapshot.subject_objects(DCAT.dataset))
    if not listed:
        listed = {(URIRef(r["source_url"]), URIRef(iri)) for iri in r.get("dataset_iris", [])}
    valid = {(c, d) for c, d in listed if writable(c) and writable(d)}
    if len(valid) < len(listed):
        warn(f"{r['catalog']} capture {r['observed_at']}: {len(listed) - len(valid)} malformed dataset IRIs left out")
    return valid, snapshot


def writable(term):
    """Whether rdflib can write the term: it refuses IRIs with spaces, braces and the like."""
    try:
        term.n3()
        return True
    except Exception:
        return False


def build_observations(by_catalogue, s3, bucket, since):
    data = Dataset()
    for prefix, ns in (("def", DEF), ("dcat", DCAT), ("dct", DCT), ("prov", PROV)):
        data.bind(prefix, ns)
    for slug, records in by_catalogue.items():
        before = [r for r in records if r["observed_at"] < since]
        for r in before[-1:] + [r for r in records if r["observed_at"] >= since]:
            try:
                listed, snapshot = listing(s3, bucket, r)
            except Exception as e:  # one unreadable snapshot must not stop the build
                warn(f"{slug} observation {r['observed_at']}: snapshot not read ({type(e).__name__}: {e}); left out")
                continue
            moment = datetime.fromisoformat(r["observed_at"])
            moment = (moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
            # To the second; the fraction is added only when another capture took that second.
            obs = ID[f"{slug}/observations/{moment.strftime('%Y%m%dT%H%M%SZ')}"]
            if (obs, RDF.type, DEF.CatalogueObservation) in data:
                obs = ID[f"{slug}/observations/{moment.strftime('%Y%m%dT%H%M%S.%fZ')}"]
            if (obs, RDF.type, DEF.CatalogueObservation) in data:
                warn(f"{slug} observation {r['observed_at']}: another capture has the same time; left out")
                continue
            data.add((obs, RDF.type, DEF.CatalogueObservation))
            data.add((obs, DEF.ofCatalogue, ID[slug]))
            data.add((obs, PROV.generatedAtTime, parse_date(r["observed_at"])))
            graph = data.graph(obs)
            for c, d in listed:
                graph.add((c, DCAT.dataset, d))
                for m in snapshot.objects(d, DCT.modified):
                    graph.add((d, DCT.modified, m))
    return data


def sorted_trig(data):
    """A Dataset as TriG, sorted by graph, subject, predicate and object, so a rebuild
    changes only what changed (rdflib writes graphs in a different order every run)."""
    nm = data.namespace_manager
    lines = [f"@prefix {p}: <{ns}> ." for p, ns in sorted(nm.namespaces()) if p in ("dcat", "dct", "def", "prov", "xsd")] + [""]

    def statements(triples, indent):
        out = []
        for subject in sorted({t[0] for t in triples}):
            parts = []
            for predicate in sorted({p for s2, p, _ in triples if s2 == subject}):
                objects = sorted(o.n3(nm) for s2, p, o in triples if s2 == subject and p == predicate)
                name = "a" if predicate == RDF.type else predicate.n3(nm)
                parts.append(f"{name} " + f",\n{indent}        ".join(objects))
            out.append(f"{indent}{subject.n3(nm)} " + f" ;\n{indent}    ".join(parts) + " .")
        return out

    lines += statements(list(data.default_graph), "") + [""]
    for graph in sorted((g for g in data.graphs() if g.identifier != data.default_graph.identifier), key=lambda g: g.identifier):
        if len(graph):
            lines += [f"{graph.identifier.n3(nm)} {{"] + statements(list(graph), "    ") + ["}", ""]
    return "\n".join(lines)


def latest_listings(by_catalogue, s3, bucket):
    """model/data/catalogues.trig: what each catalogue listed in its latest readable capture.
    One graph per catalogue, <catalogue>/latest, holding the publisher's statements; replaced
    on every build. Written by hand, sorted, so a rebuild changes only what changed."""
    lines = [f"@base <{ID}> .", "@prefix dcat: <http://www.w3.org/ns/dcat#> .", "@prefix dct: <http://purl.org/dc/terms/> .",
             "@prefix prov: <http://www.w3.org/ns/prov#> .", "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .", ""]
    for slug in sorted(by_catalogue):
        for r in reversed(by_catalogue[slug]):
            try:
                listed, _ = listing(s3, bucket, r)
                break
            except Exception as e:
                warn(f"{slug} capture {r['observed_at']}: not read ({type(e).__name__}: {e}); trying the one before")
        else:
            warn(f"{slug}: no readable capture; no listing written")
            continue
        graph = f"<{slug}/latest>"
        lines += [f"{graph} dct:isVersionOf <{slug}> ;",
                  f'    prov:generatedAtTime "{parse_date(r["observed_at"])}"^^xsd:dateTime .', "", f"{graph} {{"]
        for c in sorted({c for c, _ in listed}):
            datasets = sorted(d for c2, d in listed if c2 == c)
            lines.append(f"    {c.n3()} dcat:dataset\n        " + ",\n        ".join(d.n3() for d in datasets) + " .")
        lines += ["}", ""]
    return "\n".join(lines)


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


def archive(held, file_of, private, s3, bucket):
    """Record each file's bucket copy; verified when our SHA-256 matches, and the bucket's ETag
    too when it is a plain MD5 (a multipart upload's ETag, "<md5>-N", is not)."""
    from botocore.exceptions import ClientError
    stamp = Literal(NOW.isoformat().replace("+00:00", "Z"), datatype=XSD.dateTime)
    for sha, h in held.items():
        key = f"{ARCHIVE}{sha}.{h.ext}"
        try:
            etag = s3.head_object(Bucket=bucket, Key=key)["ETag"].strip('"')
        except ClientError:
            warn(f"{h.name} is listed in files.ttl but not in the bucket ({key})")
            continue
        try:
            # A plain ETag is the bucket's MD5 of its bytes, so comparing it checks the bucket copy
            # even when we read the cache. A multipart ETag is not: then read the bucket's bytes.
            multipart = "-" in etag
            data = h.read(s3, bucket, fresh=multipart)
            md5_ok = multipart or hashlib.md5(data).hexdigest() == etag
            verified = md5_ok and hashlib.sha256(data).hexdigest() == sha
        except Exception as e:  # e.g. the bucket's bytes do not match the checksum: a copy, not verified
            warn(f"{h.name}: bucket object {key} not read ({type(e).__name__}: {e})")
            verified = False
        else:
            if not verified:
                warn(f"bucket object {key} does not match {h.name}")
        c = BNode()
        private.add((c, RDF.type, DEF.Copy))
        private.add((c, DEF["of"], ID[file_of[sha]]))
        private.add((c, DEF["in"], ID["archives/bucket"]))
        private.add((c, DEF.location, Literal(f"s3://{bucket}/{key}")))
        if verified:
            private.add((c, DEF.verifiedAt, stamp))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--observations-since", default="2026-12-07T00:00:00+00:00")
    args = parser.parse_args()

    series = Graph().parse(REPO / "model" / "series.ttl")
    files = Graph().parse(REPO / "model" / "files.ttl")
    s3, bucket = bucket_client()
    held = collect(series, files)
    reject_dates(held, series)

    print("Building")
    b = Builder()
    file_of = {}
    for h, path in build_files(b, [h for h in held.values() if h.kind in ("table", "document")], s3, bucket):
        file_of[h.sha] = path
    for h, path in build_cim(b, [h for h in held.values() if h.kind == "ltds-cim"], s3, bucket):
        file_of[h.sha] = path
    known_not_held(b, files, series)
    sources(b, series)
    b.chain()

    print("Archiving")
    private = Graph()
    private.bind("def", DEF)
    archive(held, file_of, private, s3, bucket)
    print("Catalogue observations")
    captures = capture_records(s3, bucket)
    observations = build_observations(captures, s3, bucket, args.observations_since)
    listings = latest_listings(captures, s3, bucket)

    (OUT / "private").mkdir(parents=True, exist_ok=True)
    note = f"# Generated by model/build.py on {NOW.date()}. Do not edit.\n"
    for graph, name in ((b.g, "documents.ttl"), (b.schemas, "schemas.ttl"), (private, "private/copies.ttl")):
        (OUT / name).write_text(note + graph.serialize(format="turtle", base=str(ID)))
    (OUT / "observations.trig").write_text(note + sorted_trig(observations))
    (OUT / "catalogues.trig").write_text(note + listings)
    report = {"files held": len(held), "series": len(set(b.g.subjects(RDF.type, DCAT.DatasetSeries))),
              "editions": len(set(b.g.subjects(RDF.type, DCAT.Dataset))),
              "profiles": sorted(b.profiles), "observations since": args.observations_since,
              "warnings": warnings}
    (OUT / "build-report.json").write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "warnings"}, indent=1), f"\n{len(warnings)} warnings")


if __name__ == "__main__":
    main()
