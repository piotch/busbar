from contextlib import redirect_stdout
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import warnings
from zipfile import ZipFile
from io import BytesIO, StringIO
import sys

# The runner lives in the repository, not the package: import it from the checkout.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from conformance.ltds import profile_sets, recorded, run  # noqa: E402


def xml(profile, version=None):
    iri = version or run.PROFILES[profile]["iri"]
    return f'''<r:RDF xmlns:r="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
       xmlns:m="http://iec.ch/TC57/61970-552/ModelDescription/1#">
       <m:FullModel><m:Model.profile r:resource="{iri}"/></m:FullModel></r:RDF>'''.encode()


def archive(members):
    data = BytesIO()
    with ZipFile(data, "w") as zip_file:
        for name, content in members:
            zip_file.writestr(name, content)
    return data.getvalue()


class RecordedTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.package = root / "case.zip"
        self.document = root / "notes.pdf"
        self.document.write_bytes(b"pinned notes")
        self.eq = ("case/source_EQ.xml", xml("EQ"))
        self.syscap = ("case/source_capacity.xml", xml("SYSCAP"))
        self.release = root / "local-release"

    def pins(self, actual, expected=None):
        case = archive(actual)
        package = archive([("archive/case.zip", case)])
        self.package.write_bytes(package)
        return {"id": "test", "edition": "2026-05", "kind": "system-capacity-existing",
                "package": {"sha256": recorded.digest(package)},
                "case": {"path": "archive/case.zip", "sha256": recorded.digest(case)},
                "members": {p: {"path": path, "sha256": recorded.digest(data)}
                            for p, (path, data) in zip(("EQ", "SYSCAP"), expected or actual)},
                "applicability": {"bundle": recorded.BUNDLE, "document": {
                    "url": "https://example.test/notes.pdf", "locator": "§1",
                    "sha256": recorded.digest(self.document.read_bytes())}}}

    def test_absent_and_incomplete_are_distinct_and_never_invoke_engine(self):
        pins = self.pins([self.eq], [self.eq, self.syscap])
        with patch.object(run, "invoke") as engine:
            self.assertEqual(recorded.inspect(pins, self.package)["outcome"], "incomplete")
            self.package.unlink()
            self.assertEqual(recorded.inspect(pins, self.package)["outcome"], "unavailable")
            engine.assert_not_called()

    def test_unexpected_xml_is_not_present_exactly_once(self):
        pins = self.pins([self.eq, self.syscap, ("case/extra.xml", xml("EQ"))], [self.eq, self.syscap])
        result = recorded.inspect(pins, self.package)
        self.assertEqual((result["presence"], result["outcome"]), ("fail", "incomplete"))
        self.assertIn("case/extra.xml", result["reason"])

    def test_missing_case_in_pinned_package_is_a_manifest_error(self):
        pins = self.pins([self.eq, self.syscap])
        pins["case"]["path"] = "archive/other.zip"
        with self.assertRaisesRegex(ValueError, "found 0"):
            recorded.inspect(pins, self.package)

    def test_case_is_named_by_its_publisher_file(self):
        pins = self.pins([self.eq, self.syscap])
        self.assertEqual(recorded.case_title(pins), "case.zip")
        del pins["case"]["path"]
        pins["package"]["url"] = "https://example.test/download/ltds_case_v1.zip"
        self.assertEqual(recorded.case_title(pins), "ltds_case_v1.zip")

    def test_duplicate_profile_is_not_present_exactly_once(self):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            pins = self.pins([self.eq, self.eq, self.syscap], [self.eq, self.syscap])
        self.assertEqual(recorded.inspect(pins, self.package)["outcome"], "incomplete")

    def test_matching_headers_without_document_are_not_validated(self):
        pins = self.pins([self.eq, self.syscap])
        with patch.object(run, "invoke") as engine:
            result = recorded.inspect(pins, self.package, release=self.release)
            self.assertEqual((result["presence"], result["outcome"]), ("pass", "not-validated"))
            engine.assert_not_called()

    def test_mismatch_precedes_document_and_engine(self):
        candidate = (self.eq[0], xml("EQ", run.LTDS + "Equipment/7.0"))
        pins = self.pins([candidate, self.syscap])
        with patch.object(run, "invoke") as engine:
            result = recorded.inspect(pins, self.package, self.document, self.release)
            self.assertEqual((result["presence"], result["outcome"]), ("pass", "not-validated"))
            self.assertIn("version mismatch", result["profiles"]["EQ"]["error"])
            engine.assert_not_called()

    def test_saved_case_uses_original_hashes_and_keeps_bad_payload_distinct(self):
        pins = self.pins([self.eq, self.syscap])
        rows = [{"severity": "Violation", "shape": "urn:eq", "objects": 1, "results": 1}]
        with patch.object(run, "invoke", return_value=("engine", [dict(profile="EQ", validated=True, rows=rows),
                              dict(profile="SYSCAP", validated=True, rows=[])])) as engine:
            result = recorded.inspect(pins, self.package, self.document, self.release)
            self.assertEqual(result["outcome"], "fail")
            self.assertEqual(result["profiles"]["SYSCAP"]["outcome"], "pass")
            self.assertEqual(engine.call_args.args[:2], ("case.zip", pins["case"]["sha256"]))
        self.package.write_bytes(b"different package")
        with self.assertRaisesRegex(ValueError, "Package SHA-256"):
            recorded.inspect(pins, self.package, self.document, self.release)

    def test_supported_module_entry_point_help(self):
        result = subprocess.run([sys.executable, "-m", "conformance.ltds.recorded", "--help"],
                                cwd=Path(__file__).resolve().parents[1],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        for option in ("--package", "--document", "--release", "--native-output"):
            self.assertIn(option, result.stdout)
        self.assertNotIn("--write-edition", result.stdout)

    def test_cli_preflight_json_and_exit_status_without_jena(self):
        pins = self.pins([self.eq, self.syscap])
        manifest = self.package.parent / "case.json"
        manifest.write_text(json.dumps(pins))
        args = ["recorded", str(manifest), "--package", str(self.package),
                "--document", str(self.document)]
        output = StringIO()
        with patch.object(sys, "argv", args), patch.object(run, "invoke") as engine, redirect_stdout(output):
            self.assertEqual(recorded.main(), 2)
        engine.assert_not_called()
        report = json.loads(output.getvalue())
        self.assertEqual((report["presence"], report["outcome"]), ("pass", "not-validated"))
        self.assertIn("Local rules not supplied", report["reason"])
        self.assertFalse((self.package.parent / "assessment.ttl").exists())

    def test_inventory_reads_profile_sets_from_nested_case(self):
        content = archive([("nested.zip", archive([self.eq, self.syscap])), self.eq])
        with ZipFile(BytesIO(content)) as package:
            self.assertEqual(profile_sets.observed_profile_sets(package),
                             {("Equipment/8.0",), ("Equipment/8.0", "SYSCAP/6.0")})
