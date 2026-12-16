#!/usr/bin/env bash
# Run as the trusted deployment runner, not as root.
set -euo pipefail
umask 0027

if [[ $# != 2 || ! $2 =~ ^[a-f0-9]{40}$ ]]; then
    echo 'Usage: deploy.sh SOURCE_CHECKOUT TESTED_COMMIT_SHA' >&2
    exit 2
fi
source_checkout=$(realpath "$1")
sha=$2
[[ $(git -C "$source_checkout" rev-parse --verify "$sha^{commit}") == "$sha" ]]
BUSBAR_ROOT=${BUSBAR_ROOT:-/opt/busbar}
BUSBAR_STATE=${BUSBAR_STATE:-/var/lib/busbar}
UV_BIN=${UV_BIN:-/usr/local/bin/uv}

# Blocks both collection and other deployments. Time out instead of interrupting
# an active collector. The pre-provisioned lock is shared with the service user.
exec 9<>"$BUSBAR_STATE/acquisition.lock"
flock --wait 7200 9
release=$(mktemp -d "$BUSBAR_ROOT/releases/$sha.XXXXXXXX")
chmod 2750 "$release"
git clone --quiet --no-local --no-checkout "$source_checkout" "$release"
git -C "$release" checkout --quiet --detach "$sha"
# Do not bind the release to a PATH interpreter in the runner's home:
# ProtectHome hides that location from the collector service.
export UV_PYTHON_INSTALL_DIR="$BUSBAR_ROOT/python"
"$UV_BIN" sync --project "$release" --locked --extra s3 --python 3.12 --managed-python
"$UV_BIN" run --project "$release" --locked --no-sync --extra s3 \
    busbar capture --validate-only

previous=$(readlink "$BUSBAR_ROOT/current" || true)
next_link="$BUSBAR_ROOT/.current-$$"
trap 'rm -f "$next_link"' EXIT
ln -s "$release" "$next_link"
mv -Tf "$next_link" "$BUSBAR_ROOT/current"
if ! sudo -n /usr/local/sbin/busbar-install-units; then
    if [[ -n $previous ]]; then
        ln -s "$previous" "$next_link"
        mv -Tf "$next_link" "$BUSBAR_ROOT/current"
        sudo -n /usr/local/sbin/busbar-install-units || true
    else
        rm "$BUSBAR_ROOT/current"
    fi
    echo 'Unit installation failed; deployment was not activated.' >&2
    exit 1
fi
echo "Deployed $sha. Timer activation/cutover remains an operator action."
