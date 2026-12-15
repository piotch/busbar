"""Check one recorded LTDS case without treating missing evidence as SHACL failure."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import sys
import tempfile
from zipfile import BadZipFile, ZipFile

from . import run

BUNDLE = "LTDS Grid Modelling v2-1-1"
REQUIRED = {"fault-level-existing": {"EQ", "SC", "SCR"},
            "system-capacity-existing": {"EQ", "SYSCAP"},
            "system-capacity-future-year-1": {"EQ", "SYSCAP"}}


def digest(content):
    return sha256(content).hexdigest()


def read_pinned(path, expected, label):
    content = path.read_bytes()
    if digest(content) != expected:
        raise ValueError(f"{label} SHA-256 does not match the recorded bytes")
    return content


def exact_member(archive, path):
    if not path or "\\" in path or any(p in {"", ".", ".."} for p in path.split("/")):
        raise ValueError("Archive paths must be exact, relative POSIX member names")
    entries = [entry for entry in archive.infolist() if entry.filename == path and not entry.is_dir()]
    if len(entries) != 1:
        raise ValueError(f"Expected one member at {path!r}; found {len(entries)}")
    return archive.read(entries[0])


def inspect(pins, package, document=None, release=None, native_output=None):
    kind = pins["kind"]
    entries = pins["members"]
    if kind not in REQUIRED or set(entries) != REQUIRED[kind]:
        raise ValueError("Manifest profiles do not match the required case type")
    paths = [entry["path"] for entry in entries.values()]
    if len(set(paths)) != len(paths) or len({PurePosixPath(path).parent for path in paths}) != 1:
        raise ValueError("Each profile must have a distinct member path in the same case directory")
    rules = pins.get("applicability") or {}
    report = {"id": pins["id"], "edition": pins["edition"], "kind": kind,
              "package": pins["package"], "case": pins["case"], "applicability": rules,
              "outcome": "not-validated", "profiles": {}}
    if not package.is_file():
        return dict(report, outcome="unavailable", presence="not-checked", reason="Original package not available")
    package_bytes = read_pinned(package, pins["package"]["sha256"], "Package")
    if case_path := pins["case"].get("path"):
        with ZipFile(BytesIO(package_bytes)) as archive:
            try:
                case = exact_member(archive, case_path)
            except ValueError as e:
                return dict(report, outcome="incomplete", presence="fail", reason=str(e))
    else:
        case = package_bytes
    if digest(case) != pins["case"]["sha256"]:
        raise ValueError("Case SHA-256 does not match the recorded bytes")
    with ZipFile(BytesIO(case)) as archive, tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        files = {}
        missing = []
        for profile, entry in sorted(entries.items()):
            try:
                data = exact_member(archive, entry["path"])
            except ValueError as e:
                missing.append(str(e))
                continue
            if digest(data) != entry["sha256"]:
                raise ValueError(f"{profile} SHA-256 does not match the recorded bytes")
            path = work / profile / PurePosixPath(entry["path"]).name
            path.parent.mkdir()
            path.write_bytes(data)
            files[profile] = path
        if missing:
            return dict(report, outcome="incomplete", presence="fail", reason="; ".join(missing))
        report["presence"] = "pass"
        checks = run.profile_preflight(files)
        for profile, check in checks.items():
            report["profiles"][profile] = dict(entries[profile], **check, outcome="not-validated")
        if any(check["error"] for check in checks.values()):
            return dict(report, reason="Profile headers do not match the candidate bundle")
        evidence = rules.get("document") or {}
        if rules.get("bundle") != BUNDLE or not all(evidence.get(k) for k in ("url", "sha256", "locator")):
            return dict(report, reason="Applicable bundle and pinned documentary evidence not recorded")
        if document is None or not document.is_file():
            return dict(report, reason="Pinned applicability document not available")
        read_pinned(document, evidence["sha256"], "Applicability document")
        if release is None:
            return dict(report, reason="Local rules not supplied; presence and version checks only")
        engine, results = run.invoke(pins["id"], pins["case"]["sha256"], files, checks,
                                     release, work, native_output or work / "reports")
    report["engine"] = engine
    release_entries = list(run.RELEASE.values())
    for profile in entries:
        release_entries.extend(run.PROFILES[profile][key] for key in ("shapes", "rdfs"))
    report["rules_files"] = {name: sha for name, sha in sorted(release_entries)}
    report["runner_sha256"] = run.sha256(Path(run.__file__))
    report["outcome"] = "pass" if all(run.profile_passes(r) for r in results) else "fail"
    for result in results:
        item = report["profiles"][result["profile"]]
        item["outcome"] = "pass" if run.profile_passes(result) else "fail"
        item["shape_results"] = sorted(result["rows"], key=lambda row: (row["severity"], row["shape"]))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--document", type=Path)
    parser.add_argument("--release", type=Path)
    parser.add_argument("--native-output", type=Path, help="Keep private raw reports and compact RDF locally")
    args = parser.parse_args()
    try:
        result = inspect(json.loads(args.manifest.read_text()), args.package, args.document,
                         args.release, args.native_output)
    except (OSError, ValueError, KeyError, BadZipFile) as e:
        parser.exit(1, f"Cannot verify recorded evidence: {e}\n")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["outcome"] in {"pass", "fail"} else 2


if __name__ == "__main__":
    sys.exit(main())
