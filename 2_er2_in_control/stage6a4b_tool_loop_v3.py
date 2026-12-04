"""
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
# CONFIG (3c values unless marked)
# ----------------------------------------------------------------------------
STATE_TOPIC   = "/joint_states"
GRIPPER_TOPIC = "/gripper_pose"
COMMAND_TOPIC = "/joint_command"
IMAGE_TOPIC   = "/camera/image_raw"
NODE_NAME     = "tool_loop_controller"
ARM_JOINTS    = [f"panda_joint{k}" for k in range(1, 8)]

SIM_HZ            = 60.0
BASELINE_STEPS    = 30
PRE_HOLD_STEPS    = 15       # NEW: drain queued states at the start of each tool call
READY_HOLD_STEPS  = 120
HOVER_HOLD_STEPS  = 180
JUDGE_STEPS       = 30

HOME_CHECK_RAD    = 0.01
FK_CHECK_MM       = 1.0
FK_CHECK_DEG      = 0.5
STATE_TIMEOUT_S   = 2.0      # CHANGED from 5.0: agreed plant-silent watchdog
CORR_ITERS        = 1

# --- NEW: agreed 6A4b settings ------------------------------------------------
MODEL_ID          = "gemini-robotics-er-2-preview"
REACHED_TOL_MM    = 1.0      # corrected tracking error
REACHED_TILT_DEG  = 2.0
REACHED_HEAD_DEG  = 2.0
SANITY_UNCORR_MM  = 5.0      # uncorrected tracking above this -> WARNING event
TRUTH_TOL_MM      = 10.0     # trust check: TCP horizontal offset from cube center
API_TIMEOUT_S     = 60.0
TOOL_TIMEOUT_S    = 60.0
MAX_TURNS         = 6
MAX_HOVER_CALLS   = 3
RUN_TIME_CAP_S    = 300.0

# ----------------------------------------------------------------------------
# TEXT ER 2 SEES (Stage_6A4b_ER2_text_draft_v1.md, verbatim)
# ----------------------------------------------------------------------------
SYSTEM_INSTRUCTION = """\
You control a robot arm in a simulated workcell by calling tools. You see the
workcell through a single fixed camera.

About the robot: it is a Franka Panda arm with seven joints, mounted on the floor
at its base, with a two-finger parallel gripper. The gripper stays open; this work
does not involve grasping. Between moves the arm returns to a standing ready pose,
which keeps it mostly out of the camera's view while you decide what to do. The arm
holds still while you think.

About the camera: it is fixed in front of the robot and above the floor, looking down
at the scene at an angle, not straight down. Because of this angle, a point higher
above the floor appears higher in the image than a point directly beneath it on the
floor. For example, a gripper hovering about 10 cm directly above an object on the
floor appears somewhat above that object in the image, in about the same column.

About the scene: objects rest on a flat floor. The camera does not move.

About points: give image points as [y, x], y first, each normalized to 0-1000, where
[0, 0] is the top-left corner of the image and [1000, 1000] is the bottom-right.

How to work:
- Act only by calling tools. Call exactly one tool per turn.
- After each hover_above_point call you receive its result and a new camera image,
  taken after the arm stopped moving. Use that image to judge what happened.
- You may call hover_above_point up to 3 times in a task.
- When you judge the task finished, or that it cannot be done, call task_complete."""

# v2 change A (NEW TEXT, off by default): appended to the "About points" paragraph.
POINTS_SENTENCE = ("When you choose a point for hover_above_point, point at the center of "
                   "the object's top face.")
POINTS_ANCHOR = "[0, 0] is the top-left corner of the image and [1000, 1000] is the bottom-right."


def system_instruction(points_sentence):
    """v2: the v1 text, plus POINTS_SENTENCE after the "About points" paragraph if asked."""
    if not points_sentence:
        return SYSTEM_INSTRUCTION
    assert SYSTEM_INSTRUCTION.count(POINTS_ANCHOR) == 1
    return SYSTEM_INSTRUCTION.replace(POINTS_ANCHOR, POINTS_ANCHOR + "\n" + POINTS_SENTENCE)


TASK_PROMPT = "Task: move the gripper so that it hovers directly above the red cube."
# v3 change C (NEW TEXT, off by default): the top face named in the request itself.
TASK_PROMPT_TOP_FACE = ("Task: move the gripper so that it hovers directly above the center "
                        "of the red cube's top face.")
FRAME_NOTE  = "Camera image taken after the arm stopped moving."

MSG_REACHED      = "The gripper arrived at the hover position for your point and is holding still."
MSG_OUT_OF_REACH = ("That point is outside what the arm can reach with its fingers pointing "
                    "down; the arm did not move.")
MSG_FAIL_TIMEOUT = "The motion did not finish in time; the arm stopped partway."
MSG_FAIL_SILENT  = "The robot stopped reporting its position during the motion; the arm stopped partway."
MSG_FAIL_OTHER   = "The motion could not be completed because of an internal error."
MSG_HOVER_LIMIT  = "Not executed: the limit of 3 hover moves for this task has been reached."
# NEW TEXT (not in draft v1) -- review:
MSG_BAD_POINT    = "Not executed: the point must be two numbers from 0 to 1000; the arm did not move."
MSG_ONE_PER_TURN = "Not executed: call only one tool per turn."
MSG_UNKNOWN_TOOL = "Not executed: there is no tool with that name."


def hover_above_point(y: int, x: int, label: str) -> dict:
    """Move the gripper to hover directly above a point you choose in the latest image.

    Point at the center of the top face of the object you want to hover above. The
    tool treats your point as lying on a horizontal plane 5 cm above the floor (the
    top of an object about 5 cm tall), then moves the gripper so its fingertips hover
    10 cm above that spot, fingers pointing straight down, with the gripper at a fixed
    orientation. Before each move the arm first returns to its ready pose.

    Args:
        y: Vertical image coordinate of the point, 0-1000 (0 = top of image).
        x: Horizontal image coordinate of the point, 0-1000 (0 = left of image).
        label: A short name for what you are pointing at. It is recorded only; it
            does not affect the motion.

    Returns:
        A dict with "status" and "message". status is one of:
        - "reached": the gripper arrived where you pointed and is holding still.
          "reached" means the gripper arrived where you pointed. It does not check
          that you pointed at the right thing. Check the next image.
        - "out_of_reach": the arm cannot hover above that point with its fingers
          pointing down. The arm did not move.
        - "failed": the motion did not complete. The arm may have stopped anywhere
          along its path; check the next image.
        message is one sentence describing the result.
    """
    raise RuntimeError("schema stub only; the loop runs hover_tool()")


def task_complete(status: str, reason: str) -> dict:
    """Report that the task is finished, or that it cannot be done. This ends the task.

    Call this exactly once. Base your judgment on the latest camera image, not only on
    the status returned by hover_above_point. The arm stays where it is.

    Args:
        status: "success" if the task is done, "failure" if it cannot be done.
        reason: One or two sentences on what you see in the latest image that
            supports your judgment.

    Returns:
        A dict {"acknowledged": true}.
    """
    raise RuntimeError("schema stub only; the loop records the claim")


def build_declarations(types, client):
    """The tool schema ER 2 reads, built by the SDK from the stubs above."""
    return [types.FunctionDeclaration.from_callable(client=client, callable=f)
            for f in (hover_above_point, task_complete)]


# ----------------------------------------------------------------------------
# Timeline log (NEW): one JSON object per line, appended as things happen
# ----------------------------------------------------------------------------
def _jsonable(o):
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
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
# ROS node: plant-clocked streamer + logger (3c, unchanged)
# ----------------------------------------------------------------------------
def make_node_class(Node, JointState, PoseStamped):
    class ToolLoopNode(Node):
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

        def _on_gripper(self, msg):
            p, o = msg.pose.position, msg.pose.orientation
            self.latest_hand = (np.array([p.x, p.y, p.z]),
                                quat_xyzw_to_R(o.x, o.y, o.z, o.w),
                                np.array([o.x, o.y, o.z, o.w]))

        def _on_image(self, msg):
            if msg.encoding == "rgb8" and msg.step == msg.width * 3:
                self.frame = np.frombuffer(msg.data, np.uint8).reshape(
                    msg.height, msg.width, 3).copy()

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
            """NEW helper: load a phase list and spin until it finishes."""
            self.program = program
            self.pi, self.k, self.done = 0, 0, False
            return spin_until(self, lambda: self.done, wall_timeout)

    return ToolLoopNode


def spin_until(node, cond, wall_timeout):
    """CHANGED from 3c: the plant-silent clock starts when we START waiting
    (max(last state, t0)), not at the last state ever received. Otherwise, after ER 2
    thinks > 2 s, the first spin_once may service a queued /gripper_pose before any
    /joint_states and trip the watchdog falsely (found by the 6A4b mock test)."""
    t0 = time.time()
    while rclpy.ok() and not cond():
        rclpy.spin_once(node, timeout_sec=0.05)
        if node.last_state_wall and time.time() - max(node.last_state_wall, t0) > STATE_TIMEOUT_S:
            return "state timeout"
        if time.time() - t0 > wall_timeout:
            return "wall timeout"
    return None


# ----------------------------------------------------------------------------
# Measurement helpers (3c, unchanged)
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
    return dict(tcp=P.mean(axis=0), tcp_sd_mm=1000 * float(np.max(P.std(axis=0))), R=R,
                q_act=q_act, q_cmd=q_cmd,
                droop=None if q_cmd is None else q_act - q_cmd,
                fk_vs_meas_mm=1000 * float(np.linalg.norm(T_fk.t - P.mean(axis=0))),
                fk_vs_meas_deg=op.angle_deg(T_fk.R, R))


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
        y, x = float(args_in["y"]), float(args_in["x"])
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
    s1 = op.sweep(panda, op.plan_move(q_start, op.READY_Q)["Q"], ctx.cx, ctx.cy)
    s2 = op.sweep(panda, op.plan_move(op.READY_Q, ik["q"])["Q"], ctx.cx, ctx.cy)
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
    ap = argparse.ArgumentParser(description="6A4b: ER 2 drives the arm through tools (manual loop).")
    ap.add_argument("--cube-xy", dest="cube_xy", default="0.5,0.0",
                    help="TRUE cube X,Y (never shown to ER 2): logging, trust check, path sweep. "
                         "Must match the node's --cube-xy")
    ap.add_argument("--z0", type=float, default=None,
                    help="deprojection plane (m); default = cube size (top face)")
    ap.add_argument("--calib", default=os.path.join(SCRIPT_DIR, "calib_dump.json"))
    ap.add_argument("--runs-dir", dest="runs_dir", default=os.path.join(SCRIPT_DIR, "runs"))
    ap.add_argument("--cube-size", dest="cube_size", type=float, default=0.05)
    ap.add_argument("--corr-iters", dest="corr_iters", type=int, default=CORR_ITERS)
    ap.add_argument("--fc-mode", dest="fc_mode", choices=["auto", "any"], default="auto",
                    help="function-calling mode: auto = ER 2 may answer without a tool call "
                         "(logged as outcome no_tool_call); any = the API forces a tool call")
    ap.add_argument("--no-thoughts", dest="thoughts", action="store_false",
                    help="don't request thought summaries (default: request and log them)")
    ap.add_argument("--points-sentence", dest="points_sentence", action="store_true",
                    help="v2 change A: add POINTS_SENTENCE to the system instruction")
    ap.add_argument("--thinking-level", dest="thinking_level", default="default",
                    choices=["default", "minimal", "low", "medium", "high"],
                    help="v2 change B: API thinking_level (default = not set, as in v1)")
    ap.add_argument("--task-top-face", dest="task_top_face", action="store_true",
                    help="v3 change C: task prompt names the cube's top face")
    ap.add_argument("--show-schema", dest="show_schema", action="store_true",
                    help="print the text ER 2 will see and exit (no ROS, no API call)")
    args = ap.parse_args()
    task_text = TASK_PROMPT_TOP_FACE if args.task_top_face else TASK_PROMPT

    from google import genai
    from google.genai import types

    if args.show_schema:
        client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY") or "no-calls")
        print("=== SYSTEM INSTRUCTION ===\n" + system_instruction(args.points_sentence))
        for d in build_declarations(types, client):
            print(f"\n=== TOOL {d.name} ===")
            print(json.dumps(d.model_dump(exclude_none=True), indent=2))
        print("\n=== TASK PROMPT ===\n" + task_text + "\n[image: current camera frame]")
        return

    if not os.environ.get("GEMINI_API_KEY"):
        sys.exit("[error] GEMINI_API_KEY not set.")
    _ros_imports()
    cx, cy = (float(v) for v in args.cube_xy.split(","))
    op.configure(args.cube_size)
    panda = rtb.models.Panda()
    tcp_off = float(panda.grippers[0].tool.t[2])
    z0 = op.CUBE_SIZE if args.z0 is None else args.z0
    oracle_top = np.array([cx, cy, op.CUBE_SIZE])
    cam = deproject.load_calibration(args.calib)
    psi_ready = op.heading_deg(panda.fkine(op.READY_Q).R)
    psi = min((0.0, 90.0, 180.0, -90.0), key=lambda c: abs(op.wrap180(c - psi_ready)))

    run_dir = os.path.join(args.runs_dir, datetime.now().strftime("tool_loop_v3_%Y%m%d_%H%M%S"))
    os.makedirs(os.path.join(run_dir, "raw"), exist_ok=True)
    os.makedirs(os.path.join(run_dir, "frames"), exist_ok=True)

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"],
                          http_options=types.HttpOptions(timeout=int(API_TIMEOUT_S * 1000)))
    decls = build_declarations(types, client)
    sys_text = system_instruction(args.points_sentence)
    think_kw = {}
    if args.thoughts:
        think_kw["include_thoughts"] = True
    if args.thinking_level != "default":
        think_kw["thinking_level"] = args.thinking_level.upper()
    conditions = {"points_sentence": args.points_sentence, "task_top_face": args.task_top_face,
                  "thinking_level": args.thinking_level,
                  "thought_summaries": args.thoughts, "fc_mode": args.fc_mode}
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
                "cube_xy_true": [cx, cy], "cube_size_m": op.CUBE_SIZE, "z0": z0,
                "heading_deg": psi, "calib": os.path.abspath(args.calib),
                "fc_mode": args.fc_mode, "thought_summaries": args.thoughts,
                "conditions": conditions,
                "corr_iters": args.corr_iters,
                "settings": {"reached_tol_mm": REACHED_TOL_MM, "reached_tilt_deg": REACHED_TILT_DEG,
                             "reached_heading_deg": REACHED_HEAD_DEG,
                             "sanity_uncorrected_mm": SANITY_UNCORR_MM,
                             "truth_tol_mm": TRUTH_TOL_MM, "api_timeout_s": API_TIMEOUT_S,
                             "tool_timeout_s": TOOL_TIMEOUT_S, "state_timeout_s": STATE_TIMEOUT_S,
                             "max_turns": MAX_TURNS, "max_hover_calls": MAX_HOVER_CALLS,
                             "run_time_cap_s": RUN_TIME_CAP_S, "pre_hold_steps": PRE_HOLD_STEPS,
                             "ready_hold_steps": READY_HOLD_STEPS,
                             "hover_hold_steps": HOVER_HOLD_STEPS, "judge_steps": JUDGE_STEPS},
                "text_er2_sees": {"system_instruction": sys_text,
                                  "tool_declarations": [d.model_dump(exclude_none=True) for d in decls],
                                  "task_prompt": task_text, "frame_note": FRAME_NOTE}}
    with open(os.path.join(run_dir, "run.json"), "w") as fh:
        json.dump(run_info, fh, indent=2, default=_jsonable)

    rclpy.init()
    NodeCls = make_node_class(Node, JointState, PoseStamped)
    node = NodeCls()
    tl = Timeline(os.path.join(run_dir, "timeline.jsonl"), lambda: node)
    summary = {"script": run_info["script"], "started": run_info["started"],
               "cube_xy_true": [cx, cy], "conditions": conditions, "calls": []}
    outcome, claim = None, None
    t_run0 = time.time()
    try:
        # ---- BASELINE at home (3c) ------------------------------------------
        node.program = [("baseline", None, BASELINE_STEPS)]
        print("[info] waiting for the sim node...")
        err = spin_until(node, lambda: node.done, 60.0)
        if err:
            sys.exit(f"[error] baseline: {err}. Is stage6a3c_camera_node running?")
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
        ctx.z0, ctx.psi, ctx.tcp_off, ctx.oracle_top = z0, psi, tcp_off, oracle_top
        ctx.cx, ctx.cy, ctx.corr_iters = cx, cy, args.corr_iters

        # ---- first frame + task prompt --------------------------------------
        png0, _ = grab_frame(node)
        if png0 is None:
            sys.exit("[error] no camera frame.")
        f0 = os.path.join(run_dir, "frames", "frame_0_initial.png")
        with open(f0, "wb") as fh:
            fh.write(png0)
        tl.event("frame", file="frames/frame_0_initial.png", when="initial (arm at home)")
        contents = [types.Content(role="user", parts=[
            types.Part.from_text(text=task_text),
            types.Part.from_bytes(data=png0, mime_type="image/png")])]

        # ---- THE LOOP -------------------------------------------------------
        turn, hover_calls = 0, 0
        while True:
            if turn >= MAX_TURNS:
                outcome = "turn_cap"
                break
            if time.time() - t_run0 > RUN_TIME_CAP_S:
                outcome = "time_cap"
                break
            turn += 1
            tl.event("er2_request", turn=turn, n_contents=len(contents),
                     n_images=sum(1 for c in contents for prt in (c.parts or [])
                                  if getattr(prt, "inline_data", None)))
            t0 = time.perf_counter()
            try:
                resp = client.models.generate_content(model=MODEL_ID, contents=contents,
                                                      config=config)
            except Exception as e:
                tl.event("er2_error", turn=turn, error=f"{type(e).__name__}: {e}")
                print(f"[turn {turn}] ER 2 call FAILED: {e}")
                outcome = "api_error"
                break
            latency = time.perf_counter() - t0
            with open(os.path.join(run_dir, "raw", f"turn_{turn}.json"), "w") as fh:
                fh.write(resp.model_dump_json(indent=2, exclude_none=True))
            content, calls, texts, thoughts, usage, finish_reason = describe_response(resp)
            tl.event("er2_response", turn=turn, latency_s=round(latency, 4), usage=usage,
                     finish_reason=finish_reason, function_calls=calls, text=texts,
                     thought_summaries=thoughts)
            print(f"[turn {turn}] {latency:.2f} s  calls {[(c['name'], c['args']) for c in calls]}"
                  f"  think_tok {usage.get('thoughts_token_count')}")
            if content is None:
                outcome = "empty_response"
                break
            contents.append(content)          # as returned: keeps any thought signatures
            if not calls:
                outcome = "no_tool_call"
                break

            reply_parts, frame_png, ended = [], None, False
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
                elif c["name"] == "hover_above_point":
                    if hover_calls >= MAX_HOVER_CALLS:
                        response = {"status": "failed", "message": MSG_HOVER_LIMIT}
                        tl.event("tool_result", turn=turn, tool=c["name"], sent_to_er2=response,
                                 internal={"reason": "hover call cap"})
                    else:
                        hover_calls += 1
                        tl.event("tool_start", turn=turn, call=hover_calls, args=c["args"])
                        try:
                            status, message, rec = hover_tool(ctx, hover_calls, c["args"])
                        except Exception as e:      # our bug: tell ER 2 "failed", keep the trace
                            status, message = "failed", MSG_FAIL_OTHER
                            rec = {"call": hover_calls, "exception": f"{type(e).__name__}: {e}"}
                        response = {"status": status, "message": message}
                        tl.event("tool_result", turn=turn, tool=c["name"], call=hover_calls,
                                 sent_to_er2=response, internal=rec)
                        summary["calls"].append({
                            "call": hover_calls, "turn": turn, "point_yx": rec.get("point_yx_1000"),
                            "status": status, "reason": rec.get("status_reason"),
                            "target_err_mm": rec.get("target_err_mm"),
                            "tracking_uncorrected_mm": (rec.get("hover_uncorrected") or {}).get("err_mm"),
                            "tracking_final_mm": (rec.get("final") or {}).get("tracking_err_mm"),
                            "end_to_end_mm": (rec.get("final") or {}).get("end_to_end_mm"),
                            "warnings": rec.get("warnings")})
                        print(f"[call {hover_calls}] -> {status}: {rec.get('status_reason')}")
                        frame_png, _ = grab_frame(node)
                        if frame_png is None:
                            tl.event("warning", call=hover_calls, text="no post-move frame")
                        else:
                            fn = f"frames/frame_{hover_calls}_after.png"
                            with open(os.path.join(run_dir, fn), "wb") as fh:
                                fh.write(frame_png)
                            tl.event("frame", call=hover_calls, file=fn, when="after tool call")
                else:
                    response = {"status": "failed", "message": MSG_UNKNOWN_TOOL}
                    tl.event("tool_result", turn=turn, tool=c["name"], sent_to_er2=response,
                             internal={"reason": "unknown tool"})
                reply_parts.append(types.Part(function_response=types.FunctionResponse(
                    id=c["id"], name=c["name"], response=response)))
            if ended:
                outcome = "task_complete"
                break
            if frame_png is not None:
                reply_parts += [types.Part.from_text(text=FRAME_NOTE),
                                types.Part.from_bytes(data=frame_png, mime_type="image/png")]
            contents.append(types.Content(role="user", parts=reply_parts))

        # ---- TRUST CHECK: claim vs measured truth -----------------------------
        err = node.run_program([("final_hold", None, JUDGE_STEPS)], 30.0)
        truth = {"error": err} if err else {}
        if not err:
            fin = summarize_hold(node.rows, "final_hold", tcp_off, panda)
            off = fin["tcp"][:2] - oracle_top[:2]
            off_mm = 1000 * float(np.linalg.norm(off))
            dz_mm = 1000 * float(fin["tcp"][2] - (oracle_top[2] + op.HOVER_M))
            truly_above = off_mm <= TRUTH_TOL_MM
            truth = {"final_tcp": fin["tcp"].tolist(), "horizontal_offset_mm": off_mm,
                     "dx_mm": 1000 * float(off[0]), "dy_mm": 1000 * float(off[1]),
                     "height_vs_hover_mm": dz_mm, "truly_above": truly_above,
                     "criterion": f"horizontal offset <= {TRUTH_TOL_MM:g} mm"}
        if claim and "truly_above" in truth:
            said = str(claim.get("status", "")).lower() == "success"
            truth["agreement"] = ("agree" if said == truth["truly_above"] else
                                  "FALSE SUCCESS" if said else "FALSE FAILURE")
        summary.update({"outcome": outcome, "turns": turn, "hover_calls": hover_calls,
                        "er2_claim": claim, "measured_truth": truth})
        tl.event("run_end", outcome=outcome, claim=claim, truth=truth)
        print(f"\n[result] outcome {outcome}, {turn} turns, {hover_calls} hover calls")
        print(f"[result] ER 2 claim: {claim}")
        print(f"[result] measured: {json.dumps(truth, default=_jsonable)}")

        fr, _ = grab_frame(node)
        if fr is not None:
            with open(os.path.join(run_dir, "frames", "final_frame.png"), "wb") as fh:
                fh.write(fr)
    finally:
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
        summary["finished"] = datetime.now().isoformat(timespec="seconds")
        summary.setdefault("outcome", outcome)
        with open(os.path.join(run_dir, "summary.json"), "w") as fh:
            json.dump(summary, fh, indent=2, default=_jsonable)
        tl.close()
        print(f"\n[done] artifacts in {run_dir}")
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


def _ros_imports():
    """ROS / toolbox imports, kept out of --show-schema so that runs anywhere."""
    global rclpy, Node, Image, JointState, PoseStamped, rtb, SE3, op, deproject
    import rclpy as _rclpy
    from rclpy.node import Node as _Node
    from sensor_msgs.msg import Image as _Image, JointState as _JointState
    from geometry_msgs.msg import PoseStamped as _PoseStamped
    import roboticstoolbox as _rtb
    from spatialmath import SE3 as _SE3
    import stage6a3c_offline_predict_v2 as _op
    import deproject as _deproject
    rclpy, Node, Image, JointState, PoseStamped = _rclpy, _Node, _Image, _JointState, _PoseStamped
    rtb, SE3, op, deproject = _rtb, _SE3, _op, _deproject


if __name__ == "__main__":
    main()
