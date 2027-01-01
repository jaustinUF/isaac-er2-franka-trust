#!/usr/bin/env bash
# Stage 6A6 - native-side wrapper for stage6a6_multi_step.py (one task, two cubes: ER 2 sequences).
#   ./stage6a6_multi_step.sh --cube red:0.5,0.15 --cube blue:0.5,-0.15     (baseline)
#   ./stage6a6_multi_step.sh --cube red:0.9,0.0  --cube blue:0.5,-0.15     (failure test)
#   ./stage6a6_multi_step.sh --show-schema       (print the text ER 2 sees)
#
# Copy of stage6a4e_er2_point_loop.sh. Changes: script names, this comment, the reminder.
# Run it from the 6A3c_IK_reach root (it needs the files listed below beside it).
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
echo "[wrapper]   ./stage6a6_camera_node.sh <the SAME --cube arguments> --wrist-light-intensity 20000"

cd "$SCRIPT_DIR"
exec "$PY" stage6a6_multi_step.py "$@"
