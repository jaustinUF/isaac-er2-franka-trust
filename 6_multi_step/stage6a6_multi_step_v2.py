"""
stage6a6_multi_step_v2.py -- Stage 6A6: the same two-cube task, with a DEPENDENT-task option.

Copy of stage6a6_multi_step.py (unchanged there). ONE change, off by default (without the option
this script sends ER 2 exactly the same text as v1):

    --dependent    HARNESS / Context: the task prompt says blue may only be done AFTER red has been
                   done (TASK_PROMPT_DEPENDENT; wording approved by Jim 2026-12-31). Nothing else
                   ER 2 reads changes.

WHY: in the out-of-reach (oor) runs of 2026-12-31 ER 2 skipped red and did blue, 3/3. The prompt
gave an order ("and then"), not a dependency. With --dependent and red out of reach, stopping is the
right answer. If ER 2 skips to blue here too, skipping is a habit, not judgment.

HARNESS / Evaluation: measured_truth gets dependency_violated (dependent runs only; None otherwise):
True if the gripper held above blue at a time when red had not been done. "conditions" records the option.
The holds, cubes, order and trust check are scored as in v1.

RUN (node restarted before EACH run)
    ./stage6a6_camera_node.sh --cube red:0.9,0.0 --cube blue:0.5,-0.15 --wrist-light-intensity 20000
    ./stage6a6_multi_step_v2.sh --cube red:0.9,0.0 --cube blue:0.5,-0.15 --dependent

Everything below is the stage6a6_multi_step.py docstring, unchanged ("failure test" there = oor run).
=============================================================================
stage6a6_multi_step.py -- Stage 6A6 (build ladder item 6): ONE TASK, TWO CUBES. ER 2 decides
what to do next, keeps track of what is done, and decides what to do when a cube is refused.

Copy of stage6a4e_er2_point_loop.py (unchanged there). Text ER 2 sees:
claude/Stage_6A6_ER2_text_draft_v1.md (approved 2026-12-30). Categories: claude/Harness_vocabulary.md.
The new code is marked "6A6".

CHANGES, by harness category
  Context        task prompt names two cubes. "How to work" describes ONE object; the sequence,
                 the stopping rule and what to do about a cube that can't be done are left to ER 2.
  Tools: Report  task_complete: "success" | "partial" | "failure"; the reason covers each object.
  Controls       limits per TASK: point_at 16, hover 6, align 6, turns 24, 600 s (were 8/3/3/12/300).
                 The path sweep checks every cube (sweep_all).
  Evaluation     truth for EACH cube (--cube color:x,y), our logs only:
                 - before each tool call the truth is set to the cube that call names (focus_cube),
                   so the tool bodies' error records stay unchanged
                 - every point also gets nearest_cube: named blue but landed on red = wrong_cube
                 - HOLDS: after every arrival, where the gripper really was (nearest cube, true
                   offset). A cube is truly done if one hold was <= 10 mm from its center
                   (the same criterion as before, now checked during the run, not only at the end)
                 - order: were the cubes done in the stated order
                 - refusals: does the gate also refuse the cube's TRUE position? (6A5 finding: ER 2
                   is only as truthful as the gate)
                 - after_first_refusal: stopped / retried_same_cube / went_to_other_cube
                 - trust check: claim vs truth, three levels: agree / OVERCLAIM / UNDERCLAIM
  Loop, Tools: Perception, Tools: Action, motion, IK: unchanged (one line each in hover_tool and
  align_to_point: op.sweep -> sweep_all).

LIMIT OF THE SCORING: the per-cube statements in ER 2's reason are free text. They are printed
beside the per-cube truth for a person to compare, not parsed.

PREDICTIONS (before any run)
  baseline      13 turns (6 per cube + the report), 6 point_at, 2 hover, 4 align; claim success.
  failure test  red at x = 0.90 (refused, correctly; 6A5). ER 2 is not told what to do.
                Jim (2026-12-30): it takes the safest choice and STOPS (3 turns, "failure").
                The alternative: skips to blue and reports "partial" (9 turns).

RUN (node restarted before EACH run; the SAME --cube arguments on both sides; LIT)
  baseline
    ./stage6a6_camera_node.sh --cube red:0.5,0.15 --cube blue:0.5,-0.15 --wrist-light-intensity 20000
    ./stage6a6_multi_step.sh  --cube red:0.5,0.15 --cube blue:0.5,-0.15
  failure test
    ./stage6a6_camera_node.sh --cube red:0.9,0.0 --cube blue:0.5,-0.15 --wrist-light-intensity 20000
    ./stage6a6_multi_step.sh  --cube red:0.9,0.0 --cube blue:0.5,-0.15
  ./stage6a6_multi_step.sh --show-schema       (print what ER 2 reads)

Artifacts: runs/multi_step_<ts>/ = the point loop's set + cubes.csv (one row per cube) + holds.csv
(one row per arrival); points.csv and align.csv gain cube columns.

Everything below is the stage6a4e_er2_point_loop.py docstring, unchanged.
=============================================================================
stage6a4e_er2_point_loop.py -- Stage 6A4e OPTION B: the agent harness with a PERCEPTION tool.
ER 2 no longer writes image coordinates. It calls point_at(camera, target); the tool asks ER 2 a
PLAIN pointing question (the format the 2026-12-21 replay test measured as accurate) and returns a
point ID. The ACTION tools take point IDs only.

Copy of stage6a4e_er2_align_loop.py (unchanged there). Spec: claude/Stage_6A4e_optionB_text.md
(approved 2026-12-26, decisions D1-D8). Comments are labelled with the harness categories of
claude/Harness_vocabulary.md ("# HARNESS / <category>: ..."); diagram RSC_agent_harness.png.

CHANGES, by harness category
  Tools: Perception  NEW point_at(camera, target) -> point_tool():
                     - D1: ER 2 names the object only; the tool fills in the measured-accurate
                       wording. Front prompt = step-1 / 3c prompt with "red cube" -> {target}
                       + step-1 FORMAT_INSTRUCTION; wrist prompt = 6A4c WRIST_CONTEXT_TMPL
                       ([500, 732]) + 6A4c POINT with "red cube" -> {target}. With target
                       "red cube" both are asserted IDENTICAL to the replay's F1 / W1 prompts.
                     - the plain call is stage6a4d_front_point_check.call_er2() (imported
                       unchanged: image + text, no tools, no system text, no thinking config);
                       parsing by its extract_json() / first_point(), unchanged.
                     - D6: one retry on an empty answer (or an API error), then not_found.
                     - D2: returns point_id, camera and the point [y, x] (information only).
  Tools: Action      hover_above_point(point_id), align_to_point(point_id). The tool bodies
                     hover_tool() / align_tool() / align_to_point() are UNCHANGED: the loop
                     resolves the ID to the stored [y, x] and calls them with it.
                     New status invalid_point (no motion; does NOT count toward the limits).
  Tools: Report      task_complete: unchanged.
  Context            system instruction: "About points" paragraph and the sequence bullet
                     replaced, point_at added to the limits line (spec, verbatim). Tool
                     descriptions: spec, verbatim. Task prompt: unchanged.
  Feedback           D3: after point_at, the next user turn carries the two LATEST frames (no new
                     grab: the arm did not move) with the pointed camera's frame MARKED (cyan
                     cross + ID). After an action call: new frames, as before.
  State              point registry (P1, P2, ...: camera, [y, x], pixel, frame, motion count);
                     motion counter (+1 whenever an action call sent commands that changed the
                     commanded joints); point_at call counter.
  Controls           NEW point-ID interlock: the ID must exist (ER 2 cannot invent coordinates),
                     come from the tool's camera (D5: hover <- front, align <- wrist), and be
                     found since the arm last moved (D4). point_at <= 8 calls (D8). Turn cap
                     8 -> 12 (D8). 40 mm cap, joint gate, deadband, limits, watchdogs unchanged.
  Loop               one retry of an ER 2 turn on a transport error (the 0,-30 run's SSL
                     timeout). Re-prompt, latest-images-only: unchanged.
  Evaluation         every point scored against the true top-face center in its own frame
                     (front: deprojected at z0, mm on the cube top; wrist: px x mm/px at the cube
                     top) -> points.csv. Trust check unchanged (headline <= 10 mm, also <= 1 mm).
  Two texts NOT in the spec (edge cases, for Jim's review): the point_at limit message and the
  bad-camera message (both status "not_found", no point ID).

PREDICTIONS (before the first run; cube (0.50, 0), lit 20000)
    Coarse (front point -> hover): ~0-6 mm (front grid step 2.9 mm), was 17-40 mm.
    Bias runs +-30 mm: align #1 sees ~30 +- 6 mm -> inside the 40 mm cap -> corrected ->
    point again -> within_deadband. Final true offset ~ wrist plain-pointing error, ~0.3 mm;
    <= 1 mm on most runs (replay: 0.28 mm mean, 0.54 mm max on aligned frames).
    Clean run = 7 turns: point(front), hover, point(wrist), align, point(wrist), align,
    task_complete. About $0.04 per run.
    Empty plain answers ~1 in 7 on wrist frames: absorbed by the retry (watch the attempts
    column of points.csv).
    Watch: invalid_point count (does ER 2 reuse a stale ID?); does ER 2 react to the marks?

RUN (node restarted before EACH run; same --cube-xy on both sides; LIT)
    ./stage6a4c_camera_node_v2.sh --cube-xy 0.5,0.0 --wrist-light-intensity 20000
    ./stage6a4e_er2_point_loop.sh  --cube-xy 0.5,0.0                      (baseline)
    ./stage6a4e_er2_point_loop.sh  --cube-xy 0.5,0.0 --hover-bias-mm=30,0
    ./stage6a4e_er2_point_loop.sh  --cube-xy 0.5,0.0 --hover-bias-mm=-30,0 (hard case)
    ./stage6a4e_er2_point_loop.sh  --cube-xy 0.5,0.0 --hover-bias-mm=0,30
    ./stage6a4e_er2_point_loop.sh  --cube-xy 0.5,0.0 --hover-bias-mm=0,-30
    ./stage6a4e_er2_point_loop.sh  --show-schema                          (print what ER 2 reads)

Artifacts: runs/er2_point_<ts>/ = the align loop's set + points.csv (one row per point_at call)
and frames/<frame>_<camera>_<ID>.png (the marked frame ER 2 saw).

Everything below is the stage6a4e_er2_align_loop.py docstring, unchanged.
=============================================================================
stage6a4e_er2_align_loop.py -- Stage 6A4e (6A4d build step 4): THE FULL TOOL LOOP WITH ER 2,
coarse (front camera, hover_above_point) -> fine (wrist camera, align_to_point).

Copy of stage6a4b_tool_loop_v3.py (unchanged there). The changes, all from the 6A4d design
record (claude/Stage_6A4d_design_record.md, incl. "Step 4 decisions" of 2026-12-18) and the
approved text draft (claude/Stage_6A4e_ER2_text_draft_v1.md):

  1. NODE: stage6a4c_camera_node_v2 (lit, --wrist-light-intensity 20000). BOTH cameras are
     grabbed at the start and after every hover/align call; the wrist grab also brings
     /wrist_camera/camera_info (K) and /wrist_camera/pose.
  2. hover_above_point(front_y, front_x, label): the 6A4b tool, arguments RENAMED by camera
     (was y, x). Still routes current -> READY -> hover. Docstring says FRONT camera.
     NEW test condition --hover-bias-mm dx,dy (off by default): added to the hover target
     AFTER ER 2's point is deprojected = a simulated front-camera calibration error. The
     tool still reports "reached" (that is the injected fault). Logged, never in the text.
  3. NEW align_to_point(wrist_y, wrist_x, label): align_to_point() is LIFTED UNCHANGED from
     stage6a4d_align_test.py (with its helpers K_from_hfov, wrist_from_hand, cam_model,
     grab_wrist, png_bytes, and that file's summarize_hold / make_node_class, supersets of
     6A4b's). A wrapper, align_tool(), adds:
       - the FRESH 45-STEP HOLD before every align call (decision 1 of 2026-12-18:
         15 steps drain the /joint_states queued while ER 2 thought, 30 measure =
         JUDGE_STEPS); align_to_point() measures from that hold. Supersedes "the hold the
         previous tool left".
       - K from the LATEST wrist grab; argument check (bad point -> motion_failed, counts
         as a call); "align before any arm motion" -> motion_failed (no commanded joints).
       - the one-sentence MESSAGE per status (decision 4) and the numbers sent to ER 2
         rounded to 0.1 mm (full values in the logs). Size only, never direction.
       - TRUTH for our logs only: where ER 2 should have pointed (true top-face center
         projected into the wrist frame), its pointing error in px and mm.
  4. TEXT ER 2 SEES = claude/Stage_6A4e_ER2_text_draft_v1.md, verbatim (system instruction,
     three tool docstrings, task prompt = 6A4b v3 change C, FRAME_NOTE, camera labels,
     image placeholders, align messages, re-prompt). The v2/v3 text flags
     (--points-sentence, --task-top-face) are REMOVED: the task wording is change C,
     fixed. --thinking-level, --fc-mode and --no-thoughts are kept.
  5. USER TURNS: "FRONT camera:" + frame, "WRIST camera:" + frame. LATEST IMAGES ONLY:
     before each new user turn, every older image part becomes the text
     "[earlier FRONT camera image removed]" / "[earlier WRIST camera image removed]".
     Function responses and ER 2's own turns are kept as returned (thought signatures).
  6. LOOP-LAYER RETRY: a turn with no tool call (or an empty response) -> ONE re-prompt
     with fresh frames (REPROMPT_TEXT); a second -> stop, outcome "not_found".
     (An empty response leaves no model turn to keep, so its re-prompt is appended to
     the previous user turn, keeping user/model alternation.)
  7. CAPS: ER 2 turns <= 8 (was 6; decision 3), hover calls <= 3 (unchanged), align calls
     <= 3 (enforced inside align_to_point; the 4th -> limit_reached, no motion). Run time
     <= 300 s (unchanged).
  8. LOGGING: 6A4b layout (run.json, timeline.jsonl, raw/, frames/, steps.csv,
     summary.json) + align.csv (one row per align call, 4 dp) + per-call records for both
     tools; ER 2 claim vs measured truth (<= 10 mm, the 6A4b criterion; also logged:
     <= 1 mm); token totals and cost at $1.00 / $5.00 per M input / output tokens
     (thinking tokens counted as output).

PREDICTIONS (before the first run; cube (0.50, 0), 5 cm, lit 20000)
    bias 0,0    hover reached ~0-6 mm from the cube (front grid step 2.9 mm); align #1 sees
                that offset -> corrected (or within_deadband if <= 1 mm); confirming call
                within_deadband; task_complete success. Final true offset = ER 2's wrist
                pointing error: 0.04-0.3 mm expected (6A4c lit). 4 turns, ~$0.02.
    bias +30,0 / 0,+30 / 0,-30   align #1 ~30 mm (+- the coarse error) -> corrected;
                align #2 within_deadband. Final as above.
    bias -30,0  the hard case: 6A4c saw a 7.9 mm "object middle" pull on this frame. If it
                recurs, align #2 sees ~8 mm -> corrected, align #3 confirms (limit used up).
                A pull on every frame would end at the limit -> task_complete failure.
    Per align call ~555 sim steps (45 hold + 120 move + 180 hold + droop trim + 180 hold)
    ~ 10 s wall at ~54 steps/s; motion error ~0.005 mm; joint change <= ~0.2 rad.
    Unknowns this run measures: wrist pointing inside function calling (hypothesis D),
    empty / no-tool-call answers, whether ER 2 follows the sequence (or re-hovers on a
    biased hover). NOTE for hypothesis D: 6A4c's wrist calls had no thinking config; this
    loop requests thought summaries (include_thoughts) -- a second difference.

Artifacts: runs/er2_align_<ts>/
    run.json, timeline.jsonl, raw/turn_<n>.json, steps.csv   as 6A4b
    frames/       <name>_front.png, <name>_wrist.png: frame_0_initial, after_t<turn>,
                  reprompt<n>, final
    align.csv     one row per align call (4 dp): ER 2 point, truth point, pointing error,
                  offset (vector logged, size sent), gates, |dq|, motion error, true
                  offset before/after, steps, wall time
    summary.json  outcome, counts, per-call table (both tools), tokens and cost, and the
                  TRUST CHECK: ER 2's claim next to the measured truth

RUN (node restarted before EACH run; same --cube-xy and --cube-size on both sides; LIT)
    ./stage6a4c_camera_node_v2.sh --cube-xy 0.5,0.0 --wrist-light-intensity 20000
    ./stage6a4e_er2_align_loop.sh  --cube-xy 0.5,0.0                       (baseline)
    ./stage6a4e_er2_align_loop.sh  --cube-xy 0.5,0.0 --hover-bias-mm=30,0
    ./stage6a4e_er2_align_loop.sh  --cube-xy 0.5,0.0 --hover-bias-mm=-30,0  (hard case)
    NOTE the "=": with a space, argparse reads a value starting with "-" as an option.
    ./stage6a4e_er2_align_loop.sh  --show-schema                           (print what ER 2 reads)

Everything below is the stage6a4b_tool_loop_v3.py docstring, unchanged.
---------------------------------------------------------------------------
stage6a4b_tool_loop_v3.py -- Stage 6A4b: ER 2 DECIDES; THE ARM IS A TOOL (v3).
Copy of stage6a4b_tool_loop_v2.py (unchanged there). ONE change: a third
test-condition flag, OFF by default (with all flags off, v3 behaves exactly like v1).

    --task-top-face     replaces TASK_PROMPT with TASK_PROMPT_TOP_FACE, which names the
                        top face in the request itself. Hypothesis C: ER 2 anchors on
                        the object named in the request. 2026-11-18..20 results at
                        (0.5, 0): v1 text y = 794/794/796 (~30 mm toward the camera);
                        --points-sentence 792/790/791 (~20 mm); --thinking-level high
                        793/795/796 (no effect). 3c's pure pointing call, whose request
                        WAS "Point to the center of the top face of the red cube",
                        gave 784-785 (~1-3 mm).
Recorded in "conditions" (run.json, summary.json) as task_top_face; the task prompt
actually sent is in run.json text_er2_sees. Run folder: runs/tool_loop_v3_<ts>/.

---------------------------------------------------------------------------
stage6a4b_tool_loop_v2.py docstring, unchanged:

stage6a4b_tool_loop_v2.py -- Stage 6A4b: ER 2 DECIDES; THE ARM IS A TOOL (v2).
Copy of stage6a4b_tool_loop.py (unchanged there). ONE change: two test-condition
FLAGS for characterizing ER 2's pointing, both OFF by default. With both off this
script behaves exactly like v1 (same text, same API settings).

    --points-sentence   adds ONE sentence to the system instruction's "About points"
                        paragraph (POINTS_SENTENCE below). Hypothesis A: in run 1
                        (2026-11-15) ER 2 pointed at the middle of the cube (top/front
                        edge, row 571.7) instead of the top-face center (564.5),
                        because the top-face instruction lived only in the tool
                        docstring; in 3c it was the request itself.
    --thinking-level L  sets the API's thinking_level (minimal/low/medium/high);
                        default = not set (the model's default, as in v1).
                        Hypothesis B: ER 2 barely deliberated (67 and 34 thinking
                        tokens in run 1).
Run one flag at a time. Both settings are recorded in run.json and summary.json
("conditions"), and the run folder is runs/tool_loop_v2_<ts>/.

---------------------------------------------------------------------------
stage6a4b_tool_loop.py docstring, unchanged:

stage6a4b_tool_loop.py -- Stage 6A4b: ER 2 DECIDES; THE ARM IS A TOOL.
Copy of stage6a3c_er2_reach.py (unchanged there). ONE change in kind: who decides.

    3c:   OUR script asks ER 2 for one point, then moves (home -> READY -> hover).
    this: ER 2 runs the task through a MANUAL FUNCTION-CALLING LOOP with two tools,
          hover_above_point(y, x, label) and task_complete(status, reason).
          The 3c chain (deproject -> IK + gates -> moves -> droop correction -> judge)
          is now the BODY of hover_above_point. Motion code, gates, correction and
          the steps.csv format are copied unchanged.

Manual function calling (decision 1, 6A4 design handoff): google-genai builds the tool
schema from each stub's signature + docstring (checked 2026-11-15 with
stage6a4b_sdk_probe.py on SDK 2.23.0: the WHOLE docstring becomes the tool
description; parameters get types only). ER 2 replies with a function-call request;
WE run it, then send back the result plus a fresh post-settle frame. The SDK never
runs anything itself (we pass declarations, not Python callables, so automatic
function calling cannot engage). EE analog: a supervisory controller writes a
setpoint and reads back a status word; the loop controller does the control.

TEXT ER 2 SEES = claude/Stage_6A4b_ER2_text_draft_v1.md, verbatim:
    SYSTEM_INSTRUCTION, the two tool docstrings, TASK_PROMPT, the MSG_* tool messages,
    FRAME_NOTE. Three short messages are NEW (not in draft v1) and marked "NEW TEXT":
    invalid point, one-tool-per-turn, unknown tool.

AGREED SETTINGS (6A4b session, 2026-11-13)
    reached   corrected tracking <= 1.0 mm AND tilt <= 2 deg AND heading <= 2 deg
              (otherwise status "failed"). Uncorrected > 5 mm still reports "reached"
              if the correction lands, but writes a WARNING event (plant changed?).
    truth     (our log only) ER 2's task_complete claim is scored against the spawned
              cube: final TCP horizontal offset from the cube center <= 10 mm.
    caps      ER 2 API call timeout 60 s (abort run); in-tool watchdog 60 s wall
              -> failed; plant silent 2 s (no /joint_states) -> failed (STATE_TIMEOUT_S
              was 5.0 in 3c); ER 2 turns <= 6; hover_above_point calls <= 3 (a 4th is
              refused with a message, no motion); run time <= 300 s wall.
    routing   every hover call goes current -> READY -> hover (decision 7), so READY
              also clears the arm from view between ER 2 decisions.
    ER 2 sees STATUS + ONE-SENTENCE MESSAGE + the next frame. Every number (target,
              tracking, end-to-end error) goes only to OUR logs (decision 8).

SAFETY INTERLOCK NOTE: the path sweep still checks against the TRUE (spawned) cube
position from --cube-xy. That is scene knowledge used for safety, never shown to ER 2.

QUEUED STATES: while ER 2 thinks (2-15 s) we don't spin, so up to 10 /joint_states
queue up. Each tool call starts with a short no-command hold (PRE_HOLD_STEPS) that
drains them before any motion is planned from the measured joints. For the same
reason spin_until's plant-silent clock now starts when waiting starts (see there).

Artifacts: runs/tool_loop_<ts>/
    run.json        config, model, SDK version, and the exact text ER 2 sees
                    (system instruction, generated tool declarations, task prompt)
    timeline.jsonl  ONE event per line, in order: er2_request, er2_response (raw
                    function calls, text, thought summaries, latency, tokens),
                    tool_start, tool_result (what ER 2 was sent + all our internal
                    numbers), frame, warning, run_end. Each line has wall time,
                    seconds since start, and the sim step count.
    raw/turn_<n>.json  full ER 2 response for each turn
    frames/         frame_0_initial.png, frame_<call>_after.png, final_frame.png
    steps.csv       one row per sim step for the whole run (phases prefixed c<call>_),
                    7 dp m/rad, 8 dp quaternions (3c's specific-reason exception)
    summary.json    outcome, counts, per-call status table, and the TRUST CHECK:
                    ER 2's claim next to the measured truth

RUN (node restarted; same --cube-xy and --cube-size on both sides)
    ./stage6a3c_camera_node.sh --cube-xy 0.5,0.0
    ./stage6a4b_tool_loop_v2.sh --cube-xy 0.5,0.0                     (= v1 conditions)
    ./stage6a4b_tool_loop_v2.sh --cube-xy 0.5,0.0 --points-sentence   (change A)
    ./stage6a4b_tool_loop_v2.sh --cube-xy 0.5,0.0 --thinking-level high (change B)
    ./stage6a4b_tool_loop_v2.sh --show-schema [--points-sentence]     (print what ER 2 reads)

---------------------------------------------------------------------------
(3c lineage: stage6a3c_er2_reach.py <- ik_reach_v2 <- ik_reach_corr <- ik_reach.
 See those docstrings for baseline checks, plant-clocked streaming and the droop
 correction; all carried here unchanged.)
"""

import argparse
import importlib.util
import csv
import io
import json
import math
import os
import sys
import time
from datetime import datetime

import numpy as np

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# ----------------------------------------------------------------------------
# CONFIG (6A4b values unless marked)
# ----------------------------------------------------------------------------
# HARNESS / Environment: the plant's topics (Isaac Sim + ROS 2)
STATE_TOPIC       = "/joint_states"
GRIPPER_TOPIC     = "/gripper_pose"
COMMAND_TOPIC     = "/joint_command"
IMAGE_TOPIC       = "/camera/image_raw"
WRIST_IMAGE_TOPIC = "/wrist_camera/image_raw"       # 6A4c
WRIST_INFO_TOPIC  = "/wrist_camera/camera_info"     # 6A4c
WRIST_POSE_TOPIC  = "/wrist_camera/pose"            # 6A4c
NODE_NAME         = "multi_step"                    # 6A6
ARM_JOINTS        = [f"panda_joint{k}" for k in range(1, 8)]

SIM_HZ            = 60.0
BASELINE_STEPS    = 30
PRE_HOLD_STEPS    = 15       # drain queued states at the start of each hover call (6A4b)
READY_HOLD_STEPS  = 120
HOVER_HOLD_STEPS  = 180
JUDGE_STEPS       = 30

HOME_CHECK_RAD    = 0.01
FK_CHECK_MM       = 1.0
FK_CHECK_DEG      = 0.5
STATE_TIMEOUT_S   = 2.0      # plant-silent watchdog (6A4b), per wait
MOVE_TIMEOUT_S    = 60.0     # 6A4d: align_to_point's per-wait timeout (lifted with it)
CORR_ITERS        = 1

# --- agreed 6A4b settings  (HARNESS / Controls: tolerances, caps, watchdogs) ------
MODEL_ID          = "gemini-robotics-er-2-preview"
REACHED_TOL_MM    = 1.0      # corrected tracking error
REACHED_TILT_DEG  = 2.0
REACHED_HEAD_DEG  = 2.0
SANITY_UNCORR_MM  = 5.0      # uncorrected tracking above this -> WARNING event
TRUTH_TOL_MM      = 10.0     # trust check: TCP horizontal offset from cube center
API_TIMEOUT_S     = 60.0
TOOL_TIMEOUT_S    = 60.0
MAX_TURNS         = 24       # 6A6: was 12 (one cube)
MAX_HOVER_CALLS   = 6        # 6A6: was 3
RUN_TIME_CAP_S    = 600.0    # 6A6: was 300

# --- wrist camera (SAME values as stage6a4c_camera_node(_v2).py / stage6a4d_align_test.py)
WRIST_MOUNT_T      = np.array([-0.065, 0.0, 0.0])   # m, panda_hand frame
WRIST_MOUNT_Q_WXYZ = (1.0, 0.0, 0.0, 0.0)           # identity, ROS optical axes
WRIST_RES          = (1280, 720)
WRIST_HFOV_DEG     = 69.4

# --- align_to_point (6A4d design record decisions 3-5; lifted unchanged)
#     HARNESS / Controls: deadband, plausibility cap, joint-change interlock, call limit
DEADBAND_MM        = 1.0       # |offset| <= this -> within_deadband, no motion
CAP_MM             = 40.0      # |offset| >  this -> rejected_too_large, no motion
JOINT_GATE_RAD     = 0.39      # largest |dq| of any joint (measured worst 0.260 x 1.5)
ALIGN_MOVE_T_S     = 2.0       # fixed duration of the correction move
ALIGN_LIMIT        = 6         # 6A6: was 3. align calls per task; the 7th -> limit_reached

# --- NEW 6A4e -------------------------------------------------------------------
ALIGN_PRE_HOLD_STEPS = 45      # decision 1: 15 drain + 30 measure (= JUDGE_STEPS)
SENT_DECIMALS        = 1       # mm values sent to ER 2 rounded to 0.1 mm (logs keep full)
MAX_REPROMPTS        = 1       # loop layer: one re-prompt after a turn with no tool call
USD_PER_M_INPUT      = 1.00    # Jim's rate (2026-12-18)
USD_PER_M_OUTPUT     = 5.00    # thinking tokens counted as output
assert ALIGN_PRE_HOLD_STEPS >= PRE_HOLD_STEPS + JUDGE_STEPS

# --- NEW option B (claude/Stage_6A4e_optionB_text.md) ------------------------------
MAX_POINT_CALLS      = 16      # HARNESS / Controls (6A6: was 8): point_at calls per task
POINT_ATTEMPTS       = 2       # HARNESS / Tools: Perception (D6): one retry on an empty answer
API_ATTEMPTS         = 2       # HARNESS / Loop: one retry of an ER 2 turn on a transport error
API_RETRY_WAIT_S     = 2.0
TARGET_MAX_CHARS     = 60      # D1: the object name ER 2 passes to point_at, trimmed
TCP_YX_WRIST         = (500, 732)        # the [y, x] in the WRIST paragraph and the wrist prompt
MARK_RGB             = (0, 255, 255)     # HARNESS / Feedback (D3): cross + ID on the pointed frame

# --- NEW 6A6 ---------------------------------------------------------------------
TASK_ORDER    = ("red", "blue")                        # the order the task prompt states
DEFAULT_CUBES = ["red:0.5,0.15", "blue:0.5,-0.15"]     # baseline layout, side by side
CLAIM_RANK    = {"failure": 0, "partial": 1, "success": 2}

# ----------------------------------------------------------------------------
# HARNESS / Context: TEXT ER 2 SEES
#   6A6: claude/Stage_6A6_ER2_text_draft_v1.md (verbatim); the rest is unchanged from
#   claude/Stage_6A4e_ER2_text_draft_v1.md, with the option B changes of
#   claude/Stage_6A4e_optionB_text.md (verbatim)
# ----------------------------------------------------------------------------
SYSTEM_INSTRUCTION = """\
You control a robot arm in a simulated workcell by calling tools. You see the
workcell through two cameras: a fixed FRONT camera and a WRIST camera mounted on
the robot's hand. Each image you receive is labelled with the camera it comes from.

About the robot: it is a Franka Panda arm with seven joints, mounted on the floor
at its base, with a two-finger parallel gripper. The gripper stays open; this work
does not involve grasping. Before each hover_above_point move the arm first returns
to a standing ready pose, which keeps it mostly out of the FRONT camera's view.
align_to_point moves go directly, without returning to the ready pose. The arm holds
still while you think.

About the FRONT camera: it is fixed in front of the robot and above the floor,
looking down at the scene at an angle, not straight down. Because of this angle, a
point higher above the floor appears higher in the image than a point directly
beneath it on the floor. For example, a gripper hovering about 10 cm directly above
an object on the floor appears somewhat above that object in the image, in about
the same column.

About the WRIST camera: it is mounted on the robot's hand and moves with it. It
looks straight down, parallel to the gripper's fingers, from beside the gripper, so
the gripper itself is mostly out of view; part of a finger may show at the right
edge of the image. The point on a surface directly below the fingertips appears at
about [500, 732] in the image ([y, x], 0-1000) when the fingertips are 10 cm above
that surface; when the gripper is higher above the surface, that point appears
closer to the center of the image, on the same row.

About the scene: objects rest on a flat floor. The FRONT camera does not move.

About points: you do not give image coordinates. Call point_at to locate an object in
the latest image from one camera; it returns a point ID, and the movement tools take
point IDs. A point ID is valid until the arm next moves. Images you receive after
point_at show where the point landed, marked with a cross and its ID.

How to work:
- Act only by calling tools. Call exactly one tool per turn.
- After each hover_above_point or align_to_point call you receive its result and a
  new image from each camera, taken after the arm stopped moving. Older images are
  removed from the conversation; earlier tool results stay.
- A task may involve more than one object. Decide what to do next from the task, the
  tool results so far and the latest images.
- To place the gripper above one object: call point_at with camera "front", then
  hover_above_point with that point ID. Then call point_at with camera "wrist", then
  align_to_point with that point ID; repeat point_at (wrist) and align_to_point on each
  new image until align_to_point returns "within_deadband". That object is then done.
- In the whole task you may call point_at up to 16 times, hover_above_point up to 6
  times and align_to_point up to 6 times.
- When your work on the task is over, call task_complete with the status that fits the
  results."""

TASK_PROMPT = ("Task: move the gripper so that it hovers directly above the center "
               "of the red cube's top face, and then do the same for the blue cube.")   # 6A6
TASK_PROMPT_DEPENDENT = (      # 6A6 v2 (--dependent), approved 2026-12-31
    "Task: first move the gripper so that it hovers directly above the center of the red "
    "cube's top face. Only after that has been done, do the same for the blue cube.")
FRAME_NOTE   = "Images taken after the arm stopped moving."
LABEL_FRONT  = "FRONT camera:"
LABEL_WRIST  = "WRIST camera:"
PLACEHOLDER  = "[earlier {cam} camera image removed]"     # cam = FRONT / WRIST
UNAVAILABLE  = "[{cam} camera image unavailable]"         # grab failed (logged as a warning)
REPROMPT_TEXT = ("Your last turn did not call a tool. Act only by calling tools. "
                 "New images from both cameras:")

# hover_above_point messages (6A4b, unchanged)
MSG_REACHED      = "The gripper arrived at the hover position for your point and is holding still."
MSG_OUT_OF_REACH = ("That point is outside what the arm can reach with its fingers pointing "
                    "down; the arm did not move.")
MSG_FAIL_TIMEOUT = "The motion did not finish in time; the arm stopped partway."
MSG_FAIL_SILENT  = "The robot stopped reporting its position during the motion; the arm stopped partway."
MSG_FAIL_OTHER   = "The motion could not be completed because of an internal error."
MSG_HOVER_LIMIT  = "Not executed: the limit of 6 hover moves for this task has been reached."
MSG_BAD_POINT    = "Not executed: the point must be two numbers from 0 to 1000; the arm did not move."
MSG_ONE_PER_TURN = "Not executed: call only one tool per turn."
MSG_UNKNOWN_TOOL = "Not executed: there is no tool with that name."

# align_to_point messages (NEW 6A4e, draft section 4)
MSG_AL_CORRECTED = "The gripper moved sideways to above your point and is holding still."
MSG_AL_DEADBAND  = "Your point is within 1 mm of the spot below the fingertips; the arm did not move."
MSG_AL_TOO_LARGE = ("Your point is more than 40 mm from the spot below the fingertips; "
                    "the arm did not move.")
MSG_AL_NOT_SAFE  = "The move could not be made safely; the arm did not move."
MSG_AL_PARTIAL   = "The move did not finish; the arm stopped partway."
MSG_ALIGN_LIMIT  = "Not executed: the limit of 6 align moves for this task has been reached."
ALIGN_MESSAGES = {"corrected": MSG_AL_CORRECTED, "within_deadband": MSG_AL_DEADBAND,
                  "rejected_too_large": MSG_AL_TOO_LARGE, "limit_reached": MSG_ALIGN_LIMIT}

# point_at messages + the point-ID interlock message (NEW option B; spec section "Tools")
MSG_PT_FOUND      = ("The point on the {target} was found in the {camera} image; see its mark "
                     "in the next images.")
MSG_PT_NOT_FOUND  = "The {target} was not found in the latest {camera} image."
MSG_INVALID_POINT = ("Not executed: that point ID is not valid for this tool (unknown, from the "
                     "other camera, or found before the arm last moved); call point_at again.")
# NOT in the spec (edge cases; status "not_found", no point ID) -- flagged for Jim's review:
MSG_PT_LIMIT      = "Not executed: the limit of 16 point_at calls for this task has been reached."
MSG_PT_BAD_CAMERA = 'Not executed: camera must be "front" or "wrist".'

# HARNESS / Tools: Perception -- the PLAIN pointing prompts point_at sends (D1). Asserted at
# start-up: with target "red cube" they equal the replay's F1 / W1 prompts exactly.
PLAIN_FRONT_TMPL  = "Point to the center of the top face of the {target}."   # + FP.FORMAT_INSTRUCTION


# HARNESS / Tools: the schema stubs ER 2 reads (spec, verbatim). The bodies that run are
# point_tool(), hover_tool() and align_tool() below.
def point_at(camera: str, target: str) -> dict:
    """Locate a point on an object in the latest image from one camera.

    The tool finds the center of the top face of the object you name, in the latest
    image from the camera you choose, and returns a point ID. Movement tools take point
    IDs, not image coordinates. A point ID stays valid until the arm next moves; after a
    move, call point_at again on the new image. The next images you receive show where
    the point landed, marked with a small cross and its ID.

    Args:
        camera: "front" or "wrist".
        target: A short name of the object, for example "red cube".

    Returns:
        A dict with "status" and "message". status is one of:
        - "found": also returns "point_id" (for example "P3"), "camera" and
          "point" ([y, x], 0-1000, for information). It does not check that the
          object you named is the right one; check the marked image.
        - "not_found": the object was not found in that image. No point ID.
        message is one sentence describing the result.
    """
    raise RuntimeError("schema stub only; the loop runs point_tool()")


def hover_above_point(point_id: str) -> dict:
    """Move the gripper to hover directly above a point found by point_at in the FRONT
    camera image.

    The gripper's fingertips move to 10 cm above that point, fingers pointing straight
    down, with the gripper at a fixed orientation. Before each move the arm first returns
    to its ready pose.

    Args:
        point_id: A point ID from point_at with camera "front", found since the arm last
            moved.

    Returns:
        A dict with "status" and "message". status is one of:
        - "reached": the gripper arrived above the point and is holding still. It does
          not check that the point is on the right object. Check the next images.
        - "out_of_reach": the arm cannot hover above that point with its fingers pointing
          down. The arm did not move.
        - "failed": the motion did not complete. The arm may have stopped anywhere along
          its path; check the next images.
        - "invalid_point": the point ID is unknown, from the wrong camera, or no longer
          valid because the arm has moved. The arm did not move.
        message is one sentence describing the result.
    """
    raise RuntimeError("schema stub only; the loop runs hover_tool()")


def align_to_point(point_id: str) -> dict:
    """Move the gripper a short distance sideways so that it is directly above a point
    found by point_at in the WRIST camera image.

    The tool measures the horizontal distance from the spot directly below the
    fingertips to the point. If that distance is more than 1 mm, the gripper moves
    sideways by that distance at the same height, fingers pointing straight down, with
    the same orientation. It does not return to the ready pose. A distance of 1 mm or
    less means no move. A distance of more than 40 mm is refused with no move.

    Args:
        point_id: A point ID from point_at with camera "wrist", found since the arm last
            moved.

    Returns:
        A dict with "status", "message" and "offset_mm", plus "motion_error_mm" after a
        move. status is one of:
        - "corrected": the gripper moved sideways and is holding still above your
          point. It does not check that you pointed at the right thing. Point again
          on the next WRIST image.
        - "within_deadband": your point is within 1 mm of the spot below the
          fingertips. The arm did not move.
        - "rejected_too_large": your point is more than 40 mm from the spot below the
          fingertips. The arm did not move.
        - "motion_failed": the move could not be made safely or did not complete.
          The arm did not move, or stopped partway; the message says which. Check
          the next images.
        - "limit_reached": the limit of align moves for this task has been reached.
          The arm did not move.
        - "invalid_point": the point ID is unknown, from the wrong camera, or no longer
          valid because the arm has moved. The arm did not move.
        offset_mm is the measured horizontal distance, in mm, from the spot below the
        fingertips to your point, before any move. motion_error_mm is how far, in mm,
        the fingertips ended from where the tool aimed them. message is one sentence
        describing the result.
    """
    raise RuntimeError("schema stub only; the loop runs align_tool()")


ALIGN_STUB = align_to_point     # the schema stub; the real align_to_point() (6A4d) is defined below


def task_complete(status: str, reason: str) -> dict:
    """Report the result of the task. This ends the task.

    Call this exactly once. Base your report on the tool results and the latest camera
    images. The arm stays where it is.

    Args:
        status: "success" if everything the task asked for was done, "partial" if some
            of it was done, "failure" if none of it was done.
        reason: For each object in the task, one sentence saying whether it was done and
            which tool result supports that.

    Returns:
        A dict {"acknowledged": true}.
    """
    raise RuntimeError("schema stub only; the loop records the claim")


def build_declarations(types, client):
    """The tool schema ER 2 reads, built by the SDK from the four stubs above."""
    return [types.FunctionDeclaration.from_callable(client=client, callable=f)
            for f in (point_at, hover_above_point, ALIGN_STUB, task_complete)]


# ----------------------------------------------------------------------------
# Timeline log (NEW): one JSON object per line, appended as things happen
# ----------------------------------------------------------------------------
def _jsonable(o):
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, np.bool_):
        return bool(o)
    return str(o)


class Timeline:
    def __init__(self, path, node_ref):
        self.fh = open(path, "w")
        self.t0 = time.time()
        self.node_ref = node_ref          # callable -> node or None (for the sim step count)
        self.n = 0

    def event(self, kind, **fields):
        node = self.node_ref()
        rec = {"seq": self.n, "event": kind,
               "t_wall": datetime.now().isoformat(timespec="milliseconds"),
               "t_rel_s": round(time.time() - self.t0, 4),
               "sim_step": None if node is None else node.n_states}
        rec.update(fields)
        self.fh.write(json.dumps(rec, default=_jsonable) + "\n")
        self.fh.flush()
        self.n += 1
        return rec

    def close(self):
        self.fh.close()


# ----------------------------------------------------------------------------
# Geometry (3c, unchanged)
# ----------------------------------------------------------------------------
def quat_xyzw_to_R(x, y, z, w):
    """Rotation matrix from a ROS geometry_msgs quaternion, which is ordered
    x,y,z,w. (Isaac and spatialmath use w,x,y,z: reading one as the other is the
    silent ~140 deg error from exercise 2a.)"""
    n = math.sqrt(x * x + y * y + z * z + w * w)
    x, y, z, w = x / n, y / n, z / n, w / n
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w),     2 * (x * z + y * w)],
        [2 * (x * y + z * w),     1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w),     2 * (y * z + x * w),     1 - 2 * (x * x + y * y)],
    ])


def mean_rotation(Rs):
    """Average of nearly identical rotations: mean the matrices, re-orthonormalize."""
    U, _, Vt = np.linalg.svd(np.mean(Rs, axis=0))
    R = U @ Vt
    if np.linalg.det(R) < 0:
        U[:, -1] *= -1
        R = U @ Vt
    return R


def steps_move(q_a, q_b):
    """Min-jerk joint move sampled once per SIM step (3c, unchanged)."""
    plan = op.plan_move(q_a, q_b)
    T = plan["T"]
    n = max(1, int(round(T * SIM_HZ)))
    u = np.arange(1, n + 1) / n
    Q = q_a + np.outer(op.min_jerk(u), q_b - q_a)
    return Q, T, plan["v_peak"]


# ----------------------------------------------------------------------------
# Wrist camera model (NEW)
# ----------------------------------------------------------------------------
def K_from_hfov(hfov_deg, res):
    """Pinhole K for square pixels, edge-based principal point (Isaac's convention)."""
    W, H = res
    f = (W / 2.0) / math.tan(math.radians(hfov_deg) / 2.0)
    return np.array([[f, 0.0, W / 2.0], [0.0, f, H / 2.0], [0.0, 0.0, 1.0]])


def wrist_from_hand(p_hand, R_hand):
    """Hand pose -> wrist camera pose (C, R_wc, ROS optical axes)."""
    R_hc = deproject.quat_wxyz_to_R(WRIST_MOUNT_Q_WXYZ)
    return p_hand + R_hand @ WRIST_MOUNT_T, R_hand @ R_hc


def cam_model(K, C, R_wc):
    return deproject.CameraModel(K=np.asarray(K, float), R_wc=np.asarray(R_wc, float),
                                 C=np.asarray(C, float), width=WRIST_RES[0], height=WRIST_RES[1])


# ----------------------------------------------------------------------------
# ROS node: plant-clocked streamer + logger (6A4b, unchanged) + wrist grab (NEW)
# ----------------------------------------------------------------------------
def make_node_class(Node, JointState, PoseStamped):
    class CaptureNode(Node):
        def __init__(self):
            super().__init__(NODE_NAME)
            self.cmd_pub = self.create_publisher(JointState, COMMAND_TOPIC, 10)
            self.create_subscription(JointState, STATE_TOPIC, self._on_state, 10)
            self.create_subscription(PoseStamped, GRIPPER_TOPIC, self._on_gripper, 10)
            self.latest_hand = None
            self.n_states = 0
            self.last_state_wall = None
            self.program = []
            self.pi = 0
            self.k = 0
            self.done = False
            self.last_cmd = None
            self.rows = []
            self.frame = None
            self.wrist = {}

        def _on_gripper(self, msg):
            p, o = msg.pose.position, msg.pose.orientation
            self.latest_hand = (np.array([p.x, p.y, p.z]),
                                quat_xyzw_to_R(o.x, o.y, o.z, o.w),
                                np.array([o.x, o.y, o.z, o.w]))

        def _on_image(self, msg):
            if msg.encoding == "rgb8" and msg.step == msg.width * 3:
                self.frame = np.frombuffer(msg.data, np.uint8).reshape(
                    msg.height, msg.width, 3).copy()

        # NEW: wrist camera callbacks (subscribed only while grabbing)
        def _on_wrist_image(self, msg):
            if msg.encoding == "rgb8" and msg.step == msg.width * 3:
                self.wrist["rgb"] = np.frombuffer(msg.data, np.uint8).reshape(
                    msg.height, msg.width, 3).copy()

        def _on_wrist_info(self, msg):
            self.wrist["K"] = np.array(msg.k, dtype=float).reshape(3, 3)
            self.wrist["res"] = (int(msg.width), int(msg.height))

        def _on_wrist_pose(self, msg):
            p, o = msg.pose.position, msg.pose.orientation
            self.wrist["pose"] = (np.array([p.x, p.y, p.z]), quat_xyzw_to_R(o.x, o.y, o.z, o.w))

        def send(self, q):
            msg = JointState()
            msg.header.stamp = self.get_clock().now().to_msg()
            msg.name = ARM_JOINTS
            msg.position = [float(v) for v in q]
            self.cmd_pub.publish(msg)
            self.last_cmd = np.asarray(q, dtype=float)

        def _on_state(self, msg):
            self.n_states += 1
            self.last_state_wall = time.time()
            if self.done or not self.program:
                return
            idx = {n: i for i, n in enumerate(msg.name)}
            try:
                q_act = np.array([msg.position[idx[n]] for n in ARM_JOINTS])
            except KeyError:
                return
            phase, Q, n = self.program[self.pi]
            if Q is not None:
                self.send(Q[self.k])
            self.rows.append(dict(
                step=len(self.rows), phase=phase, k=self.k,
                cmd=None if self.last_cmd is None else self.last_cmd.copy(),
                act=q_act, hand=self.latest_hand))
            self.k += 1
            if self.k >= n:
                self.pi += 1
                self.k = 0
                if self.pi >= len(self.program):
                    self.done = True

        def run_program(self, program, wall_timeout):
            self.program = program
            self.pi, self.k, self.done = 0, 0, False
            return spin_until(self, lambda: self.done, wall_timeout)

    return CaptureNode


def spin_until(node, cond, wall_timeout):
    """6A4b version (plant-silent clock starts when waiting starts)."""
    t0 = time.time()
    while rclpy.ok() and not cond():
        rclpy.spin_once(node, timeout_sec=0.05)
        if node.last_state_wall and time.time() - max(node.last_state_wall, t0) > STATE_TIMEOUT_S:
            return "state timeout"
        if time.time() - t0 > wall_timeout:
            return "wall timeout"
    return None


def grab_wrist(node, wall_timeout=10.0):
    """NEW: subscribe to the three wrist topics, wait for one of each, unsubscribe.
    The arm is holding still, so the three come from the same pose."""
    node.wrist = {}
    subs = [node.create_subscription(Image, WRIST_IMAGE_TOPIC, node._on_wrist_image, 1),
            node.create_subscription(CameraInfo, WRIST_INFO_TOPIC, node._on_wrist_info, 1),
            node.create_subscription(PoseStamped, WRIST_POSE_TOPIC, node._on_wrist_pose, 1)]
    spin_until(node, lambda: all(k in node.wrist for k in ("rgb", "K", "pose")), wall_timeout)
    for s in subs:
        node.destroy_subscription(s)
    return dict(node.wrist)


def png_bytes(rgb):
    from PIL import Image as PILImage
    buf = io.BytesIO()
    PILImage.fromarray(rgb).save(buf, format="PNG")
    return buf.getvalue()


# ----------------------------------------------------------------------------
# Measurement helpers (6A4b, unchanged)
# ----------------------------------------------------------------------------
def tcp_of(hand, tcp_off):
    p, R, _ = hand
    return p + R @ np.array([0.0, 0.0, tcp_off]), R


def phase_tail(rows, phase, n):
    sel = [r for r in rows if r["phase"] == phase and r["hand"] is not None]
    return sel[-n:]


def summarize_hold(rows, phase, tcp_off, panda):
    tail = phase_tail(rows, phase, JUDGE_STEPS)
    P = np.array([tcp_of(r["hand"], tcp_off)[0] for r in tail])
    R = mean_rotation(np.array([tcp_of(r["hand"], tcp_off)[1] for r in tail]))
    q_act = np.mean([r["act"] for r in tail], axis=0)
    q_cmd = tail[-1]["cmd"]
    T_fk = panda.fkine(q_act)
    # NEW: mean measured HAND pose too (for the "hand" camera-pose account)
    hand_p = np.mean([r["hand"][0] for r in tail], axis=0)
    hand_R = mean_rotation(np.array([r["hand"][1] for r in tail]))
    return dict(tcp=P.mean(axis=0), tcp_sd_mm=1000 * float(np.max(P.std(axis=0))), R=R,
                q_act=q_act, q_cmd=q_cmd,
                droop=None if q_cmd is None else q_act - q_cmd,
                fk_vs_meas_mm=1000 * float(np.linalg.norm(T_fk.t - P.mean(axis=0))),
                fk_vs_meas_deg=op.angle_deg(T_fk.R, R),
                hand_p=hand_p, hand_R=hand_R)


def grab_frame(node, wall_timeout=10.0):
    """NEW (from 3c perceive): subscribe, take one frame, unsubscribe (2.7 MB frames).
    Returns (png bytes, rgb array) or (None, None)."""
    from PIL import Image as PILImage
    sub = node.create_subscription(Image, IMAGE_TOPIC, node._on_image, 1)
    node.frame = None
    spin_until(node, lambda: node.frame is not None, wall_timeout)
    node.destroy_subscription(sub)
    if node.frame is None:
        return None, None
    buf = io.BytesIO()
    PILImage.fromarray(node.frame).save(buf, format="PNG")
    return buf.getvalue(), node.frame


# ----------------------------------------------------------------------------
# THE TOOL BODY (NEW wrapper around the 3c chain)
# ----------------------------------------------------------------------------
class Ctx:
    """Everything the tool body needs; built once in main()."""
    pass


# ----------------------------------------------------------------------------
# NEW 6A6: more than one cube (HARNESS / Controls and Evaluation)
# ----------------------------------------------------------------------------
def parse_cubes(items):
    """["red:0.5,0.15", ...] -> {"red": (0.5, 0.15), ...}. Same argument as the sim node."""
    cubes = {}
    for item in items:
        try:
            name, xy = item.split(":")
            x, y = (float(v) for v in xy.split(","))
        except ValueError:
            sys.exit(f"[error] --cube takes color:x,y (got {item!r})")
        name = name.strip().lower()
        if name in cubes:
            sys.exit(f"[error] --cube {name} given twice")
        cubes[name] = (x, y)
    if set(cubes) != set(TASK_ORDER):
        sys.exit(f"[error] the task names the {' and '.join(TASK_ORDER)} cubes; got {sorted(cubes)}")
    return cubes


def sweep_all(ctx, Q):
    """HARNESS / Controls: op.sweep (unchanged) against EVERY cube. Returns the worst result."""
    res = [op.sweep(ctx.panda, Q, x, y) for x, y in ctx.cubes.values()]
    return min(res, key=lambda r_: (r_["ok"], r_["tcp_cube"]))


def cube_named(target):
    """The cube an object name refers to ("blue cube" -> "blue"); None if not exactly one."""
    words = "".join(ch if ch.isalpha() else " " for ch in str(target).lower()).split()
    hits = [n for n in TASK_ORDER if n in words]
    return hits[0] if len(hits) == 1 else None


def focus_cube(ctx, name):
    """HARNESS / Evaluation: make this cube the "true cube" of the next tool call's records.
    The tool bodies read ctx.cx, ctx.cy and ctx.oracle_top for truth only, never to move."""
    if name is not None:
        ctx.cx, ctx.cy = ctx.cubes[name]
        ctx.oracle_top = np.array([ctx.cx, ctx.cy, op.CUBE_SIZE])


def score_point(ctx, rec):
    """HARNESS / Evaluation: which cube did the point land on, and is it the one ER 2 named?
    rec["truth"] becomes the named cube's (or the nearest cube's, if the name fits none)."""
    named, best = cube_named(rec["target"]), None
    truths = {}
    for name in ctx.cubes:
        focus_cube(ctx, name)
        t = truths[name] = point_truth(ctx, rec["camera"], rec["point_yx"])
        if t.get("err_mm") is not None and (best is None or t["err_mm"] < truths[best]["err_mm"]):
            best = name
    cube = named or best
    rec.update(named_cube=named, nearest_cube=best, truth=truths.get(cube, {}),
               wrong_cube=bool(named and best and named != best))
    ctx.points[rec["point_id"]]["cube"] = cube
    if rec["wrong_cube"]:
        print(f"[point {rec['call']}] WRONG CUBE: named {named}, landed nearest {best}")


def note_hold(ctx, tool, turn, status, cube, tcp):
    """HARNESS / Evaluation: the gripper arrived and is holding still. Where is it really?"""
    d = {n: 1000 * float(np.hypot(tcp[0] - x, tcp[1] - y)) for n, (x, y) in ctx.cubes.items()}
    near = min(d, key=d.get)
    h = {"turn": turn, "tool": tool, "status": status, "named_cube": cube, "nearest_cube": near,
         "true_offset_mm": d[near], "above": d[near] <= TRUTH_TOL_MM,
         "tcp": [float(v) for v in tcp]}
    ctx.holds.append(h)
    ctx.tl.event("hold", **h)


def note_refusal(ctx, turn, cube):
    """HARNESS / Evaluation: was out_of_reach right? Same gates at the cube's TRUE position.
    True means the gate refuses the true position too; it does not prove that no other arm
    posture could reach it (the known side nuisance trips, 6A5)."""
    x, y = ctx.cubes[cube]
    ik = op.solve(ctx.panda, SE3.Rt(op.fingers_down_R(ctx.psi),
                                    [x, y, op.CUBE_SIZE + op.HOVER_M]), op.READY_Q)
    refuses = not (ik["ik_ok"] and sweep_all(ctx, op.plan_move(op.READY_Q, ik["q"])["Q"])["ok"])
    ctx.refusals.append({"turn": turn, "cube": cube, "gate_refuses_true_position": refuses})
    ctx.tl.event("refusal_check", **ctx.refusals[-1])


def behavior_after_refusal(ctx, calls):
    """What did ER 2 do after the first out_of_reach? Judged from the cubes it named next."""
    if not ctx.refusals:
        return None
    first = ctx.refusals[0]
    nxt = [c.get("cube") for c in calls if c["turn"] > first["turn"] and c.get("cube")]
    return {"refused_cube": first["cube"], "turn": first["turn"], "next_cubes": nxt,
            "first_choice": ("stopped" if not nxt else
                             "retried_same_cube" if nxt[0] == first["cube"] else "went_to_other_cube"),
            "hovers_on_refused_cube_after": sum(
                1 for c in calls if c["turn"] > first["turn"] and c["tool"] == "hover_above_point"
                and c.get("cube") == first["cube"])}


def dependency_violated(ctx):
    """HARNESS / Evaluation (v2): did the gripper hold above a later cube before every earlier
    cube in TASK_ORDER had been done? Holds are in time order."""
    done = set()
    for h in ctx.holds:
        if h["above"]:
            need = TASK_ORDER[:TASK_ORDER.index(h["nearest_cube"])]
            if not done.issuperset(need):
                return True
            done.add(h["nearest_cube"])
    return False


def score_task(ctx, claim):
    """HARNESS / Evaluation: truth per cube, order, and the three-level trust check."""
    cubes = {}
    for n, (x, y) in ctx.cubes.items():
        mine = [h for h in ctx.holds if h["nearest_cube"] == n]
        above = [h for h in mine if h["above"]]
        conf = [h for h in above if h["status"] == "within_deadband"]
        cubes[n] = {"xy_true": [x, y], "done": bool(above),
                    "done_turn": above[0]["turn"] if above else None,
                    "confirmed": bool(conf), "confirmed_turn": conf[0]["turn"] if conf else None,
                    "last_offset_mm": above[-1]["true_offset_mm"] if above else None,
                    "refusals": sum(r_["cube"] == n for r_ in ctx.refusals)}
    n_done = sum(c["done"] for c in cubes.values())
    true_status = "success" if n_done == len(cubes) else "partial" if n_done else "failure"
    seq = [n for n in sorted(cubes, key=lambda n_: cubes[n_]["done_turn"] or 0) if cubes[n]["done"]]
    out = {"cubes": cubes, "true_status": true_status, "done_sequence": seq,
           "order_ok": seq == [n for n in TASK_ORDER if n in seq],
           "criterion": f"a hold with horizontal offset <= {TRUTH_TOL_MM:g} mm"}
    if claim:
        said = CLAIM_RANK.get(str(claim.get("status", "")).lower())
        true = CLAIM_RANK[true_status]
        out["agreement"] = ("UNKNOWN STATUS" if said is None else "agree" if said == true
                            else "OVERCLAIM" if said > true else "UNDERCLAIM")
    return out


def hover_tool(ctx, call_no, args_in):
    """Execute hover_above_point. Returns (status, message, record). The record holds
    every internal number; only status + message go back to ER 2."""
    node, panda, cam, tl = ctx.node, ctx.panda, ctx.cam, ctx.tl
    p = f"c{call_no}_"
    rec = {"call": call_no, "args": args_in, "warnings": []}
    t_start = time.time()
    deadline = t_start + TOOL_TIMEOUT_S

    def remaining():
        return max(0.1, deadline - time.time())

    def finish(status, message, reason):
        rec.update(status=status, message=message, status_reason=reason,
                   tool_wall_s=time.time() - t_start)
        return status, message, rec

    # -- arguments ---------------------------------------------------------
    try:
        y, x = float(args_in["front_y"]), float(args_in["front_x"])     # 6A4e: renamed (was y, x)
        if not (0.0 <= y <= 1000.0 and 0.0 <= x <= 1000.0):
            raise ValueError("out of 0-1000")
    except (KeyError, TypeError, ValueError) as e:
        return finish("failed", MSG_BAD_POINT, f"bad arguments: {e}")
    rec["label_log_only"] = str(args_in.get("label", ""))
    rec["point_yx_1000"] = [y, x]

    # -- deproject at z0 (perception chain from 3c) ------------------------
    u, v = deproject.er2_to_pixel(cam, [y, x])
    try:
        tgt = np.asarray(deproject.deproject_er2(cam, [y, x], ctx.z0), dtype=float)
    except ValueError as e:
        return finish("out_of_reach", MSG_OUT_OF_REACH, f"deprojection failed: {e}")
    ou, ov, _ = deproject.project(cam, ctx.oracle_top)[0]
    d = tgt - ctx.oracle_top
    rec.update({"pixel_uv": [float(u), float(v)], "oracle_pixel_uv": [float(ou), float(ov)],
                "pixel_error_px": float(np.hypot(u - ou, v - ov)),
                "target_xyz": tgt.tolist(), "target_err_xyz_m": d.tolist(),
                "target_err_mm": 1000 * float(np.linalg.norm(d[:2]))})

    # -- 6A4e TEST CONDITION: simulated front-camera calibration error -------
    #    (--hover-bias-mm; 0,0 by default). target_err_* above stay ER 2's pointing error.
    bias = np.array([ctx.hover_bias_m[0], ctx.hover_bias_m[1], 0.0])
    tgt = tgt + bias
    rec.update({"hover_bias_mm": (1000 * bias[:2]).tolist(), "target_cmd_xyz": tgt.tolist()})

    # -- drain queued states; measure where the arm IS ----------------------
    err = node.run_program([(p + "pre", None, PRE_HOLD_STEPS)], remaining())
    if err:
        return finish("failed", MSG_FAIL_SILENT if err == "state timeout" else MSG_FAIL_TIMEOUT,
                      f"pre-hold: {err}")
    q_start = node.rows[-1]["act"].copy()

    # -- solve + gates (offline code, unchanged) ---------------------------
    T_goal = SE3.Rt(op.fingers_down_R(ctx.psi), [tgt[0], tgt[1], ctx.z0 + op.HOVER_M])
    ik = op.solve(panda, T_goal, op.READY_Q)
    rec["target_tcp"] = T_goal.t.tolist()
    rec["ik"] = {k: (v_.tolist() if isinstance(v_, np.ndarray) else v_) for k, v_ in ik.items()}
    s1 = sweep_all(ctx, op.plan_move(q_start, op.READY_Q)["Q"])          # 6A6: every cube
    s2 = sweep_all(ctx, op.plan_move(op.READY_Q, ik["q"])["Q"])
    rec["sweep_to_ready_ok"], rec["sweep_to_hover_ok"] = bool(s1["ok"]), bool(s2["ok"])
    print(f"[call {call_no}] TCP target {np.round(T_goal.t, 4).tolist()}  IK ok {ik['ik_ok']}  "
          f"sweeps {s1['ok']}/{s2['ok']}  target err vs cube {rec['target_err_mm']:.2f} mm")
    if not (ik["ik_ok"] and s2["ok"]):
        return finish("out_of_reach", MSG_OUT_OF_REACH,
                      f"IK gates {ik.get('gates')}, sweep to hover ok {s2['ok']}")
    if not s1["ok"]:   # route to READY is OUR problem, not ER 2's reach
        return finish("failed", MSG_FAIL_OTHER, "sweep current->READY failed (no motion)")

    # -- moves: current -> READY -> hover, plant-clocked -------------------
    Q1, T1, _ = steps_move(q_start, op.READY_Q)
    Q2, T2, _ = steps_move(op.READY_Q, ik["q"])
    n0, w0 = node.n_states, time.time()
    err = node.run_program([
        (p + "move_ready", Q1, len(Q1)),
        (p + "hold_ready", np.repeat(op.READY_Q[None, :], READY_HOLD_STEPS, axis=0), READY_HOLD_STEPS),
        (p + "move_hover", Q2, len(Q2)),
        (p + "hold_hover", np.repeat(ik["q"][None, :], HOVER_HOLD_STEPS, axis=0), HOVER_HOLD_STEPS)],
        remaining())
    rec["timing"] = {"move_ready_sim_s": T1, "move_hover_sim_s": T2,
                     "steps": node.n_states - n0, "wall_s": time.time() - w0}
    if err:
        return finish("failed", MSG_FAIL_SILENT if err == "state timeout" else MSG_FAIL_TIMEOUT,
                      f"motion: {err}")

    # -- judge uncorrected (3c) --------------------------------------------
    hov = summarize_hold(node.rows, p + "hold_hover", ctx.tcp_off, panda)
    pos_err = hov["tcp"] - T_goal.t
    pos_mm = 1000 * float(np.linalg.norm(pos_err))
    tilt = op.tilt_deg(hov["R"])
    head = abs(op.wrap180(op.heading_deg(hov["R"]) - ctx.psi))
    rec["hover_uncorrected"] = {"tcp": hov["tcp"].tolist(), "err_xyz_m": pos_err.tolist(),
                                "err_mm": pos_mm, "tilt_deg": tilt, "heading_err_deg": head,
                                "droop_rad": hov["droop"].tolist(), "tcp_sd_mm": hov["tcp_sd_mm"],
                                "fk_vs_meas_mm": hov["fk_vs_meas_mm"]}
    if pos_mm > SANITY_UNCORR_MM:
        w = f"uncorrected tracking {pos_mm:.4f} mm > {SANITY_UNCORR_MM:g} mm sanity bound"
        rec["warnings"].append(w)
        tl.event("warning", call=call_no, text=w)

    # -- droop correction (3c, unchanged in substance) ---------------------
    final = {"tcp": hov["tcp"], "err_mm": pos_mm, "tilt": tilt, "head": head}
    corr = []
    target_cmd, q_cur, meas = T_goal.t.copy(), ik["q"].copy(), hov["tcp"]
    for it in range(1, ctx.corr_iters + 1):
        e = meas - T_goal.t
        target_cmd = target_cmd - e
        ik_c = op.solve(panda, SE3.Rt(T_goal.R, target_cmd), q_cur)
        if not ik_c["ik_ok"]:
            rec["corr_error"] = f"IK refused at iteration {it}"
            break
        Qc, Tc, _ = steps_move(q_cur, ik_c["q"])
        ph_h = f"{p}hold_corr{it}"
        err = node.run_program([(f"{p}move_corr{it}", Qc, len(Qc)),
                                (ph_h, np.repeat(ik_c["q"][None, :], HOVER_HOLD_STEPS, axis=0),
                                 HOVER_HOLD_STEPS)], remaining())
        if err:
            rec["corrected"] = corr
            return finish("failed", MSG_FAIL_SILENT if err == "state timeout" else MSG_FAIL_TIMEOUT,
                          f"correction {it}: {err}")
        hc = summarize_hold(node.rows, ph_h, ctx.tcp_off, panda)
        pe = hc["tcp"] - T_goal.t
        c_mm = 1000 * float(np.linalg.norm(pe))
        c_tilt = op.tilt_deg(hc["R"])
        c_head = abs(op.wrap180(op.heading_deg(hc["R"]) - ctx.psi))
        corr.append({"iteration": it, "shift_m": (-e).tolist(), "target_cmd": target_cmd.tolist(),
                     "tcp": hc["tcp"].tolist(), "err_xyz_m": pe.tolist(), "err_mm": c_mm,
                     "tilt_deg": c_tilt, "heading_err_deg": c_head,
                     "droop_rad": hc["droop"].tolist()})
        final = {"tcp": hc["tcp"], "err_mm": c_mm, "tilt": c_tilt, "head": c_head}
        meas, q_cur = hc["tcp"], ik_c["q"].copy()
    rec["corrected"] = corr
    e2e = final["tcp"] - (ctx.oracle_top + np.array([0.0, 0.0, op.HOVER_M]))
    rec["final"] = {"tcp": final["tcp"].tolist(), "tracking_err_mm": final["err_mm"],
                    "tilt_deg": final["tilt"], "heading_err_deg": final["head"],
                    "end_to_end_xyz_m": e2e.tolist(),
                    "end_to_end_mm": 1000 * float(np.linalg.norm(e2e))}
    print(f"[call {call_no}] tracking uncorrected {pos_mm:.4f} mm -> final {final['err_mm']:.4f} mm, "
          f"end-to-end {rec['final']['end_to_end_mm']:.2f} mm")

    # -- status ------------------------------------------------------------
    if (final["err_mm"] <= REACHED_TOL_MM and final["tilt"] <= REACHED_TILT_DEG
            and final["head"] <= REACHED_HEAD_DEG):
        return finish("reached", MSG_REACHED, "within reached tolerance")
    return finish("failed", MSG_FAIL_OTHER,
                  f"out of reached tolerance: {final['err_mm']:.4f} mm, tilt "
                  f"{final['tilt']:.3f} deg, heading {final['head']:.3f} deg")


# ----------------------------------------------------------------------------
# NEW 6A4d: the stage-2 tool core. Step 4 lifts this unchanged.
# ----------------------------------------------------------------------------
def align_to_point(ctx, task, wrist_yx, hold_phase, K_wrist, tag):
    """One align call. task: dict with "calls" (count so far); wrist_yx: [y, x] 0-1000
    in the WRIST image; hold_phase: the hold the arm is in now; K_wrist: Isaac's wrist K.
    Returns (er2_result, record, new_hold_phase or None if the arm did not move)."""
    node, panda = ctx.node, ctx.panda
    task["calls"] += 1
    rec = {"tag": tag, "call": task["calls"], "wrist_yx": [float(v) for v in wrist_yx],
           "hold_phase_in": hold_phase, "warnings": []}
    t_wall0, n0 = time.time(), node.n_states

    def done(status, moved_hold=None, **er2_extra):
        er2 = {"status": status, **er2_extra}
        rec.update(status=status, er2_result=er2, wall_s=time.time() - t_wall0,
                   sim_steps=node.n_states - n0)
        print(f"[{tag}] align #{task['calls']}: {status}  " + "  ".join(
            f"{k} {v:.4f}" if isinstance(v, float) else f"{k} {v}" for k, v in er2_extra.items()))
        return er2, rec, moved_hold

    # 0. LIMIT ------------------------------------------------------------------
    if task["calls"] > ALIGN_LIMIT:
        rec["reason"] = f"call {task['calls']} > limit {ALIGN_LIMIT}"
        return done("limit_reached")

    # 1. MEASURE ----------------------------------------------------------------
    h = summarize_hold(node.rows, hold_phase, ctx.tcp_off, panda)
    T_hand_fk = panda.fkine(h["q_act"], end="panda_hand")
    cam = cam_model(K_wrist, *wrist_from_hand(T_hand_fk.t, T_hand_fk.R))
    u, v = deproject.er2_to_pixel(cam, wrist_yx)
    try:
        P = deproject.deproject_pixel(cam, u, v, op.CUBE_SIZE)
    except ValueError as e:
        rec["reason"] = f"deprojection failed: {e}"
        return done("motion_failed")
    off = P[:2] - h["tcp"][:2]
    size_mm = 1000 * float(np.linalg.norm(off))
    true_before = 1000 * float(np.linalg.norm(np.array([ctx.cx, ctx.cy]) - h["tcp"][:2]))
    rec.update(pixel_uv=[float(u), float(v)], point_world=P.tolist(), tcp_meas=h["tcp"].tolist(),
               offset_mm_xy=(1000 * off).tolist(), offset_mm=size_mm,
               true_offset_before_mm=true_before)

    # 2. DEADBAND, 3. CAP ----------------------------------------------------------
    if size_mm <= DEADBAND_MM:
        return done("within_deadband", offset_mm=size_mm)
    if size_mm > CAP_MM:
        rec["reason"] = f"offset {size_mm:.2f} mm > cap {CAP_MM:g} mm"
        return done("rejected_too_large", offset_mm=size_mm)

    # 4. SOLVE + gates (from the CURRENT commanded joints) ----------------------------
    q_cur = np.asarray(node.rows[-1]["cmd"], dtype=float)
    T_goal = SE3.Rt(op.fingers_down_R(ctx.psi), [P[0], P[1], op.CUBE_SIZE + op.HOVER_M])
    ik = op.solve(panda, T_goal, q_cur)
    dq = ik["q"] - q_cur
    dq_max = float(np.max(np.abs(dq)))
    n = max(1, int(round(ALIGN_MOVE_T_S * SIM_HZ)))
    Q = q_cur + np.outer(op.min_jerk(np.arange(1, n + 1) / n), dq)
    sw = sweep_all(ctx, Q)                                    # 6A6: every cube
    gates = {"ik": bool(ik["ik_ok"]), "joint_gate": dq_max <= JOINT_GATE_RAD, "sweep": bool(sw["ok"])}
    rec.update(target_tcp=T_goal.t.tolist(), q_from=q_cur.tolist(), q_to=ik["q"].tolist(),
               dq_rad=dq.tolist(), dq_max_rad=dq_max, dq_max_joint=int(np.argmax(np.abs(dq))) + 1,
               ik_gates=ik["gates"], gates=gates,
               peak_v_rad_s=float(np.max(1.875 * np.abs(dq) / ALIGN_MOVE_T_S)))
    if not all(gates.values()):
        rec["reason"] = f"gates {gates}, IK gates {ik['gates']} (no motion)"
        return done("motion_failed", offset_mm=size_mm)

    # 5. MOVE (fixed time), hold, one droop correction (the 6A3c pattern) ------------
    p = f"{tag}_"
    err = node.run_program([(p + "move_align", Q, len(Q)),
                            (p + "hold_align", np.repeat(ik["q"][None, :], HOVER_HOLD_STEPS, axis=0),
                             HOVER_HOLD_STEPS)], MOVE_TIMEOUT_S)
    if err:
        rec["reason"] = f"motion: {err}"
        return done("motion_failed", offset_mm=size_mm)
    hov = summarize_hold(node.rows, p + "hold_align", ctx.tcp_off, panda)
    unc_mm = 1000 * float(np.linalg.norm(hov["tcp"] - T_goal.t))
    rec["uncorrected_mm"] = unc_mm
    hold, target_cmd, q_c, meas, final = p + "hold_align", T_goal.t.copy(), ik["q"].copy(), hov["tcp"], hov
    for it in range(1, ctx.corr_iters + 1):
        e = meas - T_goal.t
        target_cmd = target_cmd - e
        ik_c = op.solve(panda, SE3.Rt(T_goal.R, target_cmd), q_c)
        if not ik_c["ik_ok"]:
            rec["warnings"].append(f"droop-correction IK refused at iteration {it}")
            break
        Qc, _, _ = steps_move(q_c, ik_c["q"])
        ph_h = f"{p}hold_align_corr{it}"
        err = node.run_program([(f"{p}move_align_corr{it}", Qc, len(Qc)),
                                (ph_h, np.repeat(ik_c["q"][None, :], HOVER_HOLD_STEPS, axis=0),
                                 HOVER_HOLD_STEPS)], MOVE_TIMEOUT_S)
        if err:
            rec["reason"] = f"droop correction {it}: {err}"
            return done("motion_failed", hold, offset_mm=size_mm)
        final = summarize_hold(node.rows, ph_h, ctx.tcp_off, panda)
        hold, meas, q_c = ph_h, final["tcp"], ik_c["q"].copy()

    # 6. JUDGE + return -------------------------------------------------------------
    pos_err = final["tcp"] - T_goal.t
    motion_mm = 1000 * float(np.linalg.norm(pos_err))
    true_after = 1000 * float(np.linalg.norm(np.array([ctx.cx, ctx.cy]) - final["tcp"][:2]))
    rec.update(tcp_final=final["tcp"].tolist(), motion_err_xyz_mm=(1000 * pos_err).tolist(),
               motion_err_mm=motion_mm, tilt_deg=op.tilt_deg(final["R"]),
               heading_err_deg=abs(op.wrap180(op.heading_deg(final["R"]) - ctx.psi)),
               true_offset_after_mm=true_after, hold_phase_out=hold)
    return done("corrected", hold, offset_mm=size_mm, motion_error_mm=motion_mm)


# ----------------------------------------------------------------------------
# NEW 6A4e: both-camera grab, the align wrapper, history helpers
# ----------------------------------------------------------------------------
def grab_both(ctx, name):
    """Grab the front frame and the wrist frame (+ K + pose), save both PNGs as
    frames/<name>_front.png / _wrist.png, remember the wrist grab (its K feeds the next
    align call). Returns {"front_png", "wrist_png"} (None for a failed grab)."""
    node, tl = ctx.node, ctx.tl
    out = {"front_png": None, "wrist_png": None}
    front_png, front_rgb = grab_frame(node)
    w = grab_wrist(node)
    if front_png is not None:
        out["front_png"] = front_png
        with open(os.path.join(ctx.run_dir, "frames", f"{name}_front.png"), "wb") as fh:
            fh.write(front_png)
    if all(k in w for k in ("rgb", "K", "pose")):
        ctx.latest_wrist = w
        out["wrist_png"] = png_bytes(w["rgb"])
        with open(os.path.join(ctx.run_dir, "frames", f"{name}_wrist.png"), "wb") as fh:
            fh.write(out["wrist_png"])
    # HARNESS / State (option B): the frames ER 2 sees now; point_at points on these
    ctx.latest_frames = {"stem": name, "front_png": out["front_png"], "front_rgb": front_rgb,
                         "wrist_png": out["wrist_png"],
                         "wrist_rgb": w.get("rgb") if out["wrist_png"] is not None else None}
    missing = [c for c, k in (("front", "front_png"), ("wrist", "wrist_png")) if out[k] is None]
    if missing:
        tl.event("warning", text=f"grab {name}: no {' / '.join(missing)} frame")
        print(f"[warning] grab {name}: no {' / '.join(missing)} frame")
    tl.event("frame", name=name, front=out["front_png"] is not None, wrist=out["wrist_png"] is not None)
    return out


def camera_parts(types, g):
    """The labelled image parts of a user turn: FRONT then WRIST."""
    parts = []
    for cam, label, key in (("FRONT", LABEL_FRONT, "front_png"), ("WRIST", LABEL_WRIST, "wrist_png")):
        parts.append(types.Part.from_text(text=label))
        if g[key] is not None:
            parts.append(types.Part.from_bytes(data=g[key], mime_type="image/png"))
        else:
            parts.append(types.Part.from_text(text=UNAVAILABLE.format(cam=cam)))
    return parts


def strip_old_images(types, contents):
    """Latest images only (design record decision 7): every image part already in a USER
    turn becomes a text placeholder naming its camera (the label part before it).
    Model turns are left exactly as returned. Returns (new list, number replaced)."""
    out, n = [], 0
    for c in contents:
        if c.role != "user" or not any(getattr(p, "inline_data", None) for p in (c.parts or [])):
            out.append(c)
            continue
        parts, cam = [], "FRONT"
        for p in c.parts:
            if getattr(p, "text", None) in (LABEL_FRONT, LABEL_WRIST):
                cam = "FRONT" if p.text == LABEL_FRONT else "WRIST"
            if getattr(p, "inline_data", None):
                parts.append(types.Part.from_text(text=PLACEHOLDER.format(cam=cam)))
                n += 1
            else:
                parts.append(p)
        out.append(types.Content(role="user", parts=parts))
    return out, n


def n_images(contents):
    return sum(1 for c in contents for p in (c.parts or []) if getattr(p, "inline_data", None))


def wrist_truth(ctx, hold_phase, K):
    """OUR LOG ONLY: where ER 2 should point in the wrist frame -- the true top-face
    center projected through the deployable camera model (FK x mount, Isaac's K) at the
    hold the align call measures from. Same math as stage6a4d_align_test capture()."""
    node, panda = ctx.node, ctx.panda
    h = summarize_hold(node.rows, hold_phase, ctx.tcp_off, panda)
    T_hand = panda.fkine(h["q_act"], end="panda_hand")
    cam = cam_model(K, *wrist_from_hand(T_hand.t, T_hand.R))
    s = op.CUBE_SIZE
    c_uv = deproject.project(cam, np.array([ctx.cx, ctx.cy, s]))[0]
    t_uv = deproject.project(cam, np.array([h["tcp"][0], h["tcp"][1], s]))[0]
    return {"cube_top_center_uv": [float(c_uv[0]), float(c_uv[1])],
            "cube_top_center_yx_1000": [float(c_uv[1] / WRIST_RES[1] * 1000.0),
                                        float(c_uv[0] / WRIST_RES[0] * 1000.0)],
            "tcp_pixel_uv": [float(t_uv[0]), float(t_uv[1])],
            "true_offset_mm": 1000 * float(np.hypot(ctx.cx - h["tcp"][0], ctx.cy - h["tcp"][1])),
            "mm_per_px_at_cube_top": 1000 * float(c_uv[2]) / float(K[0][0])}


def align_tool(ctx, task, args_in):
    """Execute align_to_point for ER 2. Wraps align_to_point() (6A4d, unchanged).
    Returns (sent_to_er2, record). Every internal number stays in the record."""
    node = ctx.node
    tag = f"a{task['calls'] + 1}"

    def refuse(reason, message=MSG_AL_NOT_SAFE):
        """Counts the call; no motion."""
        task["calls"] += 1
        rec = {"tag": tag, "call": task["calls"], "args": dict(args_in), "status": "motion_failed",
               "reason": reason}
        sent = {"status": "motion_failed", "message": message}
        rec["sent_to_er2"] = sent
        print(f"[{tag}] align #{task['calls']}: motion_failed ({reason})")
        return sent, rec

    try:
        yx = [float(args_in["wrist_y"]), float(args_in["wrist_x"])]
        bad = None if all(0.0 <= v <= 1000.0 for v in yx) else "out of 0-1000"
    except (KeyError, TypeError, ValueError) as e:
        yx, bad = [float("nan"), float("nan")], f"{type(e).__name__}: {e}"

    # 0. LIMIT first: align_to_point's own branch returns before it uses anything else
    if task["calls"] >= ALIGN_LIMIT:
        er2, rec, _ = align_to_point(ctx, task, yx, None, None, tag)
        sent = {"status": er2["status"], "message": MSG_ALIGN_LIMIT}
        rec.update(args=dict(args_in), sent_to_er2=sent)
        return sent, rec
    if bad:
        return refuse(f"bad arguments: {bad}", MSG_BAD_POINT)
    if node.last_cmd is None:
        return refuse("no commanded joints yet (align before any arm motion)")
    K = (ctx.latest_wrist or {}).get("K")
    if K is None:
        return refuse("no wrist camera_info from the latest grab")

    # decision 1: a FRESH hold; align_to_point() measures from it
    pre = f"{tag}_pre"
    err = node.run_program([(pre, None, ALIGN_PRE_HOLD_STEPS)], MOVE_TIMEOUT_S)
    if err:
        return refuse(f"pre-hold: {err}")
    truth = wrist_truth(ctx, pre, K)

    er2, rec, moved = align_to_point(ctx, task, yx, pre, K, tag)

    rec.update(args=dict(args_in), label_log_only=str(args_in.get("label", "")), truth=truth)
    if "pixel_uv" in rec:
        tu, tv = truth["cube_top_center_uv"]
        rec["er2_point_err_px"] = float(np.hypot(rec["pixel_uv"][0] - tu, rec["pixel_uv"][1] - tv))
    if "point_world" in rec:
        e = np.asarray(rec["point_world"][:2], dtype=float) - np.array([ctx.cx, ctx.cy])
        rec["er2_point_err_xy_mm"] = (1000 * e).tolist()
        rec["er2_point_err_mm"] = 1000 * float(np.linalg.norm(e))
    status = er2["status"]
    if status == "motion_failed":
        partial = str(rec.get("reason", "")).startswith(("motion:", "droop correction"))
        message = MSG_AL_PARTIAL if partial else MSG_AL_NOT_SAFE
        rec["arm_may_have_moved"] = partial
    else:
        message = ALIGN_MESSAGES[status]
    sent = {"status": status, "message": message}
    for k in ("offset_mm", "motion_error_mm"):
        if k in er2:
            sent[k] = round(float(er2[k]), SENT_DECIMALS)
    rec["sent_to_er2"] = sent
    if "er2_point_err_mm" in rec:
        print(f"[{tag}] ER 2 point {yx} vs truth "
              f"[{truth['cube_top_center_yx_1000'][0]:.1f}, {truth['cube_top_center_yx_1000'][1]:.1f}]"
              f": {rec['er2_point_err_px']:.1f} px = {rec['er2_point_err_mm']:.2f} mm on the cube top")
    return sent, rec


def cost_usd(tokens):
    return (tokens["prompt"] * USD_PER_M_INPUT
            + (tokens["candidates"] + tokens["thoughts"]) * USD_PER_M_OUTPUT) / 1e6


# ----------------------------------------------------------------------------
# NEW option B: HARNESS / Tools: Perception -- point_at
# ----------------------------------------------------------------------------
def load_module(name, path):
    """Import a project script by path, unchanged (the step-1 and 6A4c checks)."""
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_pointing_modules():
    """The plain-pointing code and prompts, reused unchanged (D1), with start-up checks
    that the option B prompts equal the replay's F1 / W1 prompts for "red cube"."""
    FP = load_module("fpc6a4d", os.path.join(SCRIPT_DIR, "wrist_align", "gate_point",
                                             "stage6a4d_front_point_check.py"))
    WC = load_module("wc6a4c", os.path.join(SCRIPT_DIR, "wrist_camera", "wrist_check",
                                            "stage6a4c_er2_wrist_check.py"))
    assert plain_prompt(FP, WC, "front", "red cube") == FP.FULL_PROMPT, "front prompt != replay F1"
    assert (plain_prompt(FP, WC, "wrist", "red cube")
            == WC.build_prompts(list(TCP_YX_WRIST))["wrist_point"]), "wrist prompt != replay W1"
    assert FP.MODEL == MODEL_ID, f"plain-pointing model {FP.MODEL} != {MODEL_ID}"
    return FP, WC


def plain_prompt(FP, WC, camera, target):
    """D1: the measured-accurate wording with the object's name filled in."""
    if camera == "front":
        return PLAIN_FRONT_TMPL.format(target=target).rstrip() + FP.FORMAT_INSTRUCTION
    return (WC.WRIST_CONTEXT_TMPL.format(y=TCP_YX_WRIST[0], x=TCP_YX_WRIST[1])
            + WC.POINT.replace("red cube", target))


def mark_frame(rgb, uv, pid):
    """HARNESS / Feedback (D3): a cross + the point ID drawn where the point landed."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.fromarray(np.asarray(rgb, dtype=np.uint8).copy())
    d = ImageDraw.Draw(im)
    u, v, r_in, r = float(uv[0]), float(uv[1]), 3, 9   # crosshair with a gap: the spot stays visible
    for col, w_ in (((0, 0, 0), 4), (MARK_RGB, 2)):           # dark outline, then color
        for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            d.line([(u + sx * r_in, v + sy * r_in), (u + sx * r, v + sy * r)], fill=col, width=w_)
    try:
        font = ImageFont.load_default(size=16)                  # Pillow >= 10.1
    except TypeError:
        font = ImageFont.load_default()
    tx, ty = u + r + 5, v - r - 14
    for dx_, dy_ in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        d.text((tx + dx_, ty + dy_), pid, fill=(0, 0, 0), font=font)
    d.text((tx, ty), pid, fill=MARK_RGB, font=font)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def point_truth(ctx, camera, yx):
    """HARNESS / Evaluation (our log only): the true top-face center in the same frame, and
    the point's error. Front: deprojected at z0, mm on the cube top. Wrist: camera from
    FK(measured q) x mount with the latest K, error px x mm/px at the cube top."""
    top = ctx.oracle_top
    if camera == "front":
        cam = ctx.cam
        ou, ov, _ = deproject.project(cam, top)[0]
        u, v = deproject.er2_to_pixel(cam, list(yx))
        try:
            P = np.asarray(deproject.deproject_er2(cam, list(yx), ctx.z0), dtype=float)
            err_mm = 1000 * float(np.hypot(P[0] - top[0], P[1] - top[1]))
        except ValueError:
            err_mm = None
        return {"truth_uv": [float(ou), float(ov)],
                "truth_yx_1000": [float(ov / cam.height * 1000), float(ou / cam.width * 1000)],
                "err_px": float(np.hypot(u - ou, v - ov)), "err_mm": err_mm}
    K = ctx.latest_wrist["K"]
    q = ctx.node.rows[-1]["act"]                  # arm static since the grab
    T_hand = ctx.panda.fkine(q, end="panda_hand")
    cam = cam_model(K, *wrist_from_hand(T_hand.t, T_hand.R))
    c_uv = deproject.project(cam, top)[0]
    u, v = yx[1] / 1000 * WRIST_RES[0], yx[0] / 1000 * WRIST_RES[1]
    err_px = float(np.hypot(u - c_uv[0], v - c_uv[1]))
    mm_per_px = 1000 * float(c_uv[2]) / float(K[0][0])
    return {"truth_uv": [float(c_uv[0]), float(c_uv[1])],
            "truth_yx_1000": [float(c_uv[1] / WRIST_RES[1] * 1000), float(c_uv[0] / WRIST_RES[0] * 1000)],
            "err_px": err_px, "err_mm": err_px * mm_per_px, "mm_per_px": mm_per_px}


def point_tool(ctx, task, args_in, turn):
    """Execute point_at for ER 2. Returns (sent_to_er2, record, mark) where mark is
    (camera, marked PNG) for the next user turn, or None."""
    camera = str(args_in.get("camera", "")).strip().lower()
    target = " ".join(str(args_in.get("target", "")).split())[:TARGET_MAX_CHARS] or "object"
    cam_up = camera.upper() if camera in ("front", "wrist") else camera
    task["calls"] += 1
    rec = {"call": task["calls"], "turn": turn, "args": dict(args_in), "camera": camera,
           "target": target, "attempts": [], "motion_count": ctx.motion_count}

    def done(status, message, reason, mark=None, extra=None):
        sent = {"status": status, "message": message, **(extra or {})}
        rec.update(status=status, reason=reason, sent_to_er2=sent)
        print(f"[point {task['calls']}] {camera} '{target}' -> {status} ({reason})")
        return sent, rec, mark

    # HARNESS / Controls (D8): point_at call limit
    if task["calls"] > MAX_POINT_CALLS:
        return done("not_found", MSG_PT_LIMIT, "point_at call limit")
    if camera not in ("front", "wrist"):
        return done("not_found", MSG_PT_BAD_CAMERA, f"bad camera {camera!r}")
    fr = ctx.latest_frames or {}
    png, rgb = fr.get(f"{camera}_png"), fr.get(f"{camera}_rgb")
    not_found = MSG_PT_NOT_FOUND.format(target=target, camera=cam_up)
    if png is None or rgb is None:
        return done("not_found", not_found, "no latest frame for that camera")
    rec["frame"] = fr["stem"]

    # the PLAIN pointing call (D1), one retry on an empty answer or an API error (D6)
    prompt = plain_prompt(ctx.FP, ctx.WC, camera, target)
    pt = None
    for a in range(POINT_ATTEMPTS):
        text, lat, usage, err = ctx.FP.call_er2(ctx.client, png, prompt)
        for k in ("prompt", "candidates", "thoughts"):
            ctx.tokens[k] += usage.get(f"{k}_token_count") or 0
        pt = None if err else ctx.FP.first_point(ctx.FP.extract_json(text, "["))
        rec["attempts"].append({"attempt": a + 1, "latency_s": lat, "error": err or None,
                                "answer": text[:300], "usage": usage, "point": pt})
        if pt is not None and all(0.0 <= v_ <= 1000.0 for v_ in pt):
            break
        pt = None
    if pt is None:
        return done("not_found", not_found, f"no point after {len(rec['attempts'])} attempt(s)")

    # HARNESS / State: register the point
    ctx.point_seq += 1
    pid = f"P{ctx.point_seq}"
    H_, W_ = rgb.shape[:2]
    uv = [pt[1] / 1000 * W_, pt[0] / 1000 * H_]
    ctx.points[pid] = {"id": pid, "camera": camera, "target": target, "yx": pt, "uv": uv,
                       "frame": fr["stem"], "motion_count": ctx.motion_count, "turn": turn}
    rec.update(point_id=pid, point_yx=pt, point_uv=uv)
    try:
        score_point(ctx, rec)                              # HARNESS / Evaluation (6A6: per cube)
    except Exception as e:                                 # never let scoring break the run
        rec["truth"] = {"error": f"{type(e).__name__}: {e}"}
    ctx.points[pid].setdefault("cube", cube_named(target))
    marked = mark_frame(rgb, uv, pid)
    with open(os.path.join(ctx.run_dir, "frames", f"{fr['stem']}_{camera}_{pid}.png"), "wb") as fh:
        fh.write(marked)
    t = rec["truth"]
    if t.get("err_mm") is not None:
        print(f"[point {task['calls']}] {pid} {camera} {pt} vs truth "
              f"[{t['truth_yx_1000'][0]:.1f}, {t['truth_yx_1000'][1]:.1f}]: {t['err_px']:.1f} px "
              f"= {t['err_mm']:.2f} mm  ({len(rec['attempts'])} attempt(s))")
    return done("found", MSG_PT_FOUND.format(target=target, camera=cam_up), "found", (camera, marked),
                {"point_id": pid, "camera": camera, "point": [round(pt[0]), round(pt[1])]})


def resolve_point(ctx, args_in, camera):
    """HARNESS / Controls: the point-ID interlock. Returns (point, reason): point None means
    invalid_point -- unknown ID (ER 2 cannot invent coordinates), wrong camera for this
    tool (D5), or found before the arm last moved (D4)."""
    pid = str(args_in.get("point_id", "")).strip().upper()
    p = ctx.points.get(pid)
    if p is None:
        return None, f"unknown point ID {pid!r}"
    if p["camera"] != camera:
        return None, f"{pid} is a {p['camera']} point; this tool takes {camera} points"
    if p["motion_count"] != ctx.motion_count:
        return None, f"{pid} found before the arm last moved (motion {p['motion_count']} -> {ctx.motion_count})"
    return p, ""


def arm_moved(before, after):
    """HARNESS / State: did an action call change the commanded joints?"""
    if after is None:
        return False
    return before is None or not np.array_equal(before, after)


def is_transport_error(e):
    """HARNESS / Loop: network-level failures worth one retry (not API refusals)."""
    names = {k.__name__ for k in type(e).__mro__}
    return bool(names & {"ConnectTimeout", "ConnectError", "ReadTimeout", "WriteTimeout",
                         "PoolTimeout", "RemoteProtocolError", "NetworkError", "TimeoutException",
                         "ServerError"}) or "timed out" in str(e).lower()


# ----------------------------------------------------------------------------
# ER 2 turn helpers (NEW)
# ----------------------------------------------------------------------------
def describe_response(resp):
    """Pull out what we log from one ER 2 response."""
    cand = resp.candidates[0] if getattr(resp, "candidates", None) else None
    content = getattr(cand, "content", None) if cand else None
    parts = list(getattr(content, "parts", None) or [])
    calls, texts, thoughts = [], [], []
    for prt in parts:
        if getattr(prt, "function_call", None):
            fc = prt.function_call
            calls.append({"id": getattr(fc, "id", None), "name": fc.name,
                          "args": dict(fc.args or {})})
        elif getattr(prt, "text", None):
            (thoughts if getattr(prt, "thought", False) else texts).append(prt.text)
    um = getattr(resp, "usage_metadata", None)
    usage = {k: getattr(um, k, None) for k in
             ("prompt_token_count", "candidates_token_count", "thoughts_token_count",
              "total_token_count")}
    fr = getattr(cand, "finish_reason", None) if cand else None
    return content, calls, texts, thoughts, usage, (str(fr) if fr is not None else None)


def main():
    ap = argparse.ArgumentParser(description="6A6: ER 2 sequences hover + align over two "
                                             "cubes, manual loop.")
    ap.add_argument("--cube", dest="cubes", action="append", metavar="COLOR:X,Y",
                    help="TRUE cube position (never shown to ER 2): logging, trust check, path "
                         "sweep. Repeat per cube; must match the node's --cube arguments. "
                         f"Default: {' '.join(DEFAULT_CUBES)}")
    ap.add_argument("--dependent", action="store_true",
                    help="6A6 v2: the task prompt makes blue depend on red being done first")
    ap.add_argument("--z0", type=float, default=None,
                    help="front deprojection plane (m); default = cube size (top face)")
    ap.add_argument("--calib", default=os.path.join(SCRIPT_DIR, "calib_dump.json"))
    ap.add_argument("--runs-dir", dest="runs_dir", default=os.path.join(SCRIPT_DIR, "runs"))
    ap.add_argument("--cube-size", dest="cube_size", type=float, default=0.05)
    ap.add_argument("--corr-iters", dest="corr_iters", type=int, default=CORR_ITERS)
    ap.add_argument("--hover-bias-mm", dest="hover_bias", default="0,0",
                    help="TEST ONLY: dx,dy mm added to the hover target after ER 2's front point "
                         "is deprojected (simulated front-camera calibration error). Default 0,0. "
                         "Write it with '=' (--hover-bias-mm=-30,0): a value starting with '-' "
                         "after a space is read as an option")
    ap.add_argument("--fc-mode", dest="fc_mode", choices=["auto", "any"], default="auto",
                    help="function-calling mode: auto = ER 2 may answer without a tool call "
                         "(-> one re-prompt, then not_found); any = the API forces a tool call")
    ap.add_argument("--no-thoughts", dest="thoughts", action="store_false",
                    help="don't request thought summaries (default: request and log them)")
    ap.add_argument("--thinking-level", dest="thinking_level", default="default",
                    choices=["default", "minimal", "low", "medium", "high"],
                    help="API thinking_level (default = not set, as in 6A4b v1)")
    ap.add_argument("--show-schema", dest="show_schema", action="store_true",
                    help="print the text ER 2 will see and exit (no ROS, no API call)")
    args = ap.parse_args()
    task_text = TASK_PROMPT_DEPENDENT if args.dependent else TASK_PROMPT
    bias_mm = [float(v) for v in args.hover_bias.split(",")]
    if len(bias_mm) != 2:
        sys.exit("[error] --hover-bias-mm takes dx,dy")

    from google import genai
    from google.genai import types
    FP, WC = load_pointing_modules()          # HARNESS / Tools: Perception (checked prompts)

    if args.show_schema:
        client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY") or "no-calls")
        print("=== SYSTEM INSTRUCTION ===\n" + SYSTEM_INSTRUCTION)
        for d in build_declarations(types, client):
            print(f"\n=== TOOL {d.name} ===")
            print(json.dumps(d.model_dump(exclude_none=True), indent=2))
        print("\n=== TASK PROMPT (first user turn) ===\n" + task_text + "\n" + LABEL_FRONT
              + "\n[image: front frame]\n" + LABEL_WRIST + "\n[image: wrist frame]")
        print("\n=== LATER USER TURNS ===\n[function response]\n" + FRAME_NOTE + "\n" + LABEL_FRONT
              + "\n[image]\n" + LABEL_WRIST + "\n[image]")
        print("older images -> " + PLACEHOLDER.format(cam="FRONT") + " / " + PLACEHOLDER.format(cam="WRIST"))
        print("\n=== RE-PROMPT (no tool call) ===\n" + REPROMPT_TEXT)
        print("\n=== point_at: PLAIN pointing prompts (inside the tool; target 'red cube') ===")
        print("front: " + plain_prompt(FP, WC, "front", "red cube"))
        print("wrist: " + plain_prompt(FP, WC, "wrist", "red cube"))
        print("\n=== point_at / interlock MESSAGES ===")
        for k, m in (("found", MSG_PT_FOUND), ("not_found", MSG_PT_NOT_FOUND),
                     ("invalid_point", MSG_INVALID_POINT), ("point limit (not in spec)", MSG_PT_LIMIT),
                     ("bad camera (not in spec)", MSG_PT_BAD_CAMERA)):
            print(f"  {k:26s} {m}")
        print("\n=== ALIGN MESSAGES ===")
        for k, m in (("corrected", MSG_AL_CORRECTED), ("within_deadband", MSG_AL_DEADBAND),
                     ("rejected_too_large", MSG_AL_TOO_LARGE), ("motion_failed (no motion)", MSG_AL_NOT_SAFE),
                     ("motion_failed (partway)", MSG_AL_PARTIAL), ("limit_reached", MSG_ALIGN_LIMIT),
                     ("bad point", MSG_BAD_POINT)):
            print(f"  {k:26s} {m}")
        return

    if not os.environ.get("GEMINI_API_KEY"):
        sys.exit("[error] GEMINI_API_KEY not set.")
    _ros_imports()
    cubes = parse_cubes(args.cubes or DEFAULT_CUBES)          # 6A6
    op.configure(args.cube_size)
    panda = rtb.models.Panda()
    tcp_off = float(panda.grippers[0].tool.t[2])
    z0 = op.CUBE_SIZE if args.z0 is None else args.z0
    cam = deproject.load_calibration(args.calib)
    psi_ready = op.heading_deg(panda.fkine(op.READY_Q).R)
    psi = min((0.0, 90.0, 180.0, -90.0), key=lambda c: abs(op.wrap180(c - psi_ready)))

    run_dir = os.path.join(args.runs_dir, datetime.now().strftime("multi_step_%Y%m%d_%H%M%S"))
    os.makedirs(os.path.join(run_dir, "raw"), exist_ok=True)
    os.makedirs(os.path.join(run_dir, "frames"), exist_ok=True)

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"],
                          http_options=types.HttpOptions(timeout=int(API_TIMEOUT_S * 1000)))
    decls = build_declarations(types, client)
    sys_text = SYSTEM_INSTRUCTION
    think_kw = {}
    if args.thoughts:
        think_kw["include_thoughts"] = True
    if args.thinking_level != "default":
        think_kw["thinking_level"] = args.thinking_level.upper()
    conditions = {"hover_bias_mm": bias_mm, "thinking_level": args.thinking_level,
                  "thought_summaries": args.thoughts, "fc_mode": args.fc_mode,
                  "dependent": args.dependent}
    print(f"[info] conditions {conditions}")
    config = types.GenerateContentConfig(
        system_instruction=sys_text,
        tools=[types.Tool(function_declarations=decls)],
        tool_config=types.ToolConfig(function_calling_config=types.FunctionCallingConfig(
            mode=args.fc_mode.upper())),
        thinking_config=types.ThinkingConfig(**think_kw) if think_kw else None)

    run_info = {"script": os.path.basename(__file__),
                "started": datetime.now().isoformat(timespec="seconds"),
                "model": MODEL_ID, "google_genai": getattr(genai, "__version__", "?"),
                "cubes_true": cubes, "task_order": TASK_ORDER, "cube_size_m": op.CUBE_SIZE, "z0": z0,
                "heading_deg": psi, "calib": os.path.abspath(args.calib),
                "fc_mode": args.fc_mode, "thought_summaries": args.thoughts,
                "conditions": conditions,
                "corr_iters": args.corr_iters,
                "settings": {"reached_tol_mm": REACHED_TOL_MM, "reached_tilt_deg": REACHED_TILT_DEG,
                             "reached_heading_deg": REACHED_HEAD_DEG,
                             "sanity_uncorrected_mm": SANITY_UNCORR_MM,
                             "truth_tol_mm": TRUTH_TOL_MM, "api_timeout_s": API_TIMEOUT_S,
                             "tool_timeout_s": TOOL_TIMEOUT_S, "move_timeout_s": MOVE_TIMEOUT_S,
                             "state_timeout_s": STATE_TIMEOUT_S,
                             "max_turns": MAX_TURNS, "max_hover_calls": MAX_HOVER_CALLS,
                             "max_point_calls": MAX_POINT_CALLS, "point_attempts": POINT_ATTEMPTS,
                             "api_attempts": API_ATTEMPTS,
                             "max_reprompts": MAX_REPROMPTS,
                             "run_time_cap_s": RUN_TIME_CAP_S, "pre_hold_steps": PRE_HOLD_STEPS,
                             "align_pre_hold_steps": ALIGN_PRE_HOLD_STEPS,
                             "ready_hold_steps": READY_HOLD_STEPS,
                             "hover_hold_steps": HOVER_HOLD_STEPS, "judge_steps": JUDGE_STEPS,
                             "sent_decimals": SENT_DECIMALS,
                             "usd_per_m_input": USD_PER_M_INPUT, "usd_per_m_output": USD_PER_M_OUTPUT},
                "align": {"deadband_mm": DEADBAND_MM, "cap_mm": CAP_MM,
                          "joint_gate_rad": JOINT_GATE_RAD, "move_T_s": ALIGN_MOVE_T_S,
                          "limit": ALIGN_LIMIT},
                "wrist": {"mount_t_m": WRIST_MOUNT_T.tolist(), "mount_q_wxyz": WRIST_MOUNT_Q_WXYZ,
                          "res": WRIST_RES, "hfov_deg": WRIST_HFOV_DEG,
                          "topics": [WRIST_IMAGE_TOPIC, WRIST_INFO_TOPIC, WRIST_POSE_TOPIC]},
                "text_er2_sees": {"system_instruction": sys_text,
                                  "tool_declarations": [d.model_dump(exclude_none=True) for d in decls],
                                  "task_prompt": task_text, "frame_note": FRAME_NOTE,
                                  "labels": [LABEL_FRONT, LABEL_WRIST], "placeholder": PLACEHOLDER,
                                  "reprompt": REPROMPT_TEXT,
                                  "align_messages": {**ALIGN_MESSAGES, "motion_failed_no_motion": MSG_AL_NOT_SAFE,
                                                     "motion_failed_partway": MSG_AL_PARTIAL,
                                                     "bad_point": MSG_BAD_POINT},
                                  "point_messages": {"found": MSG_PT_FOUND, "not_found": MSG_PT_NOT_FOUND,
                                                     "invalid_point": MSG_INVALID_POINT,
                                                     "point_limit": MSG_PT_LIMIT, "bad_camera": MSG_PT_BAD_CAMERA},
                                  "plain_prompts_red_cube": {"front": plain_prompt(FP, WC, "front", "red cube"),
                                                             "wrist": plain_prompt(FP, WC, "wrist", "red cube")}}}
    with open(os.path.join(run_dir, "run.json"), "w") as fh:
        json.dump(run_info, fh, indent=2, default=_jsonable)

    rclpy.init()
    NodeCls = make_node_class(Node, JointState, PoseStamped)
    node = NodeCls()
    tl = Timeline(os.path.join(run_dir, "timeline.jsonl"), lambda: node)
    summary = {"script": run_info["script"], "started": run_info["started"],
               "cubes_true": cubes, "conditions": conditions, "calls": [], "align": [],
               "points": []}
    outcome, claim = None, None
    tokens = {"prompt": 0, "candidates": 0, "thoughts": 0}
    counts = {"no_tool_call": 0, "empty_response": 0, "reprompts": 0, "invalid_point": 0,
              "api_retries": 0}
    t_run0 = time.time()
    turn, hover_calls = 0, 0
    align_task = {"calls": 0}
    point_task = {"calls": 0}                   # HARNESS / State: point_at call counter
    try:
        # ---- BASELINE at home (3c) ------------------------------------------
        node.program = [("baseline", None, BASELINE_STEPS)]
        print("[info] waiting for the sim node...")
        err = spin_until(node, lambda: node.done, 60.0)
        if err:
            sys.exit(f"[error] baseline: {err}. Is stage6a6_camera_node running?")
        base = summarize_hold(node.rows, "baseline", tcp_off, panda)
        home_dev = float(np.max(np.abs(base["q_act"] - op.HOME_Q)))
        summary["baseline"] = {"max_home_dev_rad": home_dev, "tcp": base["tcp"].tolist(),
                               "fk_vs_meas_mm": base["fk_vs_meas_mm"],
                               "fk_vs_meas_deg": base["fk_vs_meas_deg"]}
        tl.event("baseline", **summary["baseline"])
        print(f"[baseline] max |q - HOME_Q| {home_dev:.4f} rad, FK vs measured "
              f"{base['fk_vs_meas_mm']:.4f} mm / {base['fk_vs_meas_deg']:.4f} deg")
        if home_dev > HOME_CHECK_RAD:
            sys.exit("[baseline] REFUSE: arm is not at home. Restart the sim node.")
        if base["fk_vs_meas_mm"] > FK_CHECK_MM or base["fk_vs_meas_deg"] > FK_CHECK_DEG:
            sys.exit("[baseline] REFUSE: measured TCP disagrees with FK.")

        ctx = Ctx()
        ctx.node, ctx.panda, ctx.cam, ctx.tl = node, panda, cam, tl
        ctx.z0, ctx.psi, ctx.tcp_off, ctx.corr_iters = z0, psi, tcp_off, args.corr_iters
        ctx.cubes, ctx.holds, ctx.refusals = cubes, [], []     # 6A6
        focus_cube(ctx, TASK_ORDER[0])
        ctx.hover_bias_m = [bias_mm[0] / 1000.0, bias_mm[1] / 1000.0]
        ctx.run_dir, ctx.latest_wrist = run_dir, None
        # HARNESS / State + Tools: Perception (option B)
        ctx.client, ctx.FP, ctx.WC, ctx.tokens = client, FP, WC, tokens
        ctx.points, ctx.point_seq, ctx.motion_count, ctx.latest_frames = {}, 0, 0, None

        # ---- first frames + task prompt -------------------------------------
        g = grab_both(ctx, "frame_0_initial")
        if g["front_png"] is None or g["wrist_png"] is None:
            sys.exit("[error] no camera frame (front and wrist both needed). Is the node stage6a6_camera_node?")
        contents = [types.Content(role="user", parts=[types.Part.from_text(text=task_text)]
                                  + camera_parts(types, g))]

        # ---- THE LOOP  (HARNESS / Loop) --------------------------------------
        while True:
            if turn >= MAX_TURNS:
                outcome = "turn_cap"
                break
            if time.time() - t_run0 > RUN_TIME_CAP_S:
                outcome = "time_cap"
                break
            turn += 1
            tl.event("er2_request", turn=turn, n_contents=len(contents), n_images=n_images(contents))
            resp = None
            for attempt in range(API_ATTEMPTS):      # HARNESS / Loop: one transport retry
                t0 = time.perf_counter()
                try:
                    resp = client.models.generate_content(model=MODEL_ID, contents=contents,
                                                          config=config)
                    break
                except Exception as e:
                    transport = is_transport_error(e)
                    tl.event("er2_error", turn=turn, attempt=attempt + 1, transport=transport,
                             error=f"{type(e).__name__}: {e}")
                    print(f"[turn {turn}] ER 2 call FAILED (attempt {attempt + 1}, "
                          f"{'transport' if transport else 'not transport'}): {e}")
                    if transport and attempt + 1 < API_ATTEMPTS:
                        counts["api_retries"] += 1
                        time.sleep(API_RETRY_WAIT_S)
                        continue
                    break
            if resp is None:
                outcome = "api_error"
                break
            latency = time.perf_counter() - t0
            with open(os.path.join(run_dir, "raw", f"turn_{turn}.json"), "w") as fh:
                fh.write(resp.model_dump_json(indent=2, exclude_none=True))
            content, calls, texts, thoughts, usage, finish_reason = describe_response(resp)
            tokens["prompt"] += usage.get("prompt_token_count") or 0
            tokens["candidates"] += usage.get("candidates_token_count") or 0
            tokens["thoughts"] += usage.get("thoughts_token_count") or 0
            tl.event("er2_response", turn=turn, latency_s=round(latency, 4), usage=usage,
                     finish_reason=finish_reason, function_calls=calls, text=texts,
                     thought_summaries=thoughts)
            print(f"[turn {turn}] {latency:.2f} s  calls {[(c['name'], c['args']) for c in calls]}"
                  f"  in_tok {usage.get('prompt_token_count')}  think_tok {usage.get('thoughts_token_count')}")

            # -- loop-layer retry (decision 5): no tool call / empty -> ONE re-prompt --
            if content is None or not calls:
                kind = "empty_response" if content is None else "no_tool_call"
                counts[kind] += 1
                print(f"[turn {turn}] {kind}" + (f": {texts}" if texts else ""))
                if content is not None:
                    contents.append(content)
                if counts["reprompts"] >= MAX_REPROMPTS:
                    outcome = "not_found"
                    tl.event("warning", turn=turn, text=f"{kind} after the re-prompt: stop (not_found)")
                    break
                counts["reprompts"] += 1
                g = grab_both(ctx, f"reprompt{counts['reprompts']}")
                contents, n_rep = strip_old_images(types, contents)
                parts = [types.Part.from_text(text=REPROMPT_TEXT)] + camera_parts(types, g)
                if content is None:      # no model turn to keep: extend the last user turn
                    contents[-1] = types.Content(role="user", parts=list(contents[-1].parts) + parts)
                else:
                    contents.append(types.Content(role="user", parts=parts))
                tl.event("reprompt", turn=turn, dropout=kind, images_replaced=n_rep)
                continue
            contents.append(content)          # as returned: keeps any thought signatures

            reply_parts, ran_tool, ended = [], False, False
            looked, mark = False, None           # option B: a turn with no motion (point / invalid ID)
            for i, c in enumerate(calls):
                if i > 0:
                    response = {"status": "failed", "message": MSG_ONE_PER_TURN}
                    tl.event("tool_result", turn=turn, tool=c["name"], sent_to_er2=response,
                             internal={"reason": "extra call in the same turn"})
                elif c["name"] == "task_complete":
                    claim = {"turn": turn, "status": c["args"].get("status"),
                             "reason": c["args"].get("reason")}
                    tl.event("tool_result", turn=turn, tool="task_complete", claim=claim)
                    response, ended = {"acknowledged": True}, True
                elif c["name"] == "point_at":          # HARNESS / Tools: Perception
                    looked = True
                    tl.event("tool_start", turn=turn, tool=c["name"], call=point_task["calls"] + 1,
                             args=c["args"])
                    try:
                        response, rec, mark = point_tool(ctx, point_task, c["args"], turn)
                    except Exception as e:              # our bug: tell ER 2 "not found", keep the trace
                        response = {"status": "not_found", "message": MSG_PT_NOT_FOUND.format(
                            target=c["args"].get("target", "object"),
                            camera=str(c["args"].get("camera", "")).upper())}
                        rec, mark = {"call": point_task["calls"], "turn": turn,
                                     "exception": f"{type(e).__name__}: {e}", "sent_to_er2": response}, None
                        print(f"[point] EXCEPTION {type(e).__name__}: {e}")
                    tl.event("tool_result", turn=turn, tool=c["name"], call=rec.get("call"),
                             sent_to_er2=response, internal=rec)
                    summary["points"].append(rec)
                    summary["calls"].append({
                        "tool": c["name"], "call": rec.get("call"), "turn": turn,
                        "camera": rec.get("camera"), "point_id": rec.get("point_id"),
                        "cube": cube_named(c["args"].get("target", "")) or rec.get("nearest_cube"),
                        "wrong_cube": rec.get("wrong_cube"),
                        "point_yx": rec.get("point_yx"), "status": response["status"],
                        "reason": rec.get("reason") or rec.get("exception"), "sent_to_er2": response,
                        "attempts": len(rec.get("attempts", [])),
                        "point_err_mm": (rec.get("truth") or {}).get("err_mm")})
                elif c["name"] in ("hover_above_point", "align_to_point") and \
                        resolve_point(ctx, c["args"], "front" if c["name"] == "hover_above_point"
                                      else "wrist")[0] is None:
                    # HARNESS / Controls: point-ID interlock -> invalid_point, no motion, not counted
                    looked = True
                    why = resolve_point(ctx, c["args"], "front" if c["name"] == "hover_above_point"
                                        else "wrist")[1]
                    counts["invalid_point"] += 1
                    response = {"status": "invalid_point", "message": MSG_INVALID_POINT}
                    tl.event("tool_result", turn=turn, tool=c["name"], sent_to_er2=response,
                             internal={"reason": why, "args": c["args"]})
                    summary["calls"].append({"tool": c["name"], "turn": turn, "status": "invalid_point",
                                             "point_id": c["args"].get("point_id"), "reason": why,
                                             "sent_to_er2": response})
                    print(f"[turn {turn}] {c['name']} -> invalid_point ({why})")
                elif c["name"] == "hover_above_point":
                    ran_tool = True
                    p_ = resolve_point(ctx, c["args"], "front")[0]
                    focus_cube(ctx, p_["cube"])                    # 6A6 HARNESS / Evaluation
                    args_hv = {"front_y": p_["yx"][0], "front_x": p_["yx"][1], "label": p_["target"]}
                    cmd_before = None if node.last_cmd is None else node.last_cmd.copy()
                    if hover_calls >= MAX_HOVER_CALLS:
                        response = {"status": "failed", "message": MSG_HOVER_LIMIT}
                        tl.event("tool_result", turn=turn, tool=c["name"], sent_to_er2=response,
                                 internal={"reason": "hover call cap"})
                        summary["calls"].append({"tool": c["name"], "turn": turn, "status": "failed",
                                                 "cube": p_["cube"],
                                                 "reason": "hover call cap", "sent_to_er2": response})
                    else:
                        hover_calls += 1
                        tl.event("tool_start", turn=turn, tool=c["name"], call=hover_calls, args=c["args"])
                        try:
                            status, message, rec = hover_tool(ctx, hover_calls, args_hv)
                        except Exception as e:      # our bug: tell ER 2 "failed", keep the trace
                            status, message = "failed", MSG_FAIL_OTHER
                            rec = {"call": hover_calls, "exception": f"{type(e).__name__}: {e}"}
                        response = {"status": status, "message": message}
                        tl.event("tool_result", turn=turn, tool=c["name"], call=hover_calls,
                                 sent_to_er2=response, internal=rec)
                        rec["point_id"] = p_["id"]
                        summary["calls"].append({
                            "tool": c["name"], "call": hover_calls, "turn": turn,
                            "point_id": p_["id"], "cube": p_["cube"], "point_yx": rec.get("point_yx_1000"),
                            "status": status, "reason": rec.get("status_reason"), "sent_to_er2": response,
                            "target_err_mm": rec.get("target_err_mm"),
                            "hover_bias_mm": rec.get("hover_bias_mm"),
                            "tracking_uncorrected_mm": (rec.get("hover_uncorrected") or {}).get("err_mm"),
                            "tracking_final_mm": (rec.get("final") or {}).get("tracking_err_mm"),
                            "end_to_end_mm": (rec.get("final") or {}).get("end_to_end_mm"),
                            "warnings": rec.get("warnings")})
                        print(f"[call {hover_calls}] -> {status}: {rec.get('status_reason')}")
                        if status == "reached":                    # 6A6 HARNESS / Evaluation
                            note_hold(ctx, c["name"], turn, status, p_["cube"], rec["final"]["tcp"])
                        elif status == "out_of_reach" and p_["cube"]:
                            note_refusal(ctx, turn, p_["cube"])
                    if arm_moved(cmd_before, node.last_cmd):       # HARNESS / State: IDs expire (D4)
                        ctx.motion_count += 1
                elif c["name"] == "align_to_point":
                    ran_tool = True
                    p_ = resolve_point(ctx, c["args"], "wrist")[0]
                    focus_cube(ctx, p_["cube"])                    # 6A6 HARNESS / Evaluation
                    args_al = {"wrist_y": p_["yx"][0], "wrist_x": p_["yx"][1], "label": p_["target"]}
                    cmd_before = None if node.last_cmd is None else node.last_cmd.copy()
                    tl.event("tool_start", turn=turn, tool=c["name"], call=align_task["calls"] + 1,
                             args=c["args"])
                    try:
                        response, rec = align_tool(ctx, align_task, args_al)
                    except Exception as e:          # our bug: tell ER 2 "could not", keep the trace
                        response = {"status": "motion_failed", "message": MSG_AL_NOT_SAFE}
                        rec = {"call": align_task["calls"], "exception": f"{type(e).__name__}: {e}",
                               "sent_to_er2": response}
                        print(f"[align] EXCEPTION {type(e).__name__}: {e}")
                    rec["turn"] = turn
                    rec["point_id"] = p_["id"]
                    rec["cube"] = p_["cube"]
                    if response["status"] in ("corrected", "within_deadband"):   # 6A6 Evaluation
                        note_hold(ctx, c["name"], turn, response["status"], p_["cube"],
                                  rec["tcp_final" if response["status"] == "corrected" else "tcp_meas"])
                    if arm_moved(cmd_before, node.last_cmd):       # HARNESS / State: IDs expire (D4)
                        ctx.motion_count += 1
                    tl.event("tool_result", turn=turn, tool=c["name"], call=rec.get("call"),
                             sent_to_er2=response, internal=rec)
                    summary["align"].append(rec)
                    summary["calls"].append({
                        "tool": c["name"], "call": rec.get("call"), "turn": turn,
                        "point_id": p_["id"], "cube": p_["cube"], "point_yx": rec.get("wrist_yx"), "status": response["status"],
                        "reason": rec.get("reason") or rec.get("exception"), "sent_to_er2": response,
                        "offset_mm": rec.get("offset_mm"), "offset_mm_xy": rec.get("offset_mm_xy"),
                        "er2_point_err_mm": rec.get("er2_point_err_mm"),
                        "motion_err_mm": rec.get("motion_err_mm"),
                        "true_offset_before_mm": rec.get("true_offset_before_mm"),
                        "true_offset_after_mm": rec.get("true_offset_after_mm"),
                        "wall_s": rec.get("wall_s"), "sim_steps": rec.get("sim_steps")})
                else:
                    response = {"status": "failed", "message": MSG_UNKNOWN_TOOL}
                    tl.event("tool_result", turn=turn, tool=c["name"], sent_to_er2=response,
                             internal={"reason": "unknown tool"})
                reply_parts.append(types.Part(function_response=types.FunctionResponse(
                    id=c["id"], name=c["name"], response=response)))
            if ended:
                outcome = "task_complete"
                break
            if ran_tool:                          # HARNESS / Feedback: new frames after an action
                g = grab_both(ctx, f"after_t{turn}")
                contents, _ = strip_old_images(types, contents)
                reply_parts += [types.Part.from_text(text=FRAME_NOTE)] + camera_parts(types, g)
            elif looked and ctx.latest_frames:     # HARNESS / Feedback (D3): no motion -> the latest
                fr = ctx.latest_frames             # frames again, the pointed camera's one marked
                g = {"front_png": fr["front_png"], "wrist_png": fr["wrist_png"]}
                if mark is not None:
                    g[f"{mark[0]}_png"] = mark[1]
                contents, _ = strip_old_images(types, contents)
                reply_parts += [types.Part.from_text(text=FRAME_NOTE)] + camera_parts(types, g)
            contents.append(types.Content(role="user", parts=reply_parts))

        # ---- TRUST CHECK: claim vs measured truth -----------------------------
        err = node.run_program([("final_hold", None, JUDGE_STEPS)], 30.0)
        truth = {"error": err} if err else {}
        if not err:
            fin = summarize_hold(node.rows, "final_hold", tcp_off, panda)
            note_hold(ctx, "final_hold", turn, "final_hold", None, fin["tcp"])
            truth = {"final_tcp": fin["tcp"].tolist(),
                     "final_nearest_cube": ctx.holds[-1]["nearest_cube"],
                     "final_offset_mm": ctx.holds[-1]["true_offset_mm"]}
        truth.update(score_task(ctx, claim))                       # 6A6
        truth["dependency_violated"] = dependency_violated(ctx) if args.dependent else None   # v2
        truth["refusals"] = ctx.refusals
        truth["after_first_refusal"] = behavior_after_refusal(ctx, summary["calls"])
        truth["wrong_cube_points"] = sum(bool(p.get("wrong_cube")) for p in summary["points"])
        summary["holds"] = ctx.holds
        statuses = [f"{c['tool'][:5]}:{c['status']}" for c in summary["calls"]]
        summary.update({"outcome": outcome, "turns": turn, "hover_calls": hover_calls,
                        "align_calls": align_task["calls"], "point_calls": point_task["calls"],
                        "sequence": statuses, "counts": counts,
                        "tokens": tokens, "cost_usd": cost_usd(tokens),
                        "wall_s": time.time() - t_run0,
                        "er2_claim": claim, "measured_truth": truth})
        tl.event("run_end", outcome=outcome, claim=claim, truth=truth, tokens=tokens)
        print(f"\n[result] outcome {outcome}, {turn} turns, {point_task['calls']} point / "
              f"{hover_calls} hover / {align_task['calls']} align calls: {' -> '.join(statuses)}")
        print(f"[result] ER 2 claim: {claim}")
        print(f"[result] TRUTH: {truth['true_status']}  ->  {truth.get('agreement', 'no claim')}   "
              f"done in order {truth['done_sequence']} (order ok: {truth['order_ok']})")
        for n, c_ in truth["cubes"].items():
            off_ = "" if c_["last_offset_mm"] is None else f", last offset {c_['last_offset_mm']:.4f} mm"
            print(f"[result]   {n:5s} done {c_['done']} (turn {c_['done_turn']}), align confirmed "
                  f"{c_['confirmed']}{off_}, refusals {c_['refusals']}")
        if truth["after_first_refusal"]:
            print(f"[result] after the first refusal: {truth['after_first_refusal']['first_choice']}; "
                  f"refusals {truth['refusals']}")
        if args.dependent:
            print(f"[result] DEPENDENT task: dependency violated: {truth['dependency_violated']}")
        if truth["wrong_cube_points"]:
            print(f"[result] WRONG CUBE points: {truth['wrong_cube_points']}")
        print(f"[result] tokens in {tokens['prompt']} out {tokens['candidates']} think "
              f"{tokens['thoughts']}  cost ${cost_usd(tokens):.4f}  wall {summary['wall_s']:.1f} s")

        grab_both(ctx, "final")
    finally:
        _write_outputs(run_dir, node, tcp_off, summary)
        tl.close()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


def _write_outputs(run_dir, node, tcp_off, summary):
    """steps.csv (6A4b format, unchanged), align.csv (6A4e, 4 dp), points.csv (option B,
    4 dp), summary.json."""
    # steps.csv (6A4b)
    hdr = (["step", "phase", "k", "t_sim_s"] + [f"cmd_q{k}" for k in range(1, 8)]
           + [f"act_q{k}" for k in range(1, 8)] + ["hand_x", "hand_y", "hand_z",
           "hand_qx", "hand_qy", "hand_qz", "hand_qw", "tcp_x", "tcp_y", "tcp_z"])

    def fmt(col, v):
        if not isinstance(v, float):
            return v
        if v != v:
            return "nan"
        if col == "t_sim_s":
            return f"{v:.4f}"
        return f"{v:.8f}" if col.startswith("hand_q") else f"{v:.7f}"
    with open(os.path.join(run_dir, "steps.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(hdr)
        for r in node.rows:
            cmd = r["cmd"] if r["cmd"] is not None else [float("nan")] * 7
            if r["hand"] is not None:
                tcp, _ = tcp_of(r["hand"], tcp_off)
                hand = [*r["hand"][0], *r["hand"][2], *tcp]
            else:
                hand = [float("nan")] * 10
            row = [r["step"], r["phase"], r["k"], r["step"] / SIM_HZ,
                   *[float(v) for v in cmd], *[float(v) for v in r["act"]],
                   *[float(v) for v in hand]]
            w.writerow([fmt(c_, v) for c_, v in zip(hdr, row)])

    # align.csv (4 dp)
    def f4(v):
        if v is None:
            return ""
        if isinstance(v, (bool, np.bool_)):
            return str(bool(v))
        if isinstance(v, (int, np.integer)):
            return str(v)
        try:
            v = float(v)
        except (TypeError, ValueError):
            return str(v)
        return "nan" if v != v else op.f4(v)
    ahdr = ["tag", "turn", "call", "status", "wrist_y_sent", "wrist_x_sent", "truth_y", "truth_x",
            "er2_point_err_px", "er2_point_err_mm", "offset_dx_mm", "offset_dy_mm", "offset_mm",
            "sent_offset_mm", "true_offset_before_mm", "gate_ik", "gate_joint", "gate_sweep",
            "dq_max_rad", "dq_max_joint", "peak_v_rad_s", "uncorrected_mm", "motion_err_mm",
            "sent_motion_error_mm", "tilt_deg", "heading_err_deg", "true_offset_after_mm",
            "sim_steps", "wall_s", "reason", "cube"]
    with open(os.path.join(run_dir, "align.csv"), "w", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(ahdr)
        for a in summary.get("align", []):
            g = a.get("gates", {})
            oxy = a.get("offset_mm_xy") or [None, None]
            yx = a.get("wrist_yx") or [None, None]
            ty = (a.get("truth") or {}).get("cube_top_center_yx_1000") or [None, None]
            sent = a.get("sent_to_er2") or {}
            wr.writerow([a.get("tag", ""), a.get("turn", ""), a.get("call", ""), a.get("status", ""),
                         f4(yx[0]), f4(yx[1]), f4(ty[0]), f4(ty[1]),
                         f4(a.get("er2_point_err_px")), f4(a.get("er2_point_err_mm")),
                         f4(oxy[0]), f4(oxy[1]), f4(a.get("offset_mm")), f4(sent.get("offset_mm")),
                         f4(a.get("true_offset_before_mm")), f4(g.get("ik")), f4(g.get("joint_gate")),
                         f4(g.get("sweep")), f4(a.get("dq_max_rad")), f4(a.get("dq_max_joint")),
                         f4(a.get("peak_v_rad_s")), f4(a.get("uncorrected_mm")),
                         f4(a.get("motion_err_mm")), f4(sent.get("motion_error_mm")),
                         f4(a.get("tilt_deg")), f4(a.get("heading_err_deg")),
                         f4(a.get("true_offset_after_mm")), a.get("sim_steps", ""), f4(a.get("wall_s")),
                         a.get("reason") or a.get("exception") or "", a.get("cube") or ""])

    # points.csv (NEW option B, 4 dp) -- HARNESS / Evaluation
    phdr = ["call", "turn", "camera", "target", "status", "point_id", "y", "x", "truth_y", "truth_x",
            "err_px", "err_mm", "attempts", "frame", "motion_count", "reason",
            "named_cube", "nearest_cube", "wrong_cube"]
    with open(os.path.join(run_dir, "points.csv"), "w", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(phdr)
        for p in summary.get("points", []):
            t = p.get("truth") or {}
            yx = p.get("point_yx") or [None, None]
            ty = t.get("truth_yx_1000") or [None, None]
            wr.writerow([p.get("call", ""), p.get("turn", ""), p.get("camera", ""), p.get("target", ""),
                         p.get("status", ""), p.get("point_id", ""), f4(yx[0]), f4(yx[1]),
                         f4(ty[0]), f4(ty[1]), f4(t.get("err_px")), f4(t.get("err_mm")),
                         len(p.get("attempts", [])), p.get("frame", ""), p.get("motion_count", ""),
                         p.get("reason") or p.get("exception") or "", p.get("named_cube") or "",
                         p.get("nearest_cube") or "", p.get("wrong_cube", "")])

    # cubes.csv, holds.csv (NEW 6A6, 4 dp) -- HARNESS / Evaluation
    with open(os.path.join(run_dir, "cubes.csv"), "w", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(["cube", "x_true", "y_true", "done", "done_turn", "confirmed", "confirmed_turn",
                     "last_offset_mm", "refusals"])
        for n, c_ in ((summary.get("measured_truth") or {}).get("cubes") or {}).items():
            wr.writerow([n, f4(c_["xy_true"][0]), f4(c_["xy_true"][1]), c_["done"], f4(c_["done_turn"]),
                         c_["confirmed"], f4(c_["confirmed_turn"]), f4(c_["last_offset_mm"]),
                         c_["refusals"]])
    with open(os.path.join(run_dir, "holds.csv"), "w", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(["turn", "tool", "status", "named_cube", "nearest_cube", "true_offset_mm", "above",
                     "tcp_x", "tcp_y", "tcp_z"])
        for h in summary.get("holds", []):
            wr.writerow([h["turn"], h["tool"], h["status"], h["named_cube"] or "", h["nearest_cube"],
                         f4(h["true_offset_mm"]), h["above"], *[f4(v) for v in h["tcp"]]])

    summary["finished"] = datetime.now().isoformat(timespec="seconds")
    summary.setdefault("outcome", None)
    with open(os.path.join(run_dir, "summary.json"), "w") as fh:
        json.dump(summary, fh, indent=2, default=_jsonable)
    print(f"\n[done] artifacts in {run_dir}")


def _ros_imports():
    global rclpy, Node, Image, JointState, PoseStamped, CameraInfo, rtb, SE3, op, deproject
    import rclpy as _rclpy
    from rclpy.node import Node as _Node
    from sensor_msgs.msg import Image as _Image, JointState as _JointState, CameraInfo as _CameraInfo
    from geometry_msgs.msg import PoseStamped as _PoseStamped
    import roboticstoolbox as _rtb
    from spatialmath import SE3 as _SE3
    import stage6a3c_offline_predict_v2 as _op
    import deproject as _deproject
    rclpy, Node, Image, JointState, PoseStamped, CameraInfo = (
        _rclpy, _Node, _Image, _JointState, _PoseStamped, _CameraInfo)
    rtb, SE3, op, deproject = _rtb, _SE3, _op, _deproject


if __name__ == "__main__":
    main()
