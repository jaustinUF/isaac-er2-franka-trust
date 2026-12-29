#!/usr/bin/env bash
# stage6a4d_joint_gate_calc.sh - run the 6A4d OFFLINE joint-gate calculation (build step 2).
#
# Usage (from the project root):
#   ./stage6a4d_joint_gate_calc.sh                 (5 cm cube)
#   ./stage6a4d_joint_gate_calc.sh --cube-size 0.05
#
# Toolbox only: no Isaac, no ROS, no network, no API key. Takes ~20 s.
# Needs stage6a3c_offline_predict_v2.py in this folder (imported unchanged).
# Calls the venv's python explicitly (the --system-site-packages venv with
# roboticstoolbox 1.4.4 and numpy 1.26.4), so the active conda env doesn't matter.
# VENV defaults to ./.venv; point it elsewhere if needed, e.g.
#   VENV=~/work/isaac/6A3c_IK_reach/.venv ./stage6a4d_joint_gate_calc.sh
set -eo pipefail
cd "$(dirname "$0")"

VENV="${VENV:-./.venv}"
PY="$VENV/bin/python"

if [[ ! -x "$PY" ]]; then
  echo "No python at $PY - set VENV to the venv that has roboticstoolbox (see header)." >&2
  exit 1
fi

exec "$PY" stage6a4d_joint_gate_calc.py "$@"
