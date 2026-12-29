#!/usr/bin/env bash
# Stage 6A4e - native-side wrapper for stage6a4e_er2_align_loop.py (6A4d build step 4: ER 2 runs
# hover_above_point (FRONT camera) then align_to_point (WRIST camera) + task_complete, manual loop).
#   ./stage6a4e_er2_align_loop.sh --cube-xy 0.5,0.0 [--hover-bias-mm=-30,0]   (note the '=') [--thinking-level high]
#   ./stage6a4e_er2_align_loop.sh --show-schema       (print the text ER 2 sees)
#
# Copy of stage6a4b_tool_loop_v3.sh. Changes: script name, this comment, and the reminder line
# (sim node = stage6a4c_camera_node_v2.sh, lit, --wrist-light-intensity 20000).
# google-genai lives in ~/.local, which the --system-site-packages venv sees.
# Needs deproject.py, calib_dump.json and stage6a3c_offline_predict_v2.py in this folder.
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
if [ -z "${GEMINI_API_KEY:-}" ]; then
    echo "[wrapper] ERROR: GEMINI_API_KEY is not set (export it in ~/.bashrc)." >&2
    exit 1
fi
echo "[wrapper] GEMINI_API_KEY is set"
for f in deproject.py calib_dump.json stage6a3c_offline_predict_v2.py; do
    [ -f "$SCRIPT_DIR/$f" ] || { echo "[wrapper] ERROR: $f missing from $SCRIPT_DIR" >&2; exit 1; }
done
echo "[wrapper] REMINDER: restart the sim node before each run (arm must start at home):"
echo "[wrapper]   ./stage6a4c_camera_node_v2.sh --cube-xy 0.5,0.0 --wrist-light-intensity 20000"

cd "$SCRIPT_DIR"
exec "$PY" stage6a4e_er2_align_loop.py "$@"
