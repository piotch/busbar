"""Bring new files from Tour into Busbar.

Tour is a separate project that downloads publishers' files. Busbar does not read it:
the model's build reads model/files.ttl and the bucket only. This script is the one
bridge. For each Tour inventory item named in ops/tour-items.ttl, it finds the files
Tour downloaded that model/files.ttl does not list yet. With --apply, it stores each in
the bucket under archive/sha256/<sha256>.<ext>, checks the stored copy (MD5 ETag and
SHA-256) and adds the file to model/files.ttl. Without --apply it only reports.

    uv run --extra s3 python ops/tour_import.py [--apply] [--tour ../tour]

Then rebuild: uv run --extra s3 python model/build.py
"""
import argparse
import hashlib
import sqlite3
import sys
from pathlib import Path, PurePosixPath
from urllib.parse import quote

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.namespace import DCTERMS as DCT, XSD

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "model"))
from build import ARCHIVE, DCAT, DEF, ID, MEDIA, SPDX, bucket_client, checksum_of, day, parse_date, path_of  # noqa: E402

FILES = REPO / "model" / "files.ttl"
ITEMS = REPO / "ops" / "tour-items.ttl"

HEADER = """# Every file we hold (def:archiveFile) or know by checksum only (def:knownFile), under
# its series. Read by model/build.py; the series themselves are in model/series.ttl.
# A held file's bytes are in the bucket archive at archive/sha256/<sha256>.<ext>.
#
# Add files with ops/tour_import.py, or by hand. Rewritten in this order by that script.

@base <https://busbar.example/id/> .
@prefix dcat: <http://www.w3.org/ns/dcat#> .
@prefix dct:  <http://purl.org/dc/terms/> .
@prefix def:  <https://busbar.example/def#> .
@prefix spdx: <http://spdx.org/rdf/terms#> .
@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .
"""


# ── model/files.ttl, read and written ─────────────────────────────

def read_files(path=FILES):
    """Records for every file listed: dicts with series, sha, size, media and the rest."""
    g = Graph().parse(path)
    records = []
    for prop, kind in ((DEF.archiveFile, "held"), (DEF.knownFile, "known")):
        for s, f in g.subject_objects(prop):
            r = {"kind": kind, "series": path_of(s), "sha": checksum_of(g, f), "size": int(g.value(f, DCAT.byteSize)),
                 "media": str(g.value(f, DCAT.mediaType)), "name": g.value(f, DCT.identifier),
                 "first_seen": g.value(f, DEF.firstSeen), "issued": g.value(f, DCT.issued),
                 "url": g.value(f, DCAT.downloadURL), "header": None}
            if g.value(f, DEF.header) is not None:
                r["header"] = [str(h) for h in Collection(g, g.value(f, DEF.header))]
            records.append({k: (str(v) if isinstance(v, (Literal, URIRef)) and k not in ("issued",) else v)
                            for k, v in r.items()})
    return records


def q(text):
    return '"' + str(text).replace("\\", "\\\\").replace('"', '\\"') + '"'


def typed(literal):
    kind = "dateTime" if literal.datatype == XSD.dateTime else "date"
    return f"{q(literal)}^^xsd:{kind}"


def iri(text):
    if any(c in text for c in ' <>"{}|^`\\'):
        raise ValueError(f"not an IRI: {text}")
    return f"<{text}>"


def write_files(records, path=FILES):
    out = [HEADER]
    by_series = {}
    for r in records:
        by_series.setdefault(r["series"], []).append(r)
    for series in sorted(by_series):
        blocks = []
        for r in sorted(by_series[series], key=lambda r: (r["kind"], r["name"] or "", r["sha"])):
            parts = []
            if r["name"]:
                parts.append(f"dct:identifier {q(r['name'])}")
            parts += [f"dcat:mediaType {q(r['media'])}", f"dcat:byteSize {r['size']}",
                      f"spdx:checksum [ spdx:algorithm spdx:checksumAlgorithm_sha256 ; spdx:checksumValue {q(r['sha'])} ]"]
            if r["first_seen"]:
                parts.append(f"def:firstSeen \"{r['first_seen']}\"^^xsd:date")
            if r["issued"] is not None:
                parts.append(f"dct:issued {typed(r['issued'])}")
            if r["url"]:
                parts.append(f"dcat:downloadURL {iri(r['url'])}")
            if r["header"]:
                parts.append("def:header (\n" + "\n".join(f"            {q(h)}" for h in r["header"]) + "\n        )")
            prop = "def:archiveFile" if r["kind"] == "held" else "def:knownFile"
            blocks.append(f"    {prop} [\n        " + " ;\n        ".join(parts) + "\n    ]")
        out.append(f"<{series}>\n" + " ;\n".join(blocks) + " .\n")
    path.write_text("\n".join(out))


# ── Tour ──────────────────────────────────────────────────────────

def from_tour(tour, items):
    """Every file Tour downloaded for the items, as records, merged by checksum."""
    roots = [tour / "data", tour / "backend" / "data"]
    con = sqlite3.connect(f"file:{tour / 'backend' / 'db.sqlite3'}?mode=ro", uri=True)
    found = {}
    for s, key in sorted(items.subject_objects(DCT.source)):
        rows = con.execute(
            "select f.file, f.original_filename, f.date_modified, f.downloaded_at, f.file_url "
            "from inventory_inventoryfile f join inventory_inventoryitem i on f.item_id = i.id "
            "where i.key = ? and f.download_status = 'success'", (str(key),)).fetchall()
        for path, name, modified, downloaded, url in rows:
            if not downloaded:
                print(f"  ! {path}: Tour has no download time, so no first-seen date; skipped")
                continue
            local = next((r / path for r in roots if (r / path).is_file()), None)
            if local is None:
                print(f"  ! Tour file missing on disk: {path}")
                continue
            data = local.read_bytes()
            sha = hashlib.sha256(data).hexdigest()
            published = parse_date(modified)
            if published is not None and url is None and day(published) == downloaded[:10]:
                published = None  # manual upload: its "publisher date" is the upload date
            name = name or PurePosixPath(path).name
            ext = PurePosixPath(name).suffix.lstrip(".").lower() or PurePosixPath(path).suffix.lstrip(".").lower()
            if ext not in MEDIA:
                print(f"  ! {name}: unknown file type {ext!r}; skipped")
                continue
            r = {"kind": "held", "series": path_of(s), "sha": sha, "size": len(data), "media": MEDIA[ext],
                 "name": name, "first_seen": downloaded[:10], "issued": published, "url": url, "header": None,
                 "ext": ext, "local": local}
            if sha in found:
                known = found[sha]
                if known["series"] != r["series"]:
                    print(f"  ! {name}: same bytes under {known['series']} and {r['series']}; kept {known['series']}")
                known["first_seen"] = min(known["first_seen"], r["first_seen"])
                known["issued"] = known["issued"] if known["issued"] is not None else r["issued"]
                known["url"] = known["url"] or r["url"]
            else:
                found[sha] = r
    return found


def store(s3, bucket, r):
    """Put a file in the bucket archive unless it is there, then check the stored copy."""
    from botocore.exceptions import ClientError
    key = f"{ARCHIVE}{r['sha']}.{r['ext']}"
    data = r["local"].read_bytes()
    try:
        s3.head_object(Bucket=bucket, Key=key)
    except ClientError:
        metadata = {"sha256": r["sha"], "original-filename": r["name"].encode("ascii", "replace").decode()}
        if r["url"]:
            metadata["source-url"] = r["url"]
        s3.put_object(Bucket=bucket, Key=key, Body=data, Metadata=metadata, ContentType=r["media"])
    etag = s3.head_object(Bucket=bucket, Key=key)["ETag"].strip('"')
    stored = s3.get_object(Bucket=bucket, Key=key)["Body"].read()
    # A multipart upload's ETag ("<md5>-N") is not an MD5: the SHA-256 of the stored bytes decides.
    if ("-" not in etag and hashlib.md5(data).hexdigest() != etag) or hashlib.sha256(stored).hexdigest() != r["sha"]:
        raise RuntimeError(f"stored copy of {r['name']} does not match ({key})")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tour", type=Path, default=REPO.parent / "tour")
    parser.add_argument("--files", type=Path, default=FILES, help=argparse.SUPPRESS)
    parser.add_argument("--apply", action="store_true", help="store new files in the bucket and add them to files.ttl")
    args = parser.parse_args()

    records = read_files(args.files)
    listed = {r["sha"] for r in records}
    new = [r for sha, r in from_tour(args.tour, Graph().parse(ITEMS)).items() if sha not in listed]
    for r in sorted(new, key=lambda r: (r["series"], r["name"])):
        print(f"  new: {r['series']}  {r['name']}  ({r['size']:,} bytes, first seen {r['first_seen']})")
    print(f"{len(new)} new files")
    if not new or not args.apply:
        return
    s3, bucket = bucket_client()
    stored = []
    for r in new:
        if r["url"]:
            r["url"] = quote(r["url"], safe=":/?#[]@!$&'()*+,;=%~")  # e.g. a space in a publisher's URL
        try:
            store(s3, bucket, r)
        except Exception as e:  # one file must not keep the others out of files.ttl
            print(f"  ! {r['name']}: not stored ({type(e).__name__}: {e}); left out of files.ttl")
            continue
        stored.append(r)
    write_files(records + stored, args.files)
    print(f"stored {len(stored)} of {len(new)} files in the bucket and added them to {args.files.relative_to(REPO)}")


if __name__ == "__main__":
    main()
