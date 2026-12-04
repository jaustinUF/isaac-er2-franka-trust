#!/usr/bin/env bash
# stage6a4_er2_hover_check_v2.sh - run the perception-only ER 2 hover check.
#
# Usage (from the project root):
#   ./stage6a4_er2_hover_check_v2.sh final_frame_0.5_0.0.png final_frame_0.5_0.3.png <control>.png
#   (extra options pass through, e.g. --repeats 5)
#
# No ROS needed: the script reads saved PNGs and calls ER 2, so ROS is not sourced.
# Calls the venv's python explicitly, so the active conda env doesn't matter.
# VENV defaults to ./.venv; point it elsewhere if this folder has no venv, e.g.
#   VENV=~/work/isaac/6A3c_IK_reach/.venv ./stage6a4_er2_hover_check_v2.sh ...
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

exec "$PY" stage6a4_er2_hover_check_v2.py "$@"
