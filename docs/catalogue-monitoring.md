# Dashboard-only catalogue monitoring

Use the official Beszel native agent for host metrics, systemd state and eligible
service journals. No email, webhook or external notification destination is
required to inspect health on the machine dashboard. Dashboard-only monitoring
will not notify anyone who is not looking at it.

## Native agent and access boundary

The templates are under `ops/beszel/`. Use the official Linux amd64 binary from
[Beszel releases](https://github.com/henrygd/beszel/releases), verify its published
checksum and pin a version compatible with the hub. The evaluated version is
0.21.2. This is not a custom agent build or fork.

The service uses a dedicated non-root `beszel` account, no sudo, no Docker group,
no effective capabilities and a read-only system filesystem. Its service-only
`systemd-journal` supplementary group grants journal reading; that permission is
sensitive even though it is read-only. `SERVICE_PATTERNS` limits the logs the hub
can request to Busbar services and the agent itself, not private CI runner logs.
Anyone allowed to view the machine in Beszel can read those exposed logs.

Preserve these privately when replacing an existing Docker agent:

- Hub URL, public key and agent token, in root-owned mode-0600
  `/etc/beszel-agent/agent.env`. Never replace a populated file with the example.
- The existing fingerprint, copied to `/var/lib/beszel-agent/fingerprint` and
  readable only by `beszel`. This preserves the system's identity/history.
- `DISABLE_SSH=true`: use the existing outbound WebSocket connection, not a new
  public listener. Do not disable certificate verification.
- The existing restricted Docker proxy at `127.0.0.1:2375`, not the raw Docker
  socket. The socket proxy remains a Docker service.
- Any existing hub hostname mapping. The template binds
  `/etc/beszel-agent/hosts` read-only over `/etc/hosts` in the agent's namespace.
  Populate it privately from normal hosts entries and any required existing
  mapping; no global DNS change or internal address in Git is needed.

Stop the old agent before starting the native one. Keep its state and a private
backup for rollback; disable its restart policy and put it behind a Compose
profile so normal Compose startup does not launch a duplicate. Do not stop the
whole Compose project or its socket proxy. Update the authoritative provisioning
configuration too if another project generates that Compose file.

Verify an authenticated WebSocket connection, unchanged fingerprint, journal and
systemd read access, Docker proxy access, no raw Docker socket access and no new
listener. If this fails, stop the native service and restore the old Compose
configuration and Docker agent. Do not print keys, tokens or full environment
values into diagnostics.

## Why a separate dashboard status is needed

Beszel 0.21.2 can omit a successful `Type=oneshot` service that never enters the
active state. The collector intentionally has `RemainAfterExit=no`; changing
that would prevent later timer invocations. Failed units are visible, but failure
state alone does not detect a timer that never ran.

`busbar-catalogues-freshness.service` is a small local observer, not another
collector or a history database. It reads the collector's existing structured
journal events and service state. It needs journal access but no bucket/AWS
credentials and no network access.

- **Active / green:** the latest terminal run succeeded and a complete
  restore/capture/archive success exists for the required daily window.
- **Failed / red:** the last run failed, the collector is failed, no required
  successful run exists, or the journal/state cannot be checked reliably.
- A capture summary alone is insufficient: it is written before archiving.
  Success requires the final run event and all three stage outcomes to be zero.

The observer stays active while healthy, checking every 15 minutes. It exits on a
failure, leaving a durable failed systemd state. A separate timer retries it every
15 minutes; a new successful collection lets it return to active. This persistent
observer lifecycle makes the status visible to Beszel without changing the
acquisition oneshot. The original run records remain authoritative.

The default acquisition schedule is **06:23 UTC**, with **60 minutes of grace**.
After 07:23 UTC, a successful run completed since that day's 06:23 UTC is required.
Before the grace expires, the previous day's required window still applies. A
missed collection is detected on the next observer check, then appears after
Beszel refreshes systemd data (up to roughly another 10 minutes in this version).
The journal timestamps, rather than timestamps claimed inside messages, are used.
Keep persistent journals covering at least the last three days; loss of records
fails closed rather than claiming healthy acquisition.

## Install the optional observer

These files are operator-installed, like the privileged unit helper. Normal
application deployment does not install or update them. Use a reviewed checkout
and repeat this copy/restart deliberately when updating the observer.

```bash
sudo install -d -o root -g root -m 0755 /usr/local/libexec/busbar
sudo install -o root -g root -m 0644 ops/check-collection-freshness.py \
  /usr/local/libexec/busbar/check-collection-freshness.py
sudo install -o root -g root -m 0644 \
  ops/systemd/busbar-catalogues-freshness.service \
  ops/systemd/busbar-catalogues-freshness.timer /etc/systemd/system/
sudo systemd-analyze verify /etc/systemd/system/busbar-catalogues-freshness.{service,timer}
sudo systemctl daemon-reload
sudo systemctl enable --now busbar-catalogues-freshness.timer
```

The `beszel` account must already exist. In Beszel, open the machine's systemd
services and find **busbar-catalogues-freshness**. Its logs show the last successful
completion and the currently required daily window. An inactive acquisition
service after success is normal; use this observer for a persistent dashboard
indicator. No notification channel or alert subscription is installed here.

A clock-based test covers missed-run/failure/recovery without disabling the real
collector or deliberately losing a day's capture. Verify actual dashboard display
with the signed-in hub UI; an authenticated agent connection alone does not prove
that the user can see the intended status. The first scheduled run and future
real overdue conditions must still be observed operationally.

If the acquisition schedule changes, update the observer's `--expected-time` and
`--grace-minutes` through a service drop-in, then restart the observer. To disable
it, stop **both** the observer service and its timer. This does not stop or alter
catalogue acquisition.

References: [agent installation](https://beszel.dev/guide/agent-installation),
[systemd support and journal access](https://beszel.dev/guide/systemd),
[v0.21.2 oneshot filtering](https://github.com/henrygd/beszel/blob/v0.21.2/agent/systemd.go).
