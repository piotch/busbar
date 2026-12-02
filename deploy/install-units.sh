#!/usr/bin/env bash
# Bootstrap this helper as root-owned /usr/local/sbin/busbar-install-units.
# The runner's sudo rule permits only this fixed helper, without arguments.
set -euo pipefail
[[ $# == 0 && $EUID == 0 ]]
release=$(readlink -e /opt/busbar/current)
[[ $release == /opt/busbar/releases/* ]]
systemd-analyze verify "$release/deploy/systemd/busbar-catalogues.service" \
    "$release/deploy/systemd/busbar-catalogues.timer"
install -o root -g root -m 0644 "$release/deploy/systemd/busbar-catalogues.service" /etc/systemd/system/
install -o root -g root -m 0644 "$release/deploy/systemd/busbar-catalogues.timer" /etc/systemd/system/
systemctl daemon-reload
# Deliberately do not start the timer or restart an active acquisition here.
