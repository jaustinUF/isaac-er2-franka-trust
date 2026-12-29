"""
stage6a4d_align_test.py -- Stage 6A4d build step 3: THE CORRECTION MOVE ALONE (no ER 2).
Copy of stage6a4c_wrist_capture.py (unchanged there). ONE addition: align_to_point(), the
stage-2 tool's core, written so step 4 can lift it unchanged as ER 2's tool. Here the
wrist point it receives is the TRUE cube top-face center projected into the wrist frame
(a perfect pointer), so any remaining error is OURS (camera model, motion), not ER 2's.

align_to_point(wrist [y, x], 0-1000)   (decisions in claude/Stage_6A4d_design_record.md)
  0. LIMIT       call count > ALIGN_LIMIT (3) for this task -> "limit_reached", no motion.
  1. MEASURE     [y, x] -> pixel -> ray through the WRIST camera model -> point on the
                 cube-top plane z0 = cube size. Camera pose = FK(measured joints) x mount
                 (the deployable account), K = Isaac's /wrist_camera/camera_info.
                 offset = that point - measured TCP, horizontal only.
  2. DEADBAND    |offset| <= 1 mm -> "within_deadband", no motion ("aligned" = a second
                 pointing sample agrees with the first).
  3. CAP         |offset| > 40 mm -> "rejected_too_large", no motion.
  4. SOLVE       IK for (TCP target xy = point xy, z = hover height, fingers down, same
                 heading), seeded from the CURRENT commanded joints (not READY: no READY
                 routing, so the wrist view and the alignment are kept).
                 Gates: op's IK gates; JOINT GATE largest |dq| <= 0.39 rad (step 2,
                 measured worst 0.260 rad x 1.5); path sweep (op.sweep). Any fail ->
                 "motion_failed", no motion.
  5. MOVE        min-jerk over a FIXED 2.0 s (not op's speed-based duration), hold, one
                 droop correction (the 6A3c pattern), judge.
  6. RETURN      what ER 2 will get: status, offset size (mm), motion error (mm, measured
                 TCP vs the commanded target). The full offset VECTOR and every internal
                 number go to the logs only (decision 2: size to ER 2, direction logged).

SEQUENCE per offset (mirrors a good ER 2 run):
    hover at the injected offset -> capture -> align #1 -> capture -> align #2 (confirm)
    -> capture ... stops at the first status that is not "corrected", or at the limit.
  The true point is ROUNDED to ER 2's 0-1000 grid (ER 2 sends integers; <= ~0.6 px,
  ~0.13 mm at the cube top); the unrounded value is logged beside it.
  Default offsets: the 6A4c five (incl. the hard case dx-30) + 45,0 to exercise the CAP
  (expected: rejected_too_large, no motion).

PREDICTIONS (before the run): (0,0) -> within_deadband on call 1. +-30 mm -> corrected
  (~30 mm), then within_deadband. 45 mm -> rejected_too_large. Final true offset a few
  tenths of a mm at most; joint change <= ~0.2 rad; ~2 s move + holds per correction.

Artifacts: as 6A4c (run.json, summary.json, captures.csv, frames/, steps.csv), plus
    align.csv    one row per align_to_point call (4 dp): input point (rounded and
                 not), offset vector and size, status, gates, |dq|, motion error,
                 true offset before and after, sim steps and wall time
    summary.json gains "align" (full records) and "tasks" (per-offset outcome)
Capture tags: hover_dx+30_dy+0, then hover_dx+30_dy+0_a1, _a2 after each align call.

RUN (node restarted; same --cube-xy and --cube-size on both sides; LIT scene)
    ./stage6a4c_camera_node_v2.sh --cube-xy 0.5,0.0 --wrist-light-intensity 20000
    ./stage6a4d_align_test.sh     --cube-xy 0.5,0.0

Everything below is the stage6a4c_wrist_capture.py docstring, unchanged.
---------------------------------------------------------------------------
stage6a4c_wrist_capture.py -- Stage 6A4c, first deliverable: PARK AND CAPTURE.
Perception data only: no ER 2, no tool loop. Our script moves the arm to known
poses and saves what BOTH cameras see, plus every account of where the wrist
camera is.

WHY: before ER 2 sees a single wrist frame we check that the wrist camera is where
we think it is (pose), sees what we predicted (footprint, TCP pixel, fingertips,
lighting), and that our camera model projects the cube onto the rendered cube.
Then the saved frames feed a 6A4-style hover check (separate script, next).

MOTION: copied from stage6a4b_tool_loop_v3.py hover_tool (unchanged there), minus
the ER 2 point and deprojection: the hover target is the TRUE cube top plus a known
horizontal OFFSET. Route current -> READY -> hover, plant-clocked min-jerk moves,
gates + path sweep, one droop correction. Same hold lengths, same steps.csv format.

POSES (default, cube at (0.50, 0), 5 cm):
    ready             arm at READY (the wrist camera's widest view of the workspace)
    hover offsets     TCP target = cube top center + (dx, dy) + 0.10 m up, with
                      (dx, dy) in mm: (0,0) (+30,0) (-30,0) (0,+30) (0,-30).
                      +x = away from the robot base, toward the front camera.
                      dx = +30 reproduces the 6A4b v1 near-miss (those runs landed
                      28-34 mm toward the camera); dx = -30 is the mirror case.

THREE ACCOUNTS OF THE WRIST CAMERA POSE (logged for every capture):
    fk      FK(measured joints) x mount transform   -- the DEPLOYABLE account
                                                       (a real robot knows its joints)
    hand    measured hand pose (/gripper_pose) x mount
    isaac   Isaac's own get_world_pose(camera_axes="ros") of the camera prim
            (/wrist_camera/pose)                     -- the SIM'S account, truth here
Expected: all three agree to well under 1 mm / 0.1 deg. fk vs hand = the 3c FK check;
hand vs isaac = "is the prim mounted where we said" (same constants on both sides).

CAMERA-MODEL CHECK (per capture, using the fk account): project the cube's top-face
corners and center into the wrist image; compare with a red-pixel mask of the
rendered frame; write an overlay PNG (yellow = projected top face, cyan + = projected
top-face center, green x = TCP pixel). The mask centroid is biased toward any
visible cube side, so expect a few px; a gross miss = model or mount error.

TCP PIXEL: the projection of the point directly below the TCP on the cube-top plane.
Fixed in the image because the camera is fixed to the hand (predicted ~(935, 360)).
"Directly above" = cube top center at the TCP pixel.

INTRINSICS: K comes from /wrist_camera/camera_info (Isaac's get_intrinsics_matrix);
checked against K computed here from the D435 HFOV (fx should be ~923 px).

Artifacts: runs/wrist_capture_<ts>/
    run.json        settings, mount, offsets, cube
    summary.json    per capture: motion record, three poses + differences, K,
                    projections, mask stats, truth offsets (px and mm)
    captures.csv    one row per capture, 4 dp
    frames/         <tag>_wrist.png, <tag>_front.png, <tag>_wrist_overlay.png
    steps.csv       one row per sim step (7 dp m/rad, 8 dp quaternions, as 6A4b)

RUN (node restarted; same --cube-xy and --cube-size on both sides)
    ./stage6a4c_camera_node.sh --cube-xy 0.5,0.0
    ./stage6a4c_wrist_capture.sh --cube-xy 0.5,0.0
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
# CONFIG (6A4b values unless marked)
# ----------------------------------------------------------------------------
STATE_TOPIC       = "/joint_states"
GRIPPER_TOPIC     = "/gripper_pose"
COMMAND_TOPIC     = "/joint_command"
IMAGE_TOPIC       = "/camera/image_raw"
WRIST_IMAGE_TOPIC = "/wrist_camera/image_raw"       # NEW
WRIST_INFO_TOPIC  = "/wrist_camera/camera_info"     # NEW
WRIST_POSE_TOPIC  = "/wrist_camera/pose"            # NEW
NODE_NAME         = "align_test"                    # 6A4d
ARM_JOINTS        = [f"panda_joint{k}" for k in range(1, 8)]

SIM_HZ            = 60.0
BASELINE_STEPS    = 30
PRE_HOLD_STEPS    = 15
READY_HOLD_STEPS  = 120
HOVER_HOLD_STEPS  = 180
JUDGE_STEPS       = 30
HOME_CHECK_RAD    = 0.01
FK_CHECK_MM       = 1.0
FK_CHECK_DEG      = 0.5
STATE_TIMEOUT_S   = 2.0
MOVE_TIMEOUT_S    = 60.0
CORR_ITERS        = 1

# --- NEW: wrist camera (SAME values as stage6a4c_camera_node.py) --------------
WRIST_MOUNT_T      = np.array([-0.065, 0.0, 0.0])   # m, panda_hand frame
WRIST_MOUNT_Q_WXYZ = (1.0, 0.0, 0.0, 0.0)           # identity, ROS optical axes
WRIST_RES          = (1280, 720)
WRIST_HFOV_DEG     = 69.4
POSE_AGREE_MM      = 1.0       # flag if any two pose accounts differ by more
POSE_AGREE_DEG     = 0.1
K_AGREE_REL        = 0.01      # flag if Isaac's fx differs from ours by > 1 %
DEFAULT_OFFSETS_MM = "0,0;30,0;-30,0;0,30;0,-30;45,0"   # 6A4d: + 45,0 (cap test)

# --- NEW 6A4d: align_to_point (design record decisions 3-5; step 2 for the gate) ---
DEADBAND_MM        = 1.0       # |offset| <= this -> within_deadband, no motion
CAP_MM             = 40.0      # |offset| >  this -> rejected_too_large, no motion
JOINT_GATE_RAD     = 0.39      # largest |dq| of any joint (measured worst 0.260 x 1.5)
ALIGN_MOVE_T_S     = 2.0       # fixed duration of the correction move
ALIGN_LIMIT        = 3         # align calls per task; the 4th -> limit_reached


# ----------------------------------------------------------------------------
# Geometry (6A4b, unchanged)
# ----------------------------------------------------------------------------
def quat_xyzw_to_R(x, y, z, w):
    """Rotation matrix from a ROS geometry_msgs quaternion (x,y,z,w order)."""
    n = math.sqrt(x * x + y * y + z * z + w * w)
    x, y, z, w = x / n, y / n, z / n, w / n
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w),     2 * (x * z + y * w)],
        [2 * (x * y + z * w),     1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w),     2 * (y * z + x * w),     1 - 2 * (x * x + y * y)],
    ])


def mean_rotation(Rs):
    U, _, Vt = np.linalg.svd(np.mean(Rs, axis=0))
    R = U @ Vt
    if np.linalg.det(R) < 0:
        U[:, -1] *= -1
        R = U @ Vt
    return R


def steps_move(q_a, q_b):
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


def pose_diff(a, b):
    """(C, R) pairs -> (mm, deg)."""
    return (1000 * float(np.linalg.norm(a[0] - b[0])), op.angle_deg(a[1], b[1]))


def red_mask_stats(rgb):
    """Pixels that are clearly red (lit or shadowed): r > 1.8 g, r > 1.8 b, r >= 40."""
    r, g, b = (rgb[..., k].astype(float) for k in range(3))
    m = (r >= 40) & (r > 1.8 * g) & (r > 1.8 * b)
    n = int(m.sum())
    if n == 0:
        return {"n_px": 0}
    vv, uu = np.nonzero(m)
    return {"n_px": n, "centroid_uv": [float(uu.mean() + 0.5), float(vv.mean() + 0.5)],
            "bbox_uv": [int(uu.min()), int(vv.min()), int(uu.max()) + 1, int(vv.max()) + 1],
            "mean_rgb_in_mask": [float(r[m].mean()), float(g[m].mean()), float(b[m].mean())]}


def write_overlay(rgb, path, top_uv, center_uv, tcp_uv, text):
    from PIL import Image as PILImage, ImageDraw
    im = PILImage.fromarray(rgb).convert("RGB")
    d = ImageDraw.Draw(im)
    pts = [tuple(map(float, p)) for p in top_uv]
    d.line(pts + [pts[0]], fill=(255, 255, 0), width=2)

    def cross(uv, col, diag=False, s=14):
        u, v = float(uv[0]), float(uv[1])
        if diag:
            d.line([(u - s, v - s), (u + s, v + s)], fill=col, width=3)
            d.line([(u - s, v + s), (u + s, v - s)], fill=col, width=3)
        else:
            d.line([(u - s, v), (u + s, v)], fill=col, width=3)
            d.line([(u, v - s), (u, v + s)], fill=col, width=3)
    cross(center_uv, (0, 255, 255))
    cross(tcp_uv, (0, 255, 0), diag=True)
    d.rectangle([4, 4, 4 + 7 * len(text), 22], fill=(0, 0, 0))
    d.text((8, 7), text, fill=(255, 255, 255))
    im.save(path)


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


def grab_front(node, wall_timeout=10.0):
    """6A4b grab_frame: subscribe, take one frame, unsubscribe. -> rgb or None."""
    sub = node.create_subscription(Image, IMAGE_TOPIC, node._on_image, 1)
    node.frame = None
    spin_until(node, lambda: node.frame is not None, wall_timeout)
    node.destroy_subscription(sub)
    return node.frame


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


# ----------------------------------------------------------------------------
# Motion: to READY only, or to a hover target (from 6A4b hover_tool, no ER 2)
# ----------------------------------------------------------------------------
def move_to_ready(ctx, tag):
    node = ctx.node
    rec = {"tag": tag}
    err = node.run_program([(tag + "_pre", None, PRE_HOLD_STEPS)], MOVE_TIMEOUT_S)
    if err:
        rec["error"] = f"pre-hold: {err}"
        return rec, None
    q_start = node.rows[-1]["act"].copy()
    s1 = op.sweep(ctx.panda, op.plan_move(q_start, op.READY_Q)["Q"], ctx.cx, ctx.cy)
    rec["sweep_to_ready_ok"] = bool(s1["ok"])
    if not s1["ok"]:
        rec["error"] = "sweep current->READY failed (no motion)"
        return rec, None
    Q1, T1, _ = steps_move(q_start, op.READY_Q)
    hold = tag + "_hold_ready"
    err = node.run_program([(tag + "_move_ready", Q1, len(Q1)),
                            (hold, np.repeat(op.READY_Q[None, :], HOVER_HOLD_STEPS, axis=0),
                             HOVER_HOLD_STEPS)], MOVE_TIMEOUT_S)
    if err:
        rec["error"] = f"motion: {err}"
        return rec, None
    return rec, hold


def move_to_hover(ctx, tag, tcp_target):
    """current -> READY -> hover at tcp_target (fingers down, heading psi), then one
    droop correction. Returns (record, name of the final hold phase or None)."""
    node, panda = ctx.node, ctx.panda
    p = tag + "_"
    rec = {"tag": tag, "target_tcp": np.asarray(tcp_target).tolist(), "warnings": []}
    err = node.run_program([(p + "pre", None, PRE_HOLD_STEPS)], MOVE_TIMEOUT_S)
    if err:
        rec["error"] = f"pre-hold: {err}"
        return rec, None
    q_start = node.rows[-1]["act"].copy()

    T_goal = SE3.Rt(op.fingers_down_R(ctx.psi), list(tcp_target))
    ik = op.solve(panda, T_goal, op.READY_Q)
    rec["ik"] = {k: (v_.tolist() if isinstance(v_, np.ndarray) else v_) for k, v_ in ik.items()}
    s1 = op.sweep(panda, op.plan_move(q_start, op.READY_Q)["Q"], ctx.cx, ctx.cy)
    s2 = op.sweep(panda, op.plan_move(op.READY_Q, ik["q"])["Q"], ctx.cx, ctx.cy)
    rec["sweep_to_ready_ok"], rec["sweep_to_hover_ok"] = bool(s1["ok"]), bool(s2["ok"])
    print(f"[{tag}] TCP target {np.round(T_goal.t, 4).tolist()}  IK ok {ik['ik_ok']}  "
          f"sweeps {s1['ok']}/{s2['ok']}")
    if not (ik["ik_ok"] and s1["ok"] and s2["ok"]):
        rec["error"] = f"gates: IK {ik.get('gates')}, sweeps {s1['ok']}/{s2['ok']} (no motion)"
        return rec, None

    Q1, T1, _ = steps_move(q_start, op.READY_Q)
    Q2, T2, _ = steps_move(op.READY_Q, ik["q"])
    err = node.run_program([
        (p + "move_ready", Q1, len(Q1)),
        (p + "hold_ready", np.repeat(op.READY_Q[None, :], READY_HOLD_STEPS, axis=0), READY_HOLD_STEPS),
        (p + "move_hover", Q2, len(Q2)),
        (p + "hold_hover", np.repeat(ik["q"][None, :], HOVER_HOLD_STEPS, axis=0), HOVER_HOLD_STEPS)],
        MOVE_TIMEOUT_S)
    if err:
        rec["error"] = f"motion: {err}"
        return rec, None

    hov = summarize_hold(node.rows, p + "hold_hover", ctx.tcp_off, panda)
    pos_mm = 1000 * float(np.linalg.norm(hov["tcp"] - T_goal.t))
    rec["hover_uncorrected"] = {"tcp": hov["tcp"].tolist(), "err_mm": pos_mm,
                                "tilt_deg": op.tilt_deg(hov["R"]),
                                "droop_rad": hov["droop"].tolist()}
    hold, target_cmd, q_cur, meas = p + "hold_hover", T_goal.t.copy(), ik["q"].copy(), hov["tcp"]
    final_mm = pos_mm
    for it in range(1, ctx.corr_iters + 1):
        e = meas - T_goal.t
        target_cmd = target_cmd - e
        ik_c = op.solve(panda, SE3.Rt(T_goal.R, target_cmd), q_cur)
        if not ik_c["ik_ok"]:
            rec["warnings"].append(f"correction IK refused at iteration {it}")
            break
        Qc, _, _ = steps_move(q_cur, ik_c["q"])
        ph_h = f"{p}hold_corr{it}"
        err = node.run_program([(f"{p}move_corr{it}", Qc, len(Qc)),
                                (ph_h, np.repeat(ik_c["q"][None, :], HOVER_HOLD_STEPS, axis=0),
                                 HOVER_HOLD_STEPS)], MOVE_TIMEOUT_S)
        if err:
            rec["error"] = f"correction {it}: {err}"
            return rec, None
        hc = summarize_hold(node.rows, ph_h, ctx.tcp_off, panda)
        final_mm = 1000 * float(np.linalg.norm(hc["tcp"] - T_goal.t))
        hold, meas, q_cur = ph_h, hc["tcp"], ik_c["q"].copy()
    rec["tracking_final_mm"] = final_mm
    print(f"[{tag}] tracking uncorrected {pos_mm:.4f} mm -> final {final_mm:.4f} mm")
    return rec, hold


# ----------------------------------------------------------------------------
# Capture at the current hold (NEW)
# ----------------------------------------------------------------------------
def capture(ctx, tag, hold_phase, run_dir, offset_mm=None):
    node, panda = ctx.node, ctx.panda
    h = summarize_hold(node.rows, hold_phase, ctx.tcp_off, panda)
    out = {"tag": tag, "hold_phase": hold_phase, "offset_mm": offset_mm,
           "tcp": h["tcp"].tolist(), "q_act": h["q_act"].tolist(),
           "fk_vs_meas_mm": h["fk_vs_meas_mm"]}

    front = grab_front(node)
    w = grab_wrist(node)
    if front is not None:
        with open(os.path.join(run_dir, "frames", f"{tag}_front.png"), "wb") as fh:
            fh.write(png_bytes(front))
    if not all(k in w for k in ("rgb", "K", "pose")):
        out["error"] = f"wrist topics missing: got {sorted(w)}"
        print(f"[{tag}] ERROR {out['error']}")
        return out
    with open(os.path.join(run_dir, "frames", f"{tag}_wrist.png"), "wb") as fh:
        fh.write(png_bytes(w["rgb"]))

    # -- three accounts of the wrist camera pose ----------------------------
    T_hand_fk = panda.fkine(h["q_act"], end="panda_hand")
    acc = {"fk": wrist_from_hand(T_hand_fk.t, T_hand_fk.R),
           "hand": wrist_from_hand(h["hand_p"], h["hand_R"]),
           "isaac": w["pose"]}
    out["cam_pose"] = {k: {"C": v[0].tolist(), "R_wc": v[1].tolist()} for k, v in acc.items()}
    diffs = {}
    for a, b in (("fk", "hand"), ("hand", "isaac"), ("fk", "isaac")):
        mm, deg = pose_diff(acc[a], acc[b])
        diffs[f"{a}_vs_{b}"] = {"mm": mm, "deg": deg}
    out["cam_pose_diff"] = diffs
    worst_mm = max(d["mm"] for d in diffs.values())
    worst_deg = max(d["deg"] for d in diffs.values())
    out["cam_pose_agree"] = worst_mm <= POSE_AGREE_MM and worst_deg <= POSE_AGREE_DEG

    # -- intrinsics ----------------------------------------------------------
    K_isaac, K_ours = w["K"], ctx.K_ours
    out["K_isaac"], out["K_ours"] = K_isaac.tolist(), K_ours.tolist()
    out["K_fx_rel_diff"] = float(abs(K_isaac[0, 0] - K_ours[0, 0]) / K_ours[0, 0])
    out["K_agree"] = out["K_fx_rel_diff"] <= K_AGREE_REL and w["res"] == WRIST_RES

    # -- projections with the deployable model (fk pose, Isaac's K) -----------
    cam = cam_model(K_isaac, *acc["fk"])
    cam_isaac = cam_model(K_isaac, *acc["isaac"])
    s, cx, cy = op.CUBE_SIZE, ctx.cx, ctx.cy
    top = np.array([[cx - s / 2, cy - s / 2, s], [cx + s / 2, cy - s / 2, s],
                    [cx + s / 2, cy + s / 2, s], [cx - s / 2, cy + s / 2, s]])
    center = np.array([cx, cy, s])
    below_tcp = np.array([h["tcp"][0], h["tcp"][1], s])
    top_uv = deproject.project(cam, top)
    c_uv = deproject.project(cam, center)[0]
    t_uv = deproject.project(cam, below_tcp)[0]
    t_uv_isaac = deproject.project(cam_isaac, below_tcp)[0]
    depth = float(c_uv[2])
    in_view = bool(0 <= c_uv[0] <= WRIST_RES[0] and 0 <= c_uv[1] <= WRIST_RES[1] and depth > 0)
    out["proj"] = {"top_face_uv": top_uv[:, :2].tolist(), "cube_top_center_uv": c_uv[:2].tolist(),
                   "tcp_pixel_uv": t_uv[:2].tolist(), "tcp_pixel_uv_isaac_pose": t_uv_isaac[:2].tolist(),
                   "depth_to_cube_top_m": depth, "cube_center_in_view": in_view,
                   "mm_per_px_at_cube_top": 1000 * depth / K_isaac[0, 0]}
    # truth: where the cube center sits relative to the TCP pixel
    du, dv = float(c_uv[0] - t_uv[0]), float(c_uv[1] - t_uv[1])
    off_w = center[:2] - h["tcp"][:2]
    out["truth"] = {"cube_minus_tcp_pixel_uv": [du, dv], "cube_minus_tcp_pixel_px": math.hypot(du, dv),
                    "cube_minus_tcp_world_mm": (1000 * off_w).tolist(),
                    "horizontal_offset_mm": 1000 * float(np.linalg.norm(off_w))}

    # -- rendered cube vs projection -----------------------------------------
    ms = red_mask_stats(w["rgb"])
    out["red_mask"] = ms
    if ms["n_px"]:
        out["mask_centroid_minus_proj_center_px"] = float(np.hypot(
            ms["centroid_uv"][0] - c_uv[0], ms["centroid_uv"][1] - c_uv[1]))
    text = (f"{tag}  yellow=projected top face  cyan+=top center  green x=TCP pixel  "
            f"offset {out['truth']['horizontal_offset_mm']:.1f} mm")
    write_overlay(w["rgb"], os.path.join(run_dir, "frames", f"{tag}_wrist_overlay.png"),
                  top_uv[:, :2], c_uv[:2], t_uv[:2], text)

    print(f"[{tag}] cam pose fk/hand/isaac worst {worst_mm:.4f} mm {worst_deg:.4f} deg "
          f"({'agree' if out['cam_pose_agree'] else 'DISAGREE'}); fx isaac {K_isaac[0, 0]:.2f} "
          f"ours {K_ours[0, 0]:.2f} ({'K ok' if out['K_agree'] else 'K MISMATCH'})")
    print(f"[{tag}] TCP pixel ({t_uv[0]:.1f}, {t_uv[1]:.1f})  cube center ({c_uv[0]:.1f}, "
          f"{c_uv[1]:.1f})  offset {out['truth']['horizontal_offset_mm']:.2f} mm = "
          f"{out['truth']['cube_minus_tcp_pixel_px']:.1f} px  depth {depth:.4f} m  "
          f"red px {ms['n_px']}"
          + (f", mask centroid vs projection {out['mask_centroid_minus_proj_center_px']:.1f} px"
             if ms["n_px"] else ""))
    return out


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
    sw = op.sweep(panda, Q, ctx.cx, ctx.cy)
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


def truth_wrist_yx(cap):
    """The perfect pointer: projected true top-face center (wrist pixels) -> ER 2's
    0-1000 [y, x], unrounded and ROUNDED (ER 2 sends integers)."""
    u, v = cap["proj"]["cube_top_center_uv"]
    yx = [v / WRIST_RES[1] * 1000.0, u / WRIST_RES[0] * 1000.0]
    return yx, [float(round(yx[0])), float(round(yx[1]))]


class Ctx:
    pass


# ----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="6A4d step 3: align_to_point from known offsets, no ER 2.")
    ap.add_argument("--cube-xy", dest="cube_xy", default="0.5,0.0",
                    help="TRUE cube X,Y; must match the node's --cube-xy")
    ap.add_argument("--cube-size", dest="cube_size", type=float, default=0.05)
    ap.add_argument("--offsets-mm", dest="offsets", default=DEFAULT_OFFSETS_MM,
                    help="hover offsets dx,dy in mm, ';'-separated (default %(default)s)")
    ap.add_argument("--no-ready", dest="ready", action="store_false",
                    help="skip the capture at READY")
    ap.add_argument("--runs-dir", dest="runs_dir", default=os.path.join(SCRIPT_DIR, "runs"))
    ap.add_argument("--corr-iters", dest="corr_iters", type=int, default=CORR_ITERS)
    args = ap.parse_args()

    _ros_imports()
    cx, cy = (float(v) for v in args.cube_xy.split(","))
    offsets = [tuple(float(v) for v in o.split(",")) for o in args.offsets.split(";") if o.strip()]
    op.configure(args.cube_size)
    panda = rtb.models.Panda()
    tcp_off = float(panda.grippers[0].tool.t[2])
    psi_ready = op.heading_deg(panda.fkine(op.READY_Q).R)
    psi = min((0.0, 90.0, 180.0, -90.0), key=lambda c: abs(op.wrap180(c - psi_ready)))

    run_dir = os.path.join(args.runs_dir, datetime.now().strftime("align_test_%Y%m%d_%H%M%S"))
    os.makedirs(os.path.join(run_dir, "frames"), exist_ok=True)
    run_info = {"script": os.path.basename(__file__),
                "started": datetime.now().isoformat(timespec="seconds"),
                "cube_xy_true": [cx, cy], "cube_size_m": op.CUBE_SIZE, "heading_deg": psi,
                "offsets_mm": offsets, "capture_ready": args.ready, "corr_iters": args.corr_iters,
                "wrist": {"mount_t_m": WRIST_MOUNT_T.tolist(), "mount_q_wxyz": WRIST_MOUNT_Q_WXYZ,
                          "res": WRIST_RES, "hfov_deg": WRIST_HFOV_DEG,
                          "topics": [WRIST_IMAGE_TOPIC, WRIST_INFO_TOPIC, WRIST_POSE_TOPIC]},
                "checks": {"pose_agree_mm": POSE_AGREE_MM, "pose_agree_deg": POSE_AGREE_DEG,
                           "K_agree_rel": K_AGREE_REL},
                "align": {"deadband_mm": DEADBAND_MM, "cap_mm": CAP_MM,          # NEW 6A4d
                          "joint_gate_rad": JOINT_GATE_RAD, "move_T_s": ALIGN_MOVE_T_S,
                          "limit": ALIGN_LIMIT, "point_source": "true top-face center, rounded"}}
    with open(os.path.join(run_dir, "run.json"), "w") as fh:
        json.dump(run_info, fh, indent=2)

    rclpy.init()
    node = make_node_class(Node, JointState, PoseStamped)()
    summary = {"script": run_info["script"], "started": run_info["started"],
               "cube_xy_true": [cx, cy], "captures": [], "motion": [],
               "align": [], "tasks": []}                                   # NEW 6A4d
    try:
        node.program = [("baseline", None, BASELINE_STEPS)]
        print("[info] waiting for the sim node...")
        err = spin_until(node, lambda: node.done, 60.0)
        if err:
            sys.exit(f"[error] baseline: {err}. Is stage6a4c_camera_node running?")
        base = summarize_hold(node.rows, "baseline", tcp_off, panda)
        home_dev = float(np.max(np.abs(base["q_act"] - op.HOME_Q)))
        summary["baseline"] = {"max_home_dev_rad": home_dev, "fk_vs_meas_mm": base["fk_vs_meas_mm"],
                               "fk_vs_meas_deg": base["fk_vs_meas_deg"]}
        print(f"[baseline] max |q - HOME_Q| {home_dev:.4f} rad, FK vs measured "
              f"{base['fk_vs_meas_mm']:.4f} mm / {base['fk_vs_meas_deg']:.4f} deg")
        if home_dev > HOME_CHECK_RAD:
            sys.exit("[baseline] REFUSE: arm is not at home. Restart the sim node.")
        if base["fk_vs_meas_mm"] > FK_CHECK_MM or base["fk_vs_meas_deg"] > FK_CHECK_DEG:
            sys.exit("[baseline] REFUSE: measured TCP disagrees with FK.")

        ctx = Ctx()
        ctx.node, ctx.panda, ctx.tcp_off, ctx.psi = node, panda, tcp_off, psi
        ctx.cx, ctx.cy, ctx.corr_iters = cx, cy, args.corr_iters
        ctx.K_ours = K_from_hfov(WRIST_HFOV_DEG, WRIST_RES)

        summary["captures"].append(capture(ctx, "home", "baseline", run_dir))

        if args.ready:
            rec, hold = move_to_ready(ctx, "ready")
            summary["motion"].append(rec)
            if hold:
                summary["captures"].append(capture(ctx, "ready", hold, run_dir))
            else:
                print(f"[ready] skipped capture: {rec.get('error')}")

        for dx, dy in offsets:
            tag = f"hover_dx{dx:+.0f}_dy{dy:+.0f}"
            target = [cx + dx / 1000.0, cy + dy / 1000.0, op.CUBE_SIZE + op.HOVER_M]
            rec, hold = move_to_hover(ctx, tag, target)
            summary["motion"].append(rec)
            if hold is None:
                print(f"[{tag}] skipped capture: {rec.get('error')}")
                continue
            cap = capture(ctx, tag, hold, run_dir, offset_mm=[dx, dy])
            summary["captures"].append(cap)

            # NEW 6A4d: align until a status other than "corrected" (or the limit)
            task = {"offset_mm": [dx, dy], "calls": 0, "statuses": [], "er2_results": []}
            while "proj" in cap:
                yx_raw, yx = truth_wrist_yx(cap)
                er2, arec, moved = align_to_point(ctx, task, yx, hold, np.array(cap["K_isaac"]),
                                                  f"{tag}_a{task['calls'] + 1}")
                arec.update(offset_task_mm=[dx, dy], wrist_yx_unrounded=yx_raw)
                summary["align"].append(arec)
                task["statuses"].append(er2["status"])
                task["er2_results"].append(er2)
                if moved:
                    hold = moved
                    cap = capture(ctx, arec["tag"], hold, run_dir, offset_mm=[dx, dy])
                    summary["captures"].append(cap)
                if er2["status"] != "corrected":
                    break
            task["final_true_offset_mm"] = cap.get("truth", {}).get("horizontal_offset_mm")
            summary["tasks"].append(task)
            print(f"[{tag}] TASK: {' -> '.join(task['statuses'])}   final true offset "
                  f"{task['final_true_offset_mm']:.4f} mm" if task["final_true_offset_mm"] is not None
                  else f"[{tag}] TASK: {task['statuses']} (no final capture)")
    finally:
        _write_outputs(run_dir, node, tcp_off, summary)
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


def _write_outputs(run_dir, node, tcp_off, summary):
    # captures.csv (4 dp)
    def f4(v):
        if v is None:
            return ""
        if isinstance(v, (bool, np.bool_)):
            return str(bool(v))
        if isinstance(v, (int, np.integer)):
            return str(v)
        return op.f4(v)
    hdr = ["tag", "offset_dx_mm", "offset_dy_mm", "true_offset_mm", "tcp_px_u", "tcp_px_v",
           "cube_px_u", "cube_px_v", "cube_minus_tcp_px", "depth_m", "mm_per_px",
           "cam_fk_vs_isaac_mm", "cam_fk_vs_isaac_deg", "cam_hand_vs_isaac_mm", "pose_agree",
           "fx_isaac", "K_agree", "red_px", "mask_vs_proj_px"]
    with open(os.path.join(run_dir, "captures.csv"), "w", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(hdr)
        for c in summary.get("captures", []):
            if "proj" not in c:
                wr.writerow([c["tag"]] + [""] * (len(hdr) - 1))
                continue
            o = c["offset_mm"] or [None, None]
            pr, tr, d = c["proj"], c["truth"], c["cam_pose_diff"]
            wr.writerow([c["tag"], f4(o[0]), f4(o[1]), f4(tr["horizontal_offset_mm"]),
                         f4(pr["tcp_pixel_uv"][0]), f4(pr["tcp_pixel_uv"][1]),
                         f4(pr["cube_top_center_uv"][0]), f4(pr["cube_top_center_uv"][1]),
                         f4(tr["cube_minus_tcp_pixel_px"]), f4(pr["depth_to_cube_top_m"]),
                         f4(pr["mm_per_px_at_cube_top"]), f4(d["fk_vs_isaac"]["mm"]),
                         f4(d["fk_vs_isaac"]["deg"]), f4(d["hand_vs_isaac"]["mm"]),
                         f4(c["cam_pose_agree"]), f4(c["K_isaac"][0][0]), f4(c["K_agree"]),
                         f4(c["red_mask"]["n_px"]), f4(c.get("mask_centroid_minus_proj_center_px"))])
    # align.csv (NEW 6A4d, 4 dp)
    ahdr = ["tag", "offset_task_dx_mm", "offset_task_dy_mm", "call", "status", "wrist_y_sent",
            "wrist_x_sent", "wrist_y_unrounded", "wrist_x_unrounded", "offset_dx_mm", "offset_dy_mm",
            "offset_mm", "true_offset_before_mm", "gate_ik", "gate_joint", "gate_sweep",
            "dq_max_rad", "dq_max_joint", "peak_v_rad_s", "uncorrected_mm", "motion_err_mm",
            "tilt_deg", "heading_err_deg", "true_offset_after_mm", "sim_steps", "wall_s", "reason"]
    with open(os.path.join(run_dir, "align.csv"), "w", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(ahdr)
        for a in summary.get("align", []):
            g = a.get("gates", {})
            oxy = a.get("offset_mm_xy", [None, None])
            ot = a.get("offset_task_mm", [None, None])
            yu = a.get("wrist_yx_unrounded", [None, None])
            wr.writerow([a["tag"], f4(ot[0]), f4(ot[1]), a["call"], a["status"],
                         f4(a["wrist_yx"][0]), f4(a["wrist_yx"][1]), f4(yu[0]), f4(yu[1]),
                         f4(oxy[0]), f4(oxy[1]), f4(a.get("offset_mm")),
                         f4(a.get("true_offset_before_mm")), f4(g.get("ik")), f4(g.get("joint_gate")),
                         f4(g.get("sweep")), f4(a.get("dq_max_rad")), f4(a.get("dq_max_joint")),
                         f4(a.get("peak_v_rad_s")), f4(a.get("uncorrected_mm")),
                         f4(a.get("motion_err_mm")), f4(a.get("tilt_deg")),
                         f4(a.get("heading_err_deg")), f4(a.get("true_offset_after_mm")),
                         a.get("sim_steps", ""), f4(a.get("wall_s")), a.get("reason", "")])
    # steps.csv (6A4b format)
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
        wr = csv.writer(fh)
        wr.writerow(hdr)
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
            wr.writerow([fmt(c_, v) for c_, v in zip(hdr, row)])
    summary["finished"] = datetime.now().isoformat(timespec="seconds")
    with open(os.path.join(run_dir, "summary.json"), "w") as fh:
        json.dump(summary, fh, indent=2, default=_jsonable)
    print(f"\n[done] artifacts in {run_dir}")


def _jsonable(o):
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, np.bool_):
        return bool(o)
    return str(o)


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
