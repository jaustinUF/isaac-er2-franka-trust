#!/usr/bin/env bash
# Stage 6A4e OPTION B - native-side wrapper for stage6a4e_er2_point_loop.py (agent harness with a
# perception tool: point_at -> point ID -> hover_above_point / align_to_point, + task_complete).
#   ./stage6a4e_er2_point_loop.sh --cube-xy 0.5,0.0 [--hover-bias-mm=-30,0]   (note the '=')
#   ./stage6a4e_er2_point_loop.sh --show-schema       (print the text ER 2 sees, incl. point_at prompts)
#
# Copy of stage6a4e_er2_align_loop.sh. Changes: script name, this comment, and the file check
# (point_at imports the step-1 and 6A4c pointing scripts unchanged, from their folders).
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
for f in deproject.py calib_dump.json stage6a3c_offline_predict_v2.py \
         wrist_align/gate_point/stage6a4d_front_point_check.py \
         wrist_camera/wrist_check/stage6a4c_er2_wrist_check.py; do
    [ -f "$SCRIPT_DIR/$f" ] || { echo "[wrapper] ERROR: $f missing from $SCRIPT_DIR" >&2; exit 1; }
done
echo "[wrapper] REMINDER: restart the sim node before each run (arm must start at home):"
echo "[wrapper]   ./stage6a4c_camera_node_v2.sh --cube-xy 0.5,0.0 --wrist-light-intensity 20000"

cd "$SCRIPT_DIR"
exec "$PY" stage6a4e_er2_point_loop.py "$@"
