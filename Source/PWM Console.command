#!/bin/bash
# Bench calibration console: sends fixed PWM levels to the Mega without the Qt window.
cd "$(dirname "$0")" || exit 1
source ./common.sh
prepare_venv || fail
.venv/bin/python pwm_console.py
read -n 1 -s -r -p "Press any key to close."
