#!/usr/bin/env bash
# Rebuild helper. A Windows .exe MUST be built on Windows (see build.bat).
# On Linux/macOS this only verifies imports / syntax.

set -euo pipefail
cd "$(dirname "$0")"

echo "This project targets Windows."
echo "To produce dist/D4-DreadClaws-Macro/, run build.bat on a Windows machine."
echo
echo "Quick source check (this host)..."
python3 -m py_compile macro_app.py win_keys.py win_capture.py evade_detect.py
echo "OK: sources compile."
