#!/bin/sh
# Creates a virtual environment on the first start, installs the packages and opens the app.
set -e
cd "$(dirname "$0")"
PY=${PYTHON:-python3}
if [ ! -x .venv/bin/python ]; then
  "$PY" -m venv .venv
fi
if [ ! -f .venv/ready ]; then
  .venv/bin/python -m pip install -r requirements.txt
  touch .venv/ready
fi
exec .venv/bin/python run.py "$@"
