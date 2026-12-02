import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from busbar import observe


class ObserveTests(unittest.TestCase):
    def run_pipeline(self, root, failures=(), errors=()):
        calls = []

        def execute(command):
            args = command[3:]
            name = (" ".join(args[:2]) if args[0] == "bucket" else args[0])
            calls.append((name, args))
            if name in errors:
                raise OSError("private subprocess details")
            return 1 if name in failures else 0

        output = io.StringIO()
        with patch.dict("os.environ", {"BUCKET_URL": "https://storage.example.invalid"}), contextlib.redirect_stdout(output):
            result = observe.run(root, "test-run", execute)
        events = [json.loads(line) for line in output.getvalue().splitlines()]
        return result, calls, events

    def test_success_preserves_sequence_and_uses_persistent_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            result, calls, events = self.run_pipeline(root)
            self.assertEqual(result, 0)
            self.assertEqual([name for name, _ in calls], [
                "bucket pull", "capture-all", "bucket push"])
            self.assertIn(str(root / "captures"), calls[1][1])
            self.assertIn(str(root / "build/test-run/capture-summary.json"), calls[1][1])
            self.assertEqual(events[-1]["outcomes"], {"restore": 0, "capture": 0, "archive": 0})
            self.assertEqual(events[-1]["status"], "success")
            self.assertEqual(events[-1]["summary"], str(root / "build/test-run/capture-summary.json"))
            self.assertFalse((root / "build/test-run/observations.trig").exists())
            self.assertFalse((root / "build/test-run/news-catalogues.owl").exists())
            with self.assertRaises(FileExistsError):
                self.run_pipeline(root)

    def test_collection_leaves_preexisting_exports_untouched(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            build = root / "build"
            build.mkdir()
            existing = [build / name for name in [
                "observations.trig", "news-catalogues.owl", "capture-summary.json"]]
            for path in existing:
                path.write_bytes(b"previous manual export")
            result, calls, _ = self.run_pipeline(root)
            self.assertEqual(result, 0)
            self.assertEqual([name for name, _ in calls], ["bucket pull", "capture-all", "bucket push"])
            for path in existing:
                self.assertEqual(path.read_bytes(), b"previous manual export")

    def test_symlinked_state_directory_uses_resolved_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            state = root / "state"
            state.mkdir()
            alias = root / "alias"
            alias.symlink_to(state, target_is_directory=True)
            result, calls, _ = self.run_pipeline(alias)
            self.assertEqual(result, 0)
            self.assertIn(str(state / "captures"), calls[1][1])
            self.assertIn(str(state / "build/test-run/capture-summary.json"), calls[1][1])

    def test_failed_acquisition_still_archives_and_reports_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            result, calls, events = self.run_pipeline(directory, {"capture-all"})
            self.assertEqual(result, 1)
            self.assertEqual([name for name, _ in calls], ["bucket pull", "capture-all", "bucket push"])
            self.assertEqual(events[-1]["outcomes"], {"restore": 0, "capture": 1, "archive": 0})
            self.assertEqual(events[-1]["status"], "failed")

    def test_storage_failures_report_incomplete_collection(self):
        for failed in ["bucket pull", "bucket push"]:
            with self.subTest(failed=failed), tempfile.TemporaryDirectory() as directory:
                result, calls, events = self.run_pipeline(directory, {failed})
                self.assertEqual(result, 1)
                self.assertEqual(events[-1]["status"], "failed")
                if failed == "bucket pull":
                    self.assertEqual([name for name, _ in calls], ["bucket pull"])
                else:
                    self.assertEqual([name for name, _ in calls], ["bucket pull", "capture-all", "bucket push"])

    def test_failed_capture_and_archive_preserve_both_outcomes(self):
        with tempfile.TemporaryDirectory() as directory:
            result, calls, events = self.run_pipeline(directory, {"capture-all", "bucket push"})
            self.assertEqual(result, 1)
            self.assertEqual([name for name, _ in calls], ["bucket pull", "capture-all", "bucket push"])
            self.assertEqual(events[-1]["outcomes"], {"restore": 0, "capture": 1, "archive": 1})

    def test_subprocess_start_failure_is_reported_without_private_details(self):
        for failed in ["bucket pull", "capture-all", "bucket push"]:
            with self.subTest(failed=failed), tempfile.TemporaryDirectory() as directory:
                result, calls, events = self.run_pipeline(directory, errors={failed})
                self.assertEqual(result, 1)
                self.assertEqual(events[-1]["status"], "failed")
                self.assertEqual([e["error_type"] for e in events if e["event"] == "stage_error"], ["OSError"])
                self.assertNotIn("private subprocess details", json.dumps(events))
                if failed == "capture-all":
                    self.assertEqual(calls[-1][0], "bucket push")

    def test_invalid_run_id_cannot_escape_build_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                observe.run(directory, "../escape")
