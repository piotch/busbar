#!/usr/bin/env bash
set -euo pipefail
umask 0027

BUSBAR_ROOT=${BUSBAR_ROOT:-/opt/busbar}
BUSBAR_STATE=${BUSBAR_STATE:-/var/lib/busbar}
UV_BIN=${UV_BIN:-/usr/local/bin/uv}

# Deployment holds this same lock. Resolve current only AFTER acquiring it.
# Keep the descriptor open across uv and the complete acquisition sequence.
exec 9<>"$BUSBAR_STATE/acquisition.lock"
if ! flock --nonblock 9; then
    echo 'Catalogue acquisition skipped: acquisition/deployment lock is busy.' >&2
    exit 75
fi
release=$(readlink -e "$BUSBAR_ROOT/current")
# The release belongs to the deployer. Trust only this selected checkout so Git
# can still record provenance when the collector has a different uid.
export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=safe.directory GIT_CONFIG_VALUE_0="$release"
cd "$BUSBAR_STATE"
export UV_CACHE_DIR="$BUSBAR_STATE/uv-cache"
export PYTHONUNBUFFERED=1
exec "$UV_BIN" run --project "$release" --locked --no-sync --extra s3 \
    busbar observe --state-dir "$BUSBAR_STATE" "$@"
