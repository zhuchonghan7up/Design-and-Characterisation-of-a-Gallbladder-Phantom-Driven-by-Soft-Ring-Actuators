#!/bin/bash
# Double-click to build Phantom Gallbladder Control v1.0.app next to the Source folder (needs internet the first time).
cd "$(dirname "$0")" || exit 1
source ./common.sh
prepare_venv || fail
.venv/bin/python -m pip install -r requirements-build.txt || fail
.venv/bin/python build_macos.py || fail
echo
echo "Done."
read -n 1 -s -r -p "Press any key to close."
