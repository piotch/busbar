"""Run against both editable installs and wheels (including outside the checkout)."""
import contextlib
import hashlib
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import busbar
from busbar import capture_catalogue, cli, resources


class PackageTests(unittest.TestCase):
    def test_declarations_ship_with_the_package(self):
        graph, hashes = busbar.load_declarations()
        self.assertGreater(len(graph), 0)
        content = resources.catalogues_file().read_bytes()
        self.assertEqual(hashes, {"catalogues.ttl": hashlib.sha256(content).hexdigest()})

    def test_custom_declaration_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "catalogues.ttl"
            path.write_bytes(resources.catalogues_file().read_bytes())
            self.assertEqual(busbar.load_declarations()[1], busbar.load_declarations(path)[1])
            with self.assertRaises(FileNotFoundError):
                busbar.load_declarations(Path(directory) / "missing.ttl")

    def test_no_git_is_required(self):
        with patch.object(capture_catalogue.subprocess, "run", side_effect=FileNotFoundError):
            self.assertIsNone(capture_catalogue.git_revision())
        with patch.object(capture_catalogue, "source_root", return_value=None):
            self.assertIsNone(capture_catalogue.git_revision())

    def test_cli_validation_is_offline_and_creates_no_outputs(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                [sys.executable, "-m", "busbar", "capture", "--validate-only"],
                cwd=directory, capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Validated", result.stdout)
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_all_cli_help(self):
        for command in cli.COMMANDS:
            with self.subTest(command=command), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as result:
                    cli.main([command, "--help"])
                self.assertEqual(result.exception.code, 0)

    def test_default_capture_output_is_in_working_directory(self):
        # Validate the parsed default without making any HTTP requests.
        with patch.object(capture_catalogue, "capture") as capture:
            capture.return_value = ({"status": "success"}, Path("observation.json"))
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(cli.main(["capture"]), 0)
            self.assertEqual(capture.call_args.args[3], Path.cwd() / "captures")


if __name__ == "__main__":
    unittest.main()
