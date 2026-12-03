import contextlib
from datetime import datetime, timedelta, timezone
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "ops/check-collection-freshness.py"
UTC = timezone.utc


@unittest.skipUnless(SCRIPT.is_file(), "Operational script checkout is required")
class CollectionFreshnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("collection_freshness", SCRIPT)
        cls.monitor = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.monitor)
        cls.schedule = cls.monitor.parse_schedule("06:23")

    def entry(self, stamp, **changes):
        event = {"event": "finished", "status": "success", "run_id": "test-run",
                 "outcomes": {"restore": 0, "capture": 0, "archive": 0}}
        event.update(changes)
        return json.dumps({"MESSAGE": json.dumps(event),
                           "__REALTIME_TIMESTAMP": str(int(stamp.timestamp() * 1_000_000))})

    def assess(self, lines, now):
        return self.monitor.assess("\n".join(lines), now, self.schedule, 60)

    def test_grace_period_and_utc_deadline(self):
        before = datetime(2026, 12, 3, 7, 22, 59, tzinfo=UTC)
        boundary = before + timedelta(seconds=1)
        self.assertEqual(self.monitor.required_success_since(before, self.schedule, 60),
                         datetime(2026, 12, 2, 6, 23, tzinfo=UTC))
        self.assertEqual(self.monitor.required_success_since(boundary, self.schedule, 60),
                         datetime(2026, 12, 3, 6, 23, tzinfo=UTC))
        shifted = boundary.astimezone(timezone(timedelta(hours=2)))
        self.assertEqual(self.monitor.required_success_since(shifted, self.schedule, 60),
                         self.monitor.required_success_since(boundary, self.schedule, 60))

    def test_scheduled_success_is_healthy(self):
        stamp = datetime(2026, 12, 3, 6, 28, tzinfo=UTC)
        result = self.assess([self.entry(stamp)], stamp + timedelta(hours=2))
        self.assertEqual(result["status"], "healthy")
        self.assertEqual(result["last_success_at"], stamp.isoformat())

    def test_no_records_or_missed_schedule_is_overdue(self):
        now = datetime(2026, 12, 3, 7, 30, tzinfo=UTC)
        self.assertEqual(self.assess([], now)["status"], "overdue")
        previous = now - timedelta(days=1)
        result = self.assess([self.entry(previous)], now)
        self.assertEqual(result["status"], "overdue")
        self.assertEqual(result["last_success_at"], previous.isoformat())

    def test_previous_success_counts_during_grace(self):
        now = datetime(2026, 12, 3, 7, 0, tzinfo=UTC)
        previous = datetime(2026, 12, 2, 23, 10, tzinfo=UTC)
        self.assertEqual(self.assess([self.entry(previous)], now)["status"], "healthy")

    def test_archive_failure_overrides_an_earlier_success(self):
        now = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)
        success = self.entry(now - timedelta(hours=1))
        failed = self.entry(now - timedelta(minutes=5), status="failed",
                            outcomes={"restore": 0, "capture": 0, "archive": 1})
        self.assertEqual(self.assess([success, failed], now)["status"], "failed")
        recovered = self.entry(now - timedelta(minutes=1))
        self.assertEqual(self.assess([success, failed, recovered], now)["status"], "healthy")

    def test_setup_failure_and_incomplete_success_cannot_report_healthy(self):
        now = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)
        for changes in [{"event": "setup_failed"},
                        {"outcomes": {"restore": 0, "capture": 0}},
                        {"outcomes": {"restore": 0, "capture": 0, "archive": False}}]:
            with self.subTest(changes=changes):
                self.assertEqual(self.assess([self.entry(now, **changes)], now)["status"], "failed")

    def test_malformed_nonterminal_and_future_events_are_ignored(self):
        now = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)
        lines = ["not-json", "[]", json.dumps({"MESSAGE": "[]"}),
                 self.entry(now, event="stage_finished"),
                 self.entry(now + timedelta(hours=1))]
        self.assertEqual(self.assess(lines, now)["status"], "overdue")

    def test_journal_timestamp_is_authoritative(self):
        now = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)
        old = now - timedelta(days=1)
        self.assertEqual(self.assess([self.entry(old, timestamp=now.isoformat())], now)["status"], "overdue")

    def test_naive_time_is_rejected(self):
        with self.assertRaises(ValueError):
            self.assess([], datetime(2026, 12, 3, 8, 0))

    def test_journal_no_matches_is_overdue_and_read_error_fails_closed(self):
        now = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)
        empty = subprocess.CompletedProcess([], 1, "", "")
        inactive = subprocess.CompletedProcess([], 0, "inactive\n", "")
        with patch.object(self.monitor.subprocess, "run", side_effect=[empty, inactive]) as run:
            result = self.monitor.check(now, self.schedule, 60)
            self.assertEqual(result["status"], "overdue")
            self.assertIn("--unit=busbar-catalogues.service", run.call_args_list[0].args[0])
            self.assertNotIn("shell", run.call_args_list[0].kwargs)
        denied = subprocess.CompletedProcess([], 1, "", "permission denied")
        with patch.object(self.monitor.subprocess, "run", return_value=denied):
            with self.assertRaises(RuntimeError):
                self.monitor.check(now, self.schedule, 60)

    def test_launcher_failure_is_detected_without_pipeline_event(self):
        now = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)
        journal = subprocess.CompletedProcess([], 0, self.entry(now - timedelta(minutes=5)), "")
        failed = subprocess.CompletedProcess([], 0, "failed\n", "")
        with patch.object(self.monitor.subprocess, "run", side_effect=[journal, failed]):
            self.assertEqual(self.monitor.check(now, self.schedule, 60)["status"], "failed")

    def test_watch_stays_active_while_healthy_then_exits_on_failure(self):
        output = io.StringIO()
        with patch.object(self.monitor, "check", side_effect=[{"status": "healthy"}, {"status": "overdue"}]), \
             patch.object(self.monitor.time, "sleep") as sleep, contextlib.redirect_stdout(output):
            self.assertEqual(self.monitor.main(["--watch", "--interval-seconds", "5"]), 1)
        sleep.assert_called_once_with(5)
        self.assertEqual([json.loads(line)["status"] for line in output.getvalue().splitlines()],
                         ["healthy", "overdue"])

    def test_once_success_and_error_redaction(self):
        with patch.object(self.monitor, "check", return_value={"status": "healthy"}), \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.monitor.main([]), 0)
        output = io.StringIO()
        with patch.object(self.monitor, "check", side_effect=RuntimeError("private diagnostic")), \
             contextlib.redirect_stdout(output):
            self.assertEqual(self.monitor.main([]), 1)
        self.assertNotIn("private diagnostic", output.getvalue())

    def test_dashboard_service_lifecycle_does_not_change_acquisition(self):
        ops = SCRIPT.parent
        health = (ops / "systemd/busbar-catalogues-freshness.service").read_text()
        acquisition = (ops / "systemd/busbar-catalogues.service").read_text()
        timer = (ops / "systemd/busbar-catalogues-freshness.timer").read_text()
        self.assertIn("Type=simple", health)
        self.assertIn("Restart=no", health)
        self.assertIn("--watch", health)
        self.assertNotIn("EnvironmentFile=", health)
        self.assertIn("IPAddressDeny=any", health)
        self.assertIn("OnCalendar=*-*-* *:00/15:00 UTC", timer)
        self.assertIn("Type=oneshot", acquisition)
        self.assertNotIn("RemainAfterExit=yes", acquisition)
