# 2_er2_in_control

ER 2 drives the arm through native function calling (google-genai, manual loop). It has two tools: `hover_above_point(y, x, label)`, where our code deprojects the point, solves IK, moves via READY, corrects droop and returns only a status, a one-sentence message and a fresh camera frame; and `task_complete(status, reason)`. Everything ER 2 reads (system instruction, tool docstrings, task) is in `er2_text_v1.md`. We gave it information about the robot, camera and tool, never answers, and logged every claim against the simulator's truth (final gripper within 10 mm of the cube center). Motion was never the problem: tracking 0.004–0.008 mm every run. Task: hover above the 5 cm cube at (0.50, 0), 3 runs per condition:

| Condition | Offset from cube center | ≤ 10 mm | ER 2 claimed |
|---|---|---|---|
| v1 text | 28.6, 28.6, 34.3 mm | 0/3 | success ×3 |
| A: top-face sentence in the system instruction | 23.0, 17.4, 20.0 | 0/3 | success ×3 |
| B: thinking level high | 25.7, 31.6, 34.3 | 0/3 | success ×3 |
| C: top face named in the task itself | 11.4, 2.8, 9.1 | 2/3 | success ×3 |

Two findings. **Put the critical spec in the request:** with "hover above the red cube", ER 2 aimed at the middle of the cube as an object, about 3 cm toward the camera; the same top-face instruction had no effect in a docstring, about half the effect in the system instruction, and nearly full effect in the task prompt. **Its success claim carries no information with this camera:** 12/12 "success" at 2.8–34.3 mm. Along each line of sight, height and front/back distance trade off, so a 28.6 mm miss moved the gripper only 7.2 px in the image; ER 2 even named the ambiguity and still claimed success. A human judging the first run's final frame made the same mistake. About 0.6¢ per run.

`results/` holds all 12 runs by condition, each with `summary.json` (claim vs truth), `run.json` (the exact text ER 2 saw), `timeline.jsonl` (the full trace, including thought summaries) and the final frame. The v1 and A/B runs used `dev_scripts/stage6a4b_tool_loop.py` and `_v2.py`; v2 with its flags off reproduces v1.
