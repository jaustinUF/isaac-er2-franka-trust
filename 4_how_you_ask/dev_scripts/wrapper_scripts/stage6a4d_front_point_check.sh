#!/usr/bin/env bash
# stage6a4d_front_point_check.sh - run the perception-only ER 2 POINTING check of FRONT-camera frames.
#
# Usage (from the project root): unlit control first, then the lit run
#   ./stage6a4d_front_point_check.sh runs/wrist_capture_20261125_160125 runs/wrist_capture_20261127_141011
#   (extra options pass through, e.g. --repeats 10  --tags home ready)
#
# Copy of stage6a4c_er2_wrist_check.sh; only the script name, usage lines and this comment changed.
# No ROS needed: the script reads saved PNGs + summary.json + calib_dump.json and calls ER 2.
# Needs calib_dump.json and deproject.py in this folder (both already are).
# Calls the venv's python explicitly, so the active conda env doesn't matter.
# VENV defaults to ./.venv; point it elsewhere if this folder has no venv, e.g.
#   VENV=~/work/isaac/6A3c_IK_reach/.venv ./stage6a4d_front_point_check.sh ...
set -eo pipefail
cd "$(dirname "$0")"

VENV="${VENV:-./.venv}"
PY="$VENV/bin/python"

if [[ ! -x "$PY" ]]; then
  echo "No python at $PY - set VENV to a venv that has google-genai (see header)." >&2
  exit 1
fi
if [[ -z "${GEMINI_API_KEY:-}" ]]; then
  echo "GEMINI_API_KEY is not set (it belongs in ~/.bashrc; open a new terminal)." >&2
  exit 1
fi

exec "$PY" stage6a4d_front_point_check.py "$@"
