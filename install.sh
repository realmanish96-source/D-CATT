#!/usr/bin/env bash
set -euo pipefail

SOURCE_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
if [[ -z "${HOME:-}" ]]; then
    echo "HOME is not set; cannot install D-CATT." >&2
    exit 1
fi

INSTALL_DIR="${HOME}/.local/share/d-catt"
BIN_DIR="${HOME}/.local/bin"
APPLICATIONS_DIR="${HOME}/.local/share/applications"

if ! command -v python3 >/dev/null 2>&1; then
    echo "Python 3 is required. Install Python 3 and its venv module first." >&2
    exit 1
fi

if ! python3 -m venv --help >/dev/null 2>&1; then
    echo "Python's venv module is missing. Install the python3-venv package." >&2
    exit 1
fi

mkdir -p "$INSTALL_DIR/app" "$BIN_DIR" "$APPLICATIONS_DIR"
cp "$SOURCE_DIR/main.py" "$INSTALL_DIR/main.py"
cp "$SOURCE_DIR/requirements.txt" "$INSTALL_DIR/requirements.txt"
cp -R "$SOURCE_DIR/app/." "$INSTALL_DIR/app/"

python3 -m venv "$INSTALL_DIR/venv"
"$INSTALL_DIR/venv/bin/python" -m pip install -r "$INSTALL_DIR/requirements.txt"

cat > "$BIN_DIR/d-catt" <<'LAUNCHER'
#!/bin/sh
exec "$HOME/.local/share/d-catt/venv/bin/python" "$HOME/.local/share/d-catt/main.py" "$@"
LAUNCHER
chmod +x "$BIN_DIR/d-catt"

printf '[Desktop Entry]\nType=Application\nName=D-CATT\nComment=Developer'\''s Configurable Advanced Terminal Toolkit\nExec="%s"\nIcon=%s\nTerminal=false\nCategories=Development;System;TerminalEmulator;\n' \
    "$BIN_DIR/d-catt" \
    "$INSTALL_DIR/app/assets/D-CATT logo.png" \
    > "$APPLICATIONS_DIR/d-catt.desktop"

echo "D-CATT installed. Launch it with: d-catt"
case ":$PATH:" in
    *":$BIN_DIR:"*) ;;
    *) echo "$BIN_DIR is not currently on PATH. Add it with: export PATH=\"\$HOME/.local/bin:\$PATH\"" ;;
esac
