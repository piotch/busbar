"""The CIM profile sets a publisher package declares, read from its XML headers."""
from collections import defaultdict
from io import BytesIO
from pathlib import PurePosixPath
from zipfile import ZipFile

from busbar.cim_header import declared_profiles

from .run import LTDS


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
                    declarations = declared_profiles(source)
            except ValueError:
                declarations = []
            groups[path.parent].update(iri.removeprefix(LTDS) for iri in declarations or {"unidentified"})
        elif nested and path.suffix.lower() == ".zip":
            with ZipFile(BytesIO(archive.read(member))) as case:
                sets.update(observed_profile_sets(case, nested=False))
    return sets | {tuple(sorted(profiles)) for profiles in groups.values()}
