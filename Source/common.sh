# Shared by Launch Python.command and Build App.command: find Python 3.11+ and prepare .venv.
find_python() {
  for c in python3.14 python3.13 python3.12 python3.11 python3; do
    p=$(command -v "$c" 2>/dev/null) || continue
    if "$p" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
      echo "$p"; return 0
    fi
  done
  return 1
}

prepare_venv() {
  # .venv/installed.ok is written only after pip succeeds, so a failed install is retried next time.
  if [ -f .venv/installed.ok ]; then return 0; fi
  PY=$(find_python) || {
    echo "Python 3.11 or newer was not found."
    echo "Install Python 3.12-3.14 from python.org, then double-click again."
    return 1
  }
  if [ ! -x .venv/bin/python ]; then
    echo "Creating virtual environment with $PY ..."
    "$PY" -m venv .venv || return 1
  fi
  echo "Installing requirements ..."
  .venv/bin/python -m pip install -r requirements.txt || return 1
  echo ok > .venv/installed.ok
}

fail() {
  echo
  echo "Failed. Check the message above (Python version, network), then retry."
  read -n 1 -s -r -p "Press any key to close."
  exit 1
}
