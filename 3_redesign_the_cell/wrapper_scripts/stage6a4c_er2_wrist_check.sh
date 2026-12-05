#!/usr/bin/env bash
# stage6a4c_er2_wrist_check.sh - run the perception-only ER 2 check of wrist-camera frames.
#
# Usage (from the project root):
#   ./stage6a4c_er2_wrist_check.sh runs/wrist_capture_20261125_160125
#   (extra options pass through, e.g. --repeats 5  --prompts wrist_plain front_ctx  --tags hover_dx+30_dy+0)
#
# Copy of stage6a4_er2_hover_check_v2.sh; only the script name, usage line and this comment changed.
# No ROS needed: the script reads saved PNGs + summary.json and calls ER 2, so ROS is not sourced.
# Calls the venv's python explicitly, so the active conda env doesn't matter.
# VENV defaults to ./.venv; point it elsewhere if this folder has no venv, e.g.
#   VENV=~/work/isaac/6A3c_IK_reach/.venv ./stage6a4c_er2_wrist_check.sh ...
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

exec "$PY" stage6a4c_er2_wrist_check.py "$@"
