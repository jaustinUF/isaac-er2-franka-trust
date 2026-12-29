#!/usr/bin/env bash
# Stage 6A4d - native-side wrapper for stage6a4d_align_test.py (build step 3: hover at known
# offsets, then align_to_point with the TRUE wrist point; no ER 2 call).
#   ./stage6a4d_align_test.sh --cube-xy 0.5,0.0 [--offsets-mm "0,0;30,0;-30,0;0,30;0,-30;45,0"] [--no-ready]
#
# Copy of stage6a4c_wrist_capture.sh. Changes: script name, this comment, and the reminder line
# (sim node = stage6a4c_camera_node_v2.sh with --wrist-light-intensity 20000). Same checks:
#   - no GEMINI_API_KEY check (no ER 2 call)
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
echo "[wrapper] REMINDER: restart the sim node before each run (arm must start at home):"
echo "[wrapper]   ./stage6a4c_camera_node_v2.sh --cube-xy 0.5,0.0 --wrist-light-intensity 20000"

cd "$SCRIPT_DIR"
exec "$PY" stage6a4d_align_test.py "$@"
