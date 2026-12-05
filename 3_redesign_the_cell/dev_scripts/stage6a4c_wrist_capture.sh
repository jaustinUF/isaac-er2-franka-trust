#!/usr/bin/env bash
# Stage 6A4c - native-side wrapper for stage6a4c_wrist_capture.py (park the arm at READY
# and at known hover offsets; capture front + wrist frames, the three wrist-camera pose
# accounts, K, projections and overlays). Perception data only: no ER 2 call.
#   ./stage6a4c_wrist_capture.sh --cube-xy 0.5,0.0 [--offsets-mm "0,0;30,0;-30,0;0,30;0,-30"] [--no-ready]
#
# Copy of stage6a4b_tool_loop_v3.sh. Changes: script name, this comment, and the checks:
#   - no GEMINI_API_KEY check (this script makes no ER 2 call)
#   - required files: deproject.py and stage6a3c_offline_predict_v2.py
#     (calib_dump.json is the FRONT camera's calibration; this script doesn't use it)
set -e

# --- Kill conda shadowing (the 5C.3 gotcha) --------------------------------
CONDA_BASE="$(conda info --base 2>/dev/null || echo "$HOME/miniconda3")"
if [ -f "$CONDA_BASE/etc/profile.d/conda.sh" ]; then
    source "$CONDA_BASE/etc/profile.d/conda.sh"
    while [ -n "${CONDA_PREFIX:-}" ]; do
        conda deactivate
    done
else
    export PATH="$(echo "$PATH" | tr ':' '\n' | grep -v "$CONDA_BASE" | paste -sd ':' -)"
    unset CONDA_PREFIX
fi

# --- Source native ROS 2 Jazzy (system Python 3.12) ------------------------
source /opt/ros/jazzy/setup.bash
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp   # match the sim side's RMW

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="$SCRIPT_DIR/.venv/bin/python"

echo "[wrapper] python -> $PY ($("$PY" --version 2>&1))"
echo "[wrapper] ROS_DISTRO=$ROS_DISTRO RMW=$RMW_IMPLEMENTATION"
for f in deproject.py stage6a3c_offline_predict_v2.py; do
    [ -f "$SCRIPT_DIR/$f" ] || { echo "[wrapper] ERROR: $f missing from $SCRIPT_DIR" >&2; exit 1; }
done
echo "[wrapper] REMINDER: restart the sim node (stage6a4c_camera_node.sh) before each run (arm must start at home)."

cd "$SCRIPT_DIR"
exec "$PY" stage6a4c_wrist_capture.py "$@"
