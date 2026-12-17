#!/bin/bash
# Double-click to run from source. The first run creates .venv and installs the requirements (needs internet).
cd "$(dirname "$0")" || exit 1
source ./common.sh
prepare_venv || fail
.venv/bin/python main.py || fail
