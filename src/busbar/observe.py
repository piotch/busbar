"""Run the existing catalogue acquisition/archive/export sequence outside CI.

Scheduling and the shared acquisition/deployment lock belong to the systemd
launcher. Observation manifests and capture-summary.json remain authoritative.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys
import time
import uuid


def event(run_id, **fields):
    print(json.dumps({"run_id": run_id, "timestamp": datetime.now(timezone.utc).isoformat(),
                      **fields}), flush=True)


def run(state, run_id, execute=None):
    from .bucket_store import Settings

    if not re.fullmatch(r"[A-Za-z0-9_-]+", run_id):
        raise ValueError("Invalid run identifier")
    settings = Settings.from_env()
    state = Path(state).resolve()
    captures = state / "captures"
    build = state / "build" / run_id
    # Never reuse stale exports or overwrite a previous run's diagnostics.
    build.mkdir(parents=True, exist_ok=False)
    execute = execute or (lambda command: subprocess.run(command, cwd=state, check=False).returncode)
    started = time.monotonic()
    outcomes = {}
    event(run_id, event="started")

    def stage(name, *args):
        event(run_id, event="stage_started", stage=name)
        try:
            code = execute([sys.executable, "-m", "busbar", *map(str, args)])
        except OSError as exc:
            # Avoid printing credential-bearing configuration or command dumps.
            event(run_id, event="stage_error", stage=name, error_type=type(exc).__name__)
            code = 1
        outcomes[name] = code
        event(run_id, event="stage_finished", stage=name, exit_code=code)
        return code == 0

    if stage("restore", "bucket", "pull", "--captures", captures):
        stage("capture", "capture-all", "--output", captures,
              "--summary", build / "capture-summary.json", "--storage-uri", settings.uri)
        # Failed source acquisitions must still be archived, just as in CI.
        if stage("archive", "bucket", "push", "--captures", captures):
            history_ok = stage("history", "build-observations", "--captures", captures,
                               "--output", build / "observations.trig")
            viewer_ok = history_ok and stage("viewer", "build-ontology", "--captures", captures,
                                             "--output", build / "news-catalogues.owl")
            if outcomes["capture"] == 0 and viewer_ok:
                stage("publish", "bucket", "publish", "--build", build, "--run-id", run_id)
    success = (set(outcomes) == {"restore", "capture", "archive", "history", "viewer", "publish"}
               and all(code == 0 for code in outcomes.values()))
    event(run_id, event="finished", status="success" if success else "failed",
          duration_seconds=round(time.monotonic() - started, 3), outcomes=outcomes,
          summary=str(build / "capture-summary.json"))
    return 0 if success else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-dir", type=Path, default=Path.cwd())
    parser.add_argument("--run-id", default=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex)
    args = parser.parse_args(argv)
    try:
        return run(args.state_dir, args.run_id)
    except (OSError, ValueError) as exc:
        event(args.run_id, event="setup_failed", error_type=type(exc).__name__)
        return 1
