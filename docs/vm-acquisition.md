# VM-based catalogue acquisition

Issue #27 moves execution and scheduling, while retaining the existing capture,
observation and archive model. No new observation database is introduced.

`busbar observe` is collection-only: restore durable history, capture every
source, then archive observations (including failed acquisitions). A failure
returns a non-zero status. The current per-source summary and immutable storage
checks remain in use. Capture failure does not stop other sources being attempted
or prevent archiving the evidence already collected.

Automatic TriG/OWL generation and export publication are deliberately deferred;
see the [scope decision](collection-only-scope.md). Existing exports are not
deleted or updated, and `exports/latest.json` is not a collection-health signal.
Manual build/publication commands remain available outside this service.

## Layout and ownership

- `/opt/busbar/releases/`: independent Git checkouts and uv-managed environments,
  owned by the deployment account and readable by group `busbar`.
- `/opt/busbar/current`: atomic symlink to the deployed, CI-tested commit.
- `/opt/busbar/python`: stable location for the required uv-managed Python 3.12;
  deployment uses `--managed-python` so a Python on the runner's PATH cannot
  bind the release to its home or temporary workspace.
- `/var/lib/busbar/captures/`: persistent local archive and comparison state.
- `/var/lib/busbar/build/<run-id>/`: per-run diagnostic capture summaries,
  retained locally even when collection or archiving fails. Existing S3 storage
  remains the durable history store, including failed observation manifests.
- `/var/lib/busbar/acquisition.lock`: shared lock for deployment and acquisition.
- `/etc/busbar/catalogues.env`: local runtime credentials/configuration, outside Git.

The collector runs as the non-root `busbar` account. Deployment waits for an
active collection to finish before preparing or switching a release. Collection
resolves `current` only after taking the same lock. Old releases are retained for
rollback. Acquisition never runs in the Actions checkout, and cleanup of that
checkout does not affect an installed release. Do not delete or replace the lock
file after provisioning; every writer must lock the same inode.

## One-time host setup

Use a Linux host with systemd, Git, Python/uv, util-linux (`flock`) and GNU
coreutils. The service defaults assume uv is installed at `/usr/local/bin/uv`,
accessible to both accounts. Override `UV_BIN` locally if necessary. The target
Python version is 3.12. Install prerequisites before enabling deployment.

Run these bootstrap steps as an operator, using a reviewed checkout. Replace
`DEPLOY_RUNNER_USER` with the dedicated runner's account; never commit its value.

```bash
BUSBAR_DEPLOY_USER=DEPLOY_RUNNER_USER
sudo useradd --system --home-dir /var/lib/busbar --shell /usr/sbin/nologin busbar
sudo usermod -g busbar "$BUSBAR_DEPLOY_USER"
sudo install -d -o "$BUSBAR_DEPLOY_USER" -g busbar -m 2750 \
  /opt/busbar /opt/busbar/releases /opt/busbar/python
sudo install -d -o busbar -g busbar -m 0750 /var/lib/busbar
sudo touch /var/lib/busbar/acquisition.lock
sudo chown busbar:busbar /var/lib/busbar/acquisition.lock
sudo chmod 0660 /var/lib/busbar/acquisition.lock
sudo install -d -o root -g root -m 0700 /etc/busbar
sudo install -o root -g root -m 0600 ops/catalogues.env.example /etc/busbar/catalogues.env
sudo install -o root -g root -m 0755 ops/install-units.sh /usr/local/sbin/busbar-install-units
```

If the service account already exists, reuse it after checking its ownership and
permissions. The dedicated deployer's primary group is `busbar`, so installed
dependencies and interpreters remain readable by the collector. Restart the
deployment runner after changing its group membership.
Edit `/etc/busbar/catalogues.env` locally with the existing archive configuration
and dedicated bucket credentials. systemd reads this root-only file and passes
the values to the service. Keep the archive prefix unchanged when preserving
history. Never print or paste the populated file into public diagnostics.

The optional SSEN/NGED relay needs **host-side AWS credentials** with permission to
invoke the relay. Each source has its own opt-in variable,
`BUSBAR_SSEN_RELAY_FUNCTION` or `BUSBAR_NGED_RELAY_FUNCTION`; both may point to the
same existing London Lambda ARN. GitHub's short-lived OIDC session is not available to later
timer runs. Configure a host role or a service-readable credentials file outside
Git, with the necessary AWS environment settings in `catalogues.env`. Credentials
must remain valid independently of a deployment job. See [relay setup](ssen-relay.md).

Using `visudo`, grant the deployment account passwordless permission for **only**
the root-owned helper, with no arguments:

```sudoers
DEPLOY_RUNNER_USER ALL=(root) NOPASSWD: /usr/local/sbin/busbar-install-units ""
```

The helper installs the fixed service/timer definitions from the selected release
and reloads systemd. It does not start the timer or restart a collection. Its
root-owned bootstrap copy must be updated deliberately if the helper changes.
When upgrading from the former `deploy/` layout, install the reviewed
`ops/install-units.sh` bootstrap copy before deploying an `ops/` release.
The deployer can change service definitions, so deployment is a privileged trust
boundary: allow only reviewed commits from the trusted branch to reach it.

## CI and automated deployment

Validation stays on GitHub-hosted runners, including PR validation without bucket
credentials. The new deployment job requires all of the following:

- A push to `main` and successful validation of that same commit.
- Repository variable `BUSBAR_VM_DEPLOY_ENABLED=true`.
- A dedicated runner with labels `self-hosted`, `linux`, `busbar-deploy`.
- The `busbar-vm` deployment environment. Configure its deployment branch policy
  to allow only `main`, and any required reviewers before enabling the job.

Use this runner exclusively for trusted deployment jobs; do not schedule
untrusted PR or fork code on it. Do not broaden workflow triggers or use
`pull_request_target` to execute PR code. The job checks out the validated SHA,
then calls `ops/deploy.sh SOURCE_CHECKOUT TESTED_SHA` locally. It needs no
runtime bucket secrets. Provision uv globally; `UV_BIN` can be set in the runner
service environment when its path differs from the default.

The job's condition and deployment environment protect this workflow's deployment
path; they are not a sandbox for other workflows that might target the same
runner. Restrict runner access to trusted workflows where the GitHub account
supports that policy, and require approval of all external contributors' workflow
runs. Review workflow changes before approval. Do not enable the persistent runner
if the repository's workflow trust policy cannot exclude untrusted execution.

The script installs a separate detached checkout and locked `s3` dependencies,
validates declarations offline, then atomically switches `current` and installs
the units. Failed dependency preparation leaves the current release untouched;
failed unit installation attempts to restore the previous symlink and units.
An initial installation failure needs operator inspection before activation.
The lock wait is bounded at two hours. Concurrent deployment jobs are serialized.

## Schedule and resource configuration

The versioned timer runs daily at **06:23 UTC**, matching the existing schedule.
`Persistent=true` requests one catch-up run after downtime, not a replay of every
missed day. It does not prevent gaps or prove acquisition succeeded. A busy lock
returns code 75 and is visible as a failed/skipped launch in logs; there is no
automatic tight retry loop. The next scheduled run will try again.

The service has a 30-minute runtime limit, an aggregate CPU allowance equivalent
to one core, `MemoryHigh=1536M`, a hard `MemoryMax=2G`, and no swap allowance.
These are starting limits for collection only, to tune against observed workload;
manual full-history export generation is not part of this resource budget.
MemoryHigh applies reclaim pressure; it does not guarantee that peaks disappear.
Exceeding the hard
limit may terminate a process. A timeout/kill may leave a local-only observation;
inspect the persistent archive and retry to push it before deleting local state.

Use local systemd drop-ins to override resource limits or schedules. For example,
`systemctl edit busbar-catalogues.service` can override `CPUQuota` and `MemoryMax`.
For a timer override, clear the old `OnCalendar=` before assigning a new one.
Reload systemd and restart only the timer to apply a schedule override; do not
restart a running acquisition. Drop-ins are not overwritten by deployment.
Do not add `RemainAfterExit=yes`: the oneshot must become inactive to run again.

## Staged cutover

This PR leaves the current GitHub acquisition operational by default. Deploying
the units alone does not activate the VM timer. Before handover, check the host
configuration, network access, credentials, available disk space and unit syntax.
Make sure the service account can execute uv, the release and its interpreter.
Check `readlink -e /opt/busbar/current/.venv/bin/python` points inside
`/opt/busbar/python/`, and run
`sudo -u busbar /opt/busbar/current/.venv/bin/python --version`.
The trial service run below additionally checks the systemd sandbox.

1. Deploy and inspect `systemctl cat busbar-catalogues.service` and the timer.
2. Set repository variable `BUSBAR_VM_ACQUISITION_ENABLED=true` to suppress the
   old scheduled/manual acquisition job. Wait for any existing GitHub acquisition
   run to finish. Keep the VM timer disabled during this step.
3. Run `sudo systemctl start busbar-catalogues.service` once. Check the exit status,
   journal, six-source summary and durably archived observation manifests and
   artifacts. Compare coverage, previous history and successful comparison
   baselines with the existing archive. Do not use the unchanged export index to
   assess collection health.
4. If successful, enable the timer with
   `sudo systemctl enable --now busbar-catalogues.timer`, and inspect
   `systemctl list-timers busbar-catalogues.timer`. A persistent timer may trigger
   an immediate catch-up; this is another observation, not a new publisher edition.
5. If the trial fails, leave the timer stopped, restore the variable to `false`,
   and investigate before trying again. Keep one writer per archive prefix.

After a verified handover, a follow-up can remove the legacy `observe` job and
its `schedule`/manual triggers from the GitHub workflow. Keep validation and
deployment. Do not delete the whole workflow or remove its CI checks. This
repository-level opt-out provides the transition without assuming live VM access.

## Manual execution, recovery and rollback

Use `sudo systemctl start busbar-catalogues.service` for manual acquisition so that
limits, configuration and locking match the timer. Inspect:

```bash
systemctl status busbar-catalogues.service
systemctl show busbar-catalogues.service -p Result -p ExecMainStatus
journalctl -u busbar-catalogues.service --since today
```

The launcher can also run under the service account with the same environment,
but limits come from systemd; the documented production path is the service.
Direct `busbar observe` calls do not acquire the external lock. Never run them
against the production archive concurrently with the service or another writer.

An operator can roll back under the same acquisition lock by switching `current`
to a retained release, then invoking the fixed unit installer. Record the current
target before any deployment (`readlink /opt/busbar/current`). Do not move a venv
after building it, modify a release in place, remove persistent state, or switch
the symlink outside the lock. Stop the timer first when investigating a failure;
stopping the timer does not stop an already-running acquisition.

Retain releases and failed-run diagnostic directories until no longer needed.
Plan disk retention and backups separately; no automatic cleanup deletes history
or diagnostic evidence in this change. After interrupted acquisition, existing
manifests and immutable objects remain the recovery source. Run the service again
after resolving the cause; failed sources never replace their successful baseline.

## Dashboard monitoring and Beszel evaluation

See [dashboard-only monitoring](catalogue-monitoring.md) for the evaluated Beszel
0.21.2 behavior, official native-agent configuration and optional local freshness
observer. The native agent can read systemd and journal data as a restricted
non-root account. The official Docker image lacks `journalctl`; the inspected
container also lacked the host's D-Bus socket.

Successful acquisition oneshots can be omitted by Beszel's active-time filter.
Do not add `RemainAfterExit=yes` to the collector to work around that. The separate
freshness observer stays active while healthy and fails on missing/failed runs,
so it can supply a persistent dashboard indicator without changing acquisition.
The actual signed-in dashboard display still needs operational verification.

`SERVICE_PATTERNS` limits journal exposure to the intended services. Never log
credential-bearing configuration. Dashboard-only monitoring has no configured
email/webhook notification delivery; viewers must inspect the machine page.

Validate using a disposable unit or a separate test archive prefix:

1. Observe a running acquisition, CPU/memory readings and the source summaries.
2. Complete a successful oneshot and verify whether it stays visible, with enough
   timestamps and logs to identify the latest result.
3. Trigger a controlled failure and verify the failed dashboard state. Test
   notification delivery separately only if an alert destination is configured.
4. Test timeout/resource termination using a disposable service, never by
   exhausting resources on the production collector.
5. Use a simulated clock or a disposable test timer to verify that an overdue
   successful acquisition is detected; do not disable the real collector to test
   this. An active timer or online agent alone is insufficient. Use final run
   outcomes, not the now-manual export index or a pre-archive capture summary.

Record the versions and results for each scenario. The retained run summaries
and observation manifests are the existing history; journal events add a run ID,
stage outcome and total duration without creating another history database.
Beszel's failed-service state alone does not establish acquisition freshness.
The optional observer checks existing journal run outcomes and deadlines; no
additional history store, public endpoint or external monitoring service is
introduced. Its operator-installed files are separate from application deployment.
