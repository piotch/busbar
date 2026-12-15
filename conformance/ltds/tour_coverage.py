"""Inventory Tour's current original CIM files (SQLite read-only, no network)."""
import argparse
from collections import defaultdict
import csv
from io import BytesIO
from pathlib import Path, PurePosixPath
import sqlite3
import sys
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from .run import LTDS, read_profile_header, sha256

CURRENT = """
SELECT i.key, f.original_filename, f.date_modified, f.file, f.file_hash
FROM inventory_inventoryitem i
LEFT JOIN inventory_inventoryfile f ON f.item_id = i.id AND f.is_current = 1
WHERE i.key LIKE '%/cim' ORDER BY i.key
"""
COLUMNS = ("inventory_key", "original_filename", "source_modified", "sha256", "original_status", "observed_profile_sets")


def observed_profile_sets(archive, nested=True):
    """Enumerate observed sets, not cases: these can be duplicate representations."""
    groups = defaultdict(set)
    sets = set()
    for member in archive.infolist():
        if member.is_dir():
            continue
        path = PurePosixPath(member.filename)
        if path.suffix.lower() == ".xml":
            try:
                with archive.open(member) as source:
                    declarations = read_profile_header(source)
            except (ParseError, StopIteration):
                declarations = set()
            groups[path.parent].update(iri.removeprefix(LTDS) for iri in declarations or {"unidentified"})
        elif nested and path.suffix.lower() == ".zip":
            with ZipFile(BytesIO(archive.read(member))) as case:
                sets.update(observed_profile_sets(case, nested=False))
    return sets | {tuple(sorted(profiles)) for profiles in groups.values()}


def inventory(tour):
    root = (tour / "data").resolve()
    database = (tour / "backend/db.sqlite3").resolve()
    db = sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)
    try:
        source_rows = db.execute(CURRENT).fetchall()
    finally:
        db.close()
    for key, filename, modified, location, expected in source_rows:
        path = (root / location).resolve() if location else None
        profiles = set()
        if path is None or not path.is_relative_to(root) or not path.is_file():
            status = "unavailable"
        elif not expected or sha256(path) != expected:
            status = "checksum-unverified"
        else:
            status = "checksum-verified"
            try:
                with ZipFile(path) as package:
                    profiles = observed_profile_sets(package)
            except (BadZipFile, OSError):
                status = "archive-unreadable"
        yield (key, filename, modified, expected, status, "; ".join(" + ".join(group) for group in sorted(profiles)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tour", type=Path, required=True)
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows(inventory(args.tour))


if __name__ == "__main__":
    main()
