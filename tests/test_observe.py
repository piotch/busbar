import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from busbar import observe


class ObserveTests(unittest.TestCase):
    def run_pipeline(self, root, failures=()):
        calls = []

        def execute(command):
            args = command[3:]
            name = (" ".join(args[:2]) if args[0] == "bucket" else args[0])
            calls.append((name, args))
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
                "bucket pull", "capture-all", "bucket push", "build-observations",
                "build-ontology", "bucket publish"])
            self.assertIn(str(root / "captures"), calls[1][1])
            self.assertIn(str(root / "build/test-run/capture-summary.json"), calls[1][1])
            self.assertIn("test-run", calls[-1][1])
            self.assertEqual(events[-1]["status"], "success")
            with self.assertRaises(FileExistsError):
                self.run_pipeline(root)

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

    def test_failed_acquisition_still_archives_and_exports_but_never_publishes(self):
        with tempfile.TemporaryDirectory() as directory:
            result, calls, events = self.run_pipeline(directory, {"capture-all"})
            self.assertEqual(result, 1)
            self.assertIn("bucket push", [name for name, _ in calls])
            self.assertIn("build-observations", [name for name, _ in calls])
            self.assertNotIn("bucket publish", [name for name, _ in calls])
            self.assertEqual(events[-1]["status"], "failed")

    def test_storage_or_export_failures_cannot_publish(self):
        for failed in ["bucket pull", "bucket push", "build-observations", "build-ontology", "bucket publish"]:
            with self.subTest(failed=failed), tempfile.TemporaryDirectory() as directory:
                result, calls, events = self.run_pipeline(directory, {failed})
                self.assertEqual(result, 1)
                self.assertEqual(events[-1]["status"], "failed")
                if failed == "bucket pull":
                    self.assertEqual([name for name, _ in calls], ["bucket pull"])
                if failed != "bucket publish":
                    self.assertNotIn("bucket publish", [name for name, _ in calls])

    def test_invalid_run_id_cannot_escape_build_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                observe.run(directory, "../escape")
