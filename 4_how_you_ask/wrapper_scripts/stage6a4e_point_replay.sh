#!/usr/bin/env bash
# Stage 6A4e - wrapper for stage6a4e_point_replay.py (perception only: no sim node, no ROS).
#   ./stage6a4e_point_replay.sh --dry-run          rebuild every request + checks, no API call, $0
#   ./stage6a4e_point_replay.sh                    all five step-4 runs, reps 2 (~120 calls, ~$0.56)
#   ./stage6a4e_point_replay.sh --reps 1           (~$0.28)
# Based on stage6a4e_er2_align_loop.sh, minus ROS (not needed). Asks before spending.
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

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="$SCRIPT_DIR/.venv/bin/python"
echo "[wrapper] python -> $PY ($("$PY" --version 2>&1))"
if [ -z "${GEMINI_API_KEY:-}" ]; then
    echo "[wrapper] note: GEMINI_API_KEY is not set (fine for --dry-run only)"
fi
for f in stage6a4e_er2_align_loop.py deproject.py calib_dump.json \
         wrist_align/gate_point/stage6a4d_front_point_check.py \
         wrist_camera/wrist_check/stage6a4c_er2_wrist_check.py; do
    [ -f "$SCRIPT_DIR/$f" ] || { echo "[wrapper] ERROR: $f missing from $SCRIPT_DIR" >&2; exit 1; }
done

cd "$SCRIPT_DIR"
exec "$PY" stage6a4e_point_replay.py "$@"
