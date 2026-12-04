#!/usr/bin/env bash
# stage6a4b_sdk_probe.sh — run the read-only google-genai SDK probe with the project .venv.
# Usage:  ./stage6a4b_sdk_probe.sh            (offline: no network, no tokens)
#         ./stage6a4b_sdk_probe.sh --online   (adds one free model-metadata lookup)
set -u
cd "$(dirname "$0")"

# Leave any conda env (the .venv must not see conda's packages).
while [ -n "${CONDA_PREFIX:-}" ] && command -v conda >/dev/null 2>&1; do
    conda deactivate 2>/dev/null || break
done

# GEMINI_API_KEY lives in ~/.bashrc; pick it up if this shell doesn't have it.
if [ -z "${GEMINI_API_KEY:-}" ] && [ -f "$HOME/.bashrc" ]; then
    export GEMINI_API_KEY="$(bash -ic 'printf %s "${GEMINI_API_KEY:-}"' 2>/dev/null)"
fi

./.venv/bin/python -W ignore::SyntaxWarning stage6a4b_sdk_probe.py "$@"
