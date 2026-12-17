#!/bin/bash
# Run from source with the 3D view; crash details are written to crash_log_3d.txt in this folder.
cd "$(dirname "$0")" || exit 1
source ./common.sh
prepare_venv || fail
.venv/bin/python -X faulthandler main.py 2> >(tee crash_log_3d.txt >&2) || fail
