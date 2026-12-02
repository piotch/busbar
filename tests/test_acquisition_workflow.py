"""Keep the legacy acquisition fallback collection-only, without bucket access."""
import os
from pathlib import Path
import shutil
import subprocess
import textwrap
import unittest

WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/catalogue-observations.yml"


@unittest.skipUnless(WORKFLOW.is_file(), "Workflow checkout is required")
class AcquisitionWorkflowTests(unittest.TestCase):
    def setUp(self):
        workflow = WORKFLOW.read_text()
        self.acquisition = workflow.split("\n  observe:\n", 1)[1].split("\n  deploy:\n", 1)[0]

    def test_collection_does_not_build_or_publish_exports(self):
        for command in ["build-observations", "build-ontology", "bucket publish"]:
            self.assertNotIn("busbar " + command, self.acquisition)
        self.assertIn("busbar bucket pull", self.acquisition)
        self.assertIn("busbar capture-all", self.acquisition)
        self.assertIn("busbar bucket push", self.acquisition)

    def test_capture_failure_still_allows_archiving(self):
        self.assertIn("continue-on-error: true", self.acquisition)
        self.assertIn("always() && steps.restore.outcome == 'success' && steps.capture.outcome != 'skipped'",
                      self.acquisition)

    def test_either_catalogue_relay_enables_authentication(self):
        self.assertIn("if: vars.BUSBAR_SSEN_RELAY_FUNCTION != '' || vars.BUSBAR_NGED_RELAY_FUNCTION != ''",
                      self.acquisition)
        for source in ("SSEN", "NGED"):
            variable = "BUSBAR_" + source + "_RELAY_FUNCTION"
            self.assertIn(variable + ": $" + "{{ vars." + variable + " }}", self.acquisition)

    def test_only_the_diagnostic_summary_is_attached(self):
        self.assertIn("path: build/capture-summary.json", self.acquisition)
        self.assertNotIn("build/observations.trig", self.acquisition)
        self.assertNotIn("build/news-catalogues.owl", self.acquisition)

    @unittest.skipUnless(shutil.which("bash"), "Bash is required")
    def test_final_report_requires_all_three_collection_outcomes(self):
        report = self.acquisition.split("      - name: Report incomplete runs as failures\n", 1)[1]
        script = textwrap.dedent(report.split("        run: |\n", 1)[1])
        for outcomes, expected in [
            (("success", "success", "success"), 0),
            (("success", "failure", "success"), 1),
            (("success", "success", "failure"), 1),
            (("failure", "skipped", "skipped"), 1),
            (("success", "skipped", "skipped"), 1),
        ]:
            with self.subTest(outcomes=outcomes):
                env = {**os.environ, **dict(zip(["RESTORE", "CAPTURE", "ARCHIVE"], outcomes))}
                # Stale exporter outcomes must not affect collection success.
                env.update(EXPORT="failure", PUBLISH="skipped")
                result = subprocess.run(["bash", "-c", script], env=env,
                                        capture_output=True, text=True, timeout=5)
                self.assertEqual(result.returncode, expected, result.stderr)
