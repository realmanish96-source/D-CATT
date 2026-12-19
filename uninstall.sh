#!/usr/bin/env bash
set -euo pipefail

if [[ -z "${HOME:-}" ]]; then
    echo "HOME is not set; cannot uninstall D-CATT." >&2
    exit 1
fi

rm -rf -- "$HOME/.local/share/d-catt"
rm -f -- "$HOME/.local/bin/d-catt"
rm -f -- "$HOME/.local/share/applications/d-catt.desktop"

echo "D-CATT has been removed."
