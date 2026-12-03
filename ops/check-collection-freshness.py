#!/usr/bin/env python3
"""Expose collection freshness to systemd/Beszel using existing journal events.

Watch mode stays active while healthy and exits unsuccessfully on failure or
lateness. Its timer retries failed checks; no history database or credentials
are needed. The acquisition service itself remains a normal oneshot.
"""
import argparse
from datetime import datetime, timedelta, timezone
import json
import re
import subprocess
import time

UTC = timezone.utc
STAGES = {"restore", "capture", "archive"}


def parse_schedule(value):
    if not re.fullmatch(r"[0-9]{2}:[0-9]{2}", value):
        raise argparse.ArgumentTypeError("Expected HH:MM in UTC")
    try:
        return datetime.strptime(value, "%H:%M").time()
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Invalid UTC time") from exc


def required_success_since(now, schedule, grace_minutes):
    """The most recent scheduled start whose grace period has expired."""
    if now.tzinfo is None:
        raise ValueError("A timezone-aware current time is required")
    now = now.astimezone(UTC)
    required = now.replace(hour=schedule.hour, minute=schedule.minute, second=0, microsecond=0)
    if now < required + timedelta(minutes=grace_minutes):
        required -= timedelta(days=1)
    return required


def assess(entries, now, schedule, grace_minutes):
    """Read journal JSON, using journal timestamps rather than payload claims."""
    if now.tzinfo is None:
        raise ValueError("A timezone-aware current time is required")
    now = now.astimezone(UTC)
    required = required_success_since(now, schedule, grace_minutes)
    terminal = []
    for line in entries.splitlines():
        try:
            entry = json.loads(line)
            event = json.loads(entry["MESSAGE"])
            if not isinstance(event, dict):
                continue
            stamp = datetime.fromtimestamp(int(entry["__REALTIME_TIMESTAMP"]) / 1_000_000, UTC)
            if stamp > now or event.get("event") not in ("finished", "setup_failed"):
                continue
            if not re.fullmatch(r"[A-Za-z0-9_-]+", event.get("run_id", "")):
                continue
            outcomes = event.get("outcomes", {})
            success = (event.get("event") == "finished" and event.get("status") == "success"
                       and isinstance(outcomes, dict) and set(outcomes) == STAGES
                       and all(type(code) is int and code == 0 for code in outcomes.values()))
            terminal.append((stamp, success, event["run_id"]))
        except (KeyError, TypeError, ValueError, OverflowError, OSError):
            continue
    latest = max(terminal, key=lambda item: item[0], default=None)
    successful = max((item for item in terminal if item[1]), key=lambda item: item[0], default=None)
    status = "healthy"
    if latest is not None and not latest[1]:
        status = "failed"
    elif successful is None or successful[0] < required:
        status = "overdue"
    return {
        "status": status,
        "checked_at": now.isoformat(),
        "required_success_since": required.isoformat(),
        "last_success_at": successful[0].isoformat() if successful else None,
        "last_run_id": latest[2] if latest else None,
    }


def check(now, schedule, grace_minutes):
    required = required_success_since(now, schedule, grace_minutes)
    # Bound the search and output; only terminal pipeline events are relevant.
    since = (required - timedelta(days=2)).strftime("%Y-%m-%d %H:%M:%S UTC")
    result = subprocess.run([
        "journalctl", "--unit=busbar-catalogues.service", "--quiet", "--no-pager",
        "--output=json", "--output-fields=MESSAGE,__REALTIME_TIMESTAMP", "--lines=10000",
        "--since", since, "--grep", r'"event"\s*:\s*"(?:finished|setup_failed)"',
    ], capture_output=True, text=True, timeout=30, check=False)
    # journalctl --grep may return 1 for no matches; real errors have diagnostics.
    if result.returncode not in (0, 1) or (result.returncode == 1 and result.stderr.strip()):
        raise RuntimeError("Collection journal unavailable")
    # Catch launcher failures (e.g. a busy lock) that emit no pipeline event.
    state = subprocess.run([
        "systemctl", "show", "busbar-catalogues.service", "--property=ActiveState", "--value",
    ], capture_output=True, text=True, timeout=10, check=False)
    if state.returncode != 0:
        raise RuntimeError("Collection service state unavailable")
    active_state = state.stdout.strip()
    if active_state not in {"active", "inactive", "activating", "deactivating", "failed", "reloading"}:
        raise RuntimeError("Unknown collection service state")
    report = assess(result.stdout, now, schedule, grace_minutes)
    if active_state == "failed":
        report["status"] = "failed"
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-time", type=parse_schedule, default=parse_schedule("06:23"))
    parser.add_argument("--grace-minutes", type=int, default=60)
    parser.add_argument("--interval-seconds", type=int, default=900)
    parser.add_argument("--watch", action="store_true")
    args = parser.parse_args(argv)
    if not 0 <= args.grace_minutes < 1440 or args.interval_seconds <= 0:
        parser.error("Grace must be 0–1439 minutes and interval must be positive")
    while True:
        try:
            report = check(datetime.now(UTC), args.expected_time, args.grace_minutes)
        except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
            # Do not dump journal entries, request context or configuration.
            print(json.dumps({"status": "error", "error_type": type(exc).__name__}), flush=True)
            return 1
        print(json.dumps(report), flush=True)
        if report["status"] != "healthy":
            return 1
        if not args.watch:
            return 0
        time.sleep(args.interval_seconds)


if __name__ == "__main__":
    raise SystemExit(main())
