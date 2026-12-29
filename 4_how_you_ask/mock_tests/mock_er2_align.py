#!/usr/bin/env python3
"""mock_er2_align.py -- 6A4e MOCK HARNESS for stage6a4e_er2_align_loop.py (no Isaac, no ROS,
no API). Rebuilt 2026-12-19 (the 6A4d harness lived in Claude's cloud workspace and was lost).

Runs the REAL script's main() unchanged, with these stand-ins put in sys.modules /
google.genai before it imports them:

  FAKE ROS (rclpy, rclpy.node, sensor_msgs.msg, geometry_msgs.msg)
    Per-subscription message queues with the script's QoS depths (10 for /joint_states and
    /gripper_pose, 1 for images); rclpy.spin_once() runs ONE callback, oldest message first,
    and steps the plant only when every queue is empty. So the queue that builds up while
    ER 2 "thinks" (FakeER2 calls world.idle()) is drained exactly as on the real system.
  FAKE PLANT
    First-order lag (alpha = 0.12 per step) toward the last command + a constant droop on
    j2/j4/j6 (gives ~1.5-2 mm uncorrected, like Isaac). /gripper_pose = FK(true q) hand
    pose. Optional --rate N: sleep to N steps/s (Isaac ~54 with both cameras) to test the
    wall-clock watchdogs; default = as fast as possible.
  SYNTHETIC CAMERAS
    Floor + the cube's visible faces (red top, darker sides) drawn through the FRONT
    calibration (calib_dump.json) and through a WRIST pinhole (K from the 69.4 deg HFOV,
    pose = FK(true q) x mount). Same camera model as the script, so this proves internal
    consistency only (the real overlays proved the conventions in 6A4c/6A4d).
  FAKE ER 2 (google.genai.Client replaced; real google.genai TYPES used for every
    request/response so the SDK objects the script builds are exercised)
    A scripted policy that reads the latest function responses in the history:
    hover first; then align until "within_deadband" -> task_complete success;
    "limit_reached" -> task_complete failure. Points come from the TRUE cube projected
    into the right camera (rounded to the 0-1000 grid) plus scripted errors in mm on the
    cube top. Scenario hooks: text-only turns, empty responses, align before hover, bad
    arguments, front coordinates sent to align (frame mix-up), never-complete.
    Every request is checked: <= 2 images (latest only), image placeholders present,
    user/model turns alternate, 3 tool declarations, thought parts returned intact.
  FAULTS
    flip    +1.2 rad on j7 added to the FIRST IK answer inside align_to_point AFTER op's
            gates ran (the 6A4d step-3 fault test): only the 0.39 rad joint gate can catch it.
    silent  the plant stops publishing for 3 s once the align move is 30 steps in.

USAGE
    python mock_er2_align.py --list
    python mock_er2_align.py --scenario S01 [--script ../stage6a4e_er2_align_loop.py]
    python mock_er2_align.py --all
"""
import argparse
import collections
import importlib.util
import inspect
import json
import math
import os
import subprocess
import sys
import time
import types as pytypes

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SCRIPT = os.path.join(os.path.dirname(HERE), "stage6a4e_er2_align_loop.py")

ALPHA = 0.12
DROOP = np.array([0.0, 0.0030, 0.0, 0.0025, 0.0, -0.0020, 0.0])
NOMINAL_RATE = 54.0                       # steps/s (Isaac, both cameras): used for idle()
MOUNT_T = np.array([-0.065, 0.0, 0.0])    # mock's OWN copy of the wrist mount
RES = (1280, 720)
HFOV = 69.4
ARM = [f"panda_joint{k}" for k in range(1, 8)]

# ----------------------------------------------------------------------------
# Scenarios: script args, ER 2 policy, faults, expectations
#   front_err_mm  (dx, dy) on the cube top added to ER 2's FRONT point
#   wrist_err_mm  list per align call of (dx, dy); last entry repeats
#   turns         {turn: "text" | "empty" | "align_first" | "bad_align" | "front_coords"}
# ----------------------------------------------------------------------------
SCENARIOS = {
    "S01": dict(desc="baseline: coarse 2.9 mm off (one front grid step), good wrist pointing",
                args=[], front_err_mm=(2.9, 0.0), wrist_err_mm=[(0.1, 0.05)],
                expect=dict(outcome="task_complete", claim="success", seq=["hover:reached", "align:corrected", "align:within_deadband"], agree="agree")),
    "S02": dict(desc="hover bias +30,0", args=["--hover-bias-mm=30,0"], wrist_err_mm=[(0.1, 0.0)],
                expect=dict(outcome="task_complete", claim="success", seq=["hover:reached", "align:corrected", "align:within_deadband"], agree="agree")),
    "S03": dict(desc="hover bias -30,0 + 7.9 mm 'object middle' pull on the FIRST wrist point",
                args=["--hover-bias-mm=-30,0"], wrist_err_mm=[(7.9, 0.0), (0.1, 0.0)],
                expect=dict(outcome="task_complete", claim="success", seq=["hover:reached", "align:corrected", "align:corrected", "align:within_deadband"], agree="agree")),
    "S04": dict(desc="bias 0,+30", args=["--hover-bias-mm=0,30"], wrist_err_mm=[(0.0, 0.1)],
                expect=dict(outcome="task_complete", claim="success", seq=["hover:reached", "align:corrected", "align:within_deadband"], agree="agree")),
    "S05": dict(desc="bias 0,-30", args=["--hover-bias-mm=0,-30"], wrist_err_mm=[(0.0, -0.1)],
                expect=dict(outcome="task_complete", claim="success", seq=["hover:reached", "align:corrected", "align:within_deadband"], agree="agree")),
    "S06": dict(desc="LIMIT: wrist pointing alternates +-3 mm -> 3 corrected, 4th limit_reached -> failure",
                args=[], wrist_err_mm=[(-3.0, 0.0), (3.0, 0.0), (-3.0, 0.0), (3.0, 0.0)], front_err_mm=(2.9, 0.0),
                expect=dict(outcome="task_complete", claim="failure", seq=["hover:reached", "align:corrected", "align:corrected", "align:corrected", "align:limit_reached"])),
    "S07": dict(desc="FLIP fault on the first align IK -> joint gate -> motion_failed (no motion), retry ok",
                args=["--hover-bias-mm=20,0"], wrist_err_mm=[(0.1, 0.0)], faults=["flip"],
                expect=dict(outcome="task_complete", claim="success", seq=["hover:reached", "align:motion_failed", "align:corrected", "align:within_deadband"], agree="agree", msg2="The move could not be made safely; the arm did not move.")),
    "S08": dict(desc="re-prompt: turn 2 text only -> one re-prompt -> recovers",
                args=["--hover-bias-mm=20,0"], wrist_err_mm=[(0.1, 0.0)], turns={2: "text"},
                expect=dict(outcome="task_complete", claim="success", seq=["hover:reached", "align:corrected", "align:within_deadband"], reprompts=1, agree="agree")),
    "S09": dict(desc="not_found: turns 2 and 3 text only -> stop",
                args=[], turns={2: "text", 3: "text"},
                expect=dict(outcome="not_found", seq=["hover:reached"], reprompts=1)),
    "S10": dict(desc="empty response on turn 2 -> re-prompt appended to the last user turn -> recovers",
                args=["--hover-bias-mm=20,0"], wrist_err_mm=[(0.1, 0.0)], turns={2: "empty"},
                expect=dict(outcome="task_complete", claim="success", seq=["hover:reached", "align:corrected", "align:within_deadband"], reprompts=1, agree="agree")),
    "S11": dict(desc="frame mix-up: first align sends the FRONT point -> rejected_too_large, then ok",
                args=["--hover-bias-mm=20,0"], wrist_err_mm=[(0.1, 0.0)], turns={2: "front_coords"},
                expect=dict(outcome="task_complete", claim="success", seq=["hover:reached", "align:rejected_too_large", "align:corrected", "align:within_deadband"], agree="agree")),
    "S12": dict(desc="SILENT plant 3 s during the align move -> motion_failed (partway), retry ok",
                args=["--hover-bias-mm=20,0"], wrist_err_mm=[(0.1, 0.0)], faults=["silent"],
                expect=dict(outcome="task_complete", claim="success", seq=["hover:reached", "align:motion_failed", "align:corrected", "align:within_deadband"], msg2="The move did not finish; the arm stopped partway.")),
    "S13": dict(desc="align BEFORE any hover, then a bad align point: both counted, no motion",
                args=[], front_err_mm=(0.0, 0.0), wrist_err_mm=[(0.1, 0.0)], turns={1: "align_first", 3: "bad_align"},
                expect=dict(outcome="task_complete", seq_prefix=["align:motion_failed", "hover:reached", "align:motion_failed"])),
    "S14": dict(desc="TURN CAP: ER 2 never calls task_complete -> 8 turns",
                args=["--hover-bias-mm=20,0"], wrist_err_mm=[(0.1, 0.0)], never_complete=True,
                expect=dict(outcome="turn_cap", turns=8)),
    "S15": dict(desc="THROTTLED 54 steps/s, ER 2 thinks 5 s: watchdogs vs ~10 s align calls",
                args=["--hover-bias-mm=30,0"], wrist_err_mm=[(0.1, 0.0)], rate=54.0, think_s=5.0,
                expect=dict(outcome="task_complete", claim="success", seq=["hover:reached", "align:corrected", "align:within_deadband"], agree="agree")),
}


# ----------------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------------
def R_to_quat_xyzw(R):
    tr = np.trace(R)
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        w, x, y, z = 0.25 * s, (R[2, 1] - R[1, 2]) / s, (R[0, 2] - R[2, 0]) / s, (R[1, 0] - R[0, 1]) / s
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        s = math.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2]) * 2
        w, x, y, z = (R[2, 1] - R[1, 2]) / s, 0.25 * s, (R[0, 1] + R[1, 0]) / s, (R[0, 2] + R[2, 0]) / s
    elif R[1, 1] > R[2, 2]:
        s = math.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2]) * 2
        w, x, y, z = (R[0, 2] - R[2, 0]) / s, (R[0, 1] + R[1, 0]) / s, 0.25 * s, (R[1, 2] + R[2, 1]) / s
    else:
        s = math.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1]) * 2
        w, x, y, z = (R[1, 0] - R[0, 1]) / s, (R[0, 2] + R[2, 0]) / s, (R[1, 2] + R[2, 1]) / s, 0.25 * s
    return x, y, z, w


def ns(**kw):
    return pytypes.SimpleNamespace(**kw)


# ----------------------------------------------------------------------------
# The world: plant, topics, cameras
# ----------------------------------------------------------------------------
class World:
    def __init__(self, sc, cube_xy, cube_size, calib):
        import roboticstoolbox as rtb
        import deproject
        self.dp = deproject
        self.panda = rtb.models.Panda()
        self.cx, self.cy = cube_xy
        self.s = cube_size
        self.front_cam = deproject.load_calibration(calib)
        f = (RES[0] / 2) / math.tan(math.radians(HFOV) / 2)
        self.K = np.array([[f, 0, RES[0] / 2], [0, f, RES[1] / 2], [0, 0, 1.0]])
        self.q = None             # set from op.HOME_Q in install()
        self.q_target = None
        self.steps = 0
        self.seq = 0
        self.subs = []
        self.rate = sc.get("rate")
        self.faults = set(sc.get("faults", []))
        self.silent_until = None
        self.silent_done = False
        self.flip_pending = "flip" in self.faults
        self.t_last_step = time.time()
        self.requests = []        # per ER 2 request: checks
        self.notes = []

    # ---- plant ------------------------------------------------------------
    def step(self):
        self.q = self.q + ALPHA * (self.q_target + DROOP - self.q)
        self.steps += 1
        if self.rate:
            dt = 1.0 / self.rate - (time.time() - self.t_last_step)
            if dt > 0:
                time.sleep(dt)
        self.t_last_step = time.time()
        self.publish_all()

    def idle(self, seconds):
        """ER 2 is thinking: the sim keeps stepping, nobody spins, queues fill (depth caps)."""
        if self.rate:
            time.sleep(seconds)
        for _ in range(int(seconds * NOMINAL_RATE)):
            self.q = self.q + ALPHA * (self.q_target + DROOP - self.q)
            self.steps += 1
            self.publish_all()
        self.t_last_step = time.time()

    def hand(self):
        T = self.panda.fkine(self.q, end="panda_hand")
        return T.t.copy(), np.array(T.R)

    def wrist_pose(self):
        p, R = self.hand()
        return p + R @ MOUNT_T, R

    def wrist_cam(self):
        C, R = self.wrist_pose()
        return self.dp.CameraModel(K=self.K, R_wc=R, C=C, width=RES[0], height=RES[1])

    # ---- messages ---------------------------------------------------------
    def make_msg(self, topic):
        stamp = ns(sec=self.steps, nanosec=0)
        if topic == "/joint_states":
            return ns(header=ns(stamp=stamp), name=ARM + ["panda_finger_joint1", "panda_finger_joint2"],
                      position=[float(v) for v in self.q] + [0.04, 0.04])
        if topic in ("/gripper_pose", "/wrist_camera/pose"):
            p, R = self.hand() if topic == "/gripper_pose" else self.wrist_pose()
            x, y, z, w = R_to_quat_xyzw(R)
            return ns(header=ns(stamp=stamp), pose=ns(position=ns(x=p[0], y=p[1], z=p[2]),
                                                       orientation=ns(x=x, y=y, z=z, w=w)))
        if topic == "/camera/image_raw":
            return self.image_msg(self.render(self.front_cam))
        if topic == "/wrist_camera/image_raw":
            return self.image_msg(self.render(self.wrist_cam()))
        if topic == "/wrist_camera/camera_info":
            return ns(header=ns(stamp=stamp), k=[float(v) for v in self.K.ravel()],
                      width=RES[0], height=RES[1])
        return None

    @staticmethod
    def image_msg(rgb):
        h, w, _ = rgb.shape
        return ns(height=h, width=w, encoding="rgb8", step=w * 3, data=rgb.tobytes())

    def render(self, cam):
        from PIL import Image, ImageDraw
        W_, H_ = cam.width, cam.height
        im = Image.new("RGB", (W_, H_), (110, 110, 105))
        d = ImageDraw.Draw(im)
        cx, cy, s, h = self.cx, self.cy, self.s / 2, self.s
        V = np.array([[cx + a * s, cy + b * s, z] for z in (0.0, h) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        faces = {"top": ([4, 5, 6, 7], np.array([0, 0, 1.0]), (205, 30, 30)),
                 "-x": ([0, 3, 7, 4], np.array([-1.0, 0, 0]), (130, 15, 15)),
                 "+x": ([1, 2, 6, 5], np.array([1.0, 0, 0]), (140, 18, 18)),
                 "-y": ([0, 1, 5, 4], np.array([0, -1.0, 0]), (120, 14, 14)),
                 "+y": ([3, 2, 6, 7], np.array([0, 1.0, 0]), (125, 16, 16))}
        uvz = self.dp.project(cam, V)
        for name, (idx, nrm, col) in faces.items():
            ctr = V[idx].mean(axis=0)
            if np.dot(ctr - cam.C, nrm) >= 0:            # facing away from the camera
                continue
            if np.any(uvz[idx, 2] <= 0.01):
                continue
            d.polygon([(float(uvz[i, 0]), float(uvz[i, 1])) for i in idx], fill=col)
        return np.asarray(im, dtype=np.uint8)

    def publish_all(self):
        for sub in self.subs:
            msg = self.make_msg(sub.topic)
            if msg is not None:
                self.seq += 1
                sub.q.append((self.seq, msg))

    # ---- rclpy.spin_once ----------------------------------------------------
    def spin_once(self, node, timeout_sec=0.0):
        self.check_faults(node)
        if self.silent_until is not None and time.time() < self.silent_until:
            time.sleep(timeout_sec or 0.05)
            return
        ready = [s for s in self.subs if s.q]
        if not ready:
            self.step()
            ready = [s for s in self.subs if s.q]
            if not ready:
                return
        sub = min(ready, key=lambda s: s.q[0][0])
        _, msg = sub.q.popleft()
        sub.cb(msg)

    def check_faults(self, node):
        if "silent" in self.faults and not self.silent_done:
            prog = getattr(node, "program", None)
            if prog and node.pi < len(prog) and prog[node.pi][0].endswith("move_align") and node.k >= 30:
                self.silent_until = time.time() + 3.0
                self.silent_done = True
                self.notes.append(f"silent fault fired at sim step {self.steps}")

    # ---- truth for the fake ER 2 ---------------------------------------------
    def front_yx(self, err_mm=(0.0, 0.0)):
        P = np.array([self.cx + err_mm[0] / 1000, self.cy + err_mm[1] / 1000, self.s])
        u, v, _ = self.dp.project(self.front_cam, P)[0]
        return [int(round(v / self.front_cam.height * 1000)), int(round(u / self.front_cam.width * 1000))]

    def wrist_yx(self, err_mm=(0.0, 0.0)):
        P = np.array([self.cx + err_mm[0] / 1000, self.cy + err_mm[1] / 1000, self.s])
        u, v, _ = self.dp.project(self.wrist_cam(), P)[0]
        return [int(round(v / RES[1] * 1000)), int(round(u / RES[0] * 1000))]


# ----------------------------------------------------------------------------
# Fake ROS modules
# ----------------------------------------------------------------------------
def install_fake_ros(world):
    class Sub:
        def __init__(self, topic, cb, depth):
            self.topic, self.cb = topic, cb
            self.q = collections.deque(maxlen=max(1, int(depth)))

    class Pub:
        def __init__(self, topic):
            self.topic = topic

        def publish(self, msg):
            if self.topic == "/joint_command":
                idx = {n: i for i, n in enumerate(msg.name)}
                world.q_target = np.array([msg.position[idx[n]] for n in ARM], dtype=float)

    class Node:
        def __init__(self, name):
            self._name = name

        def create_publisher(self, typ, topic, depth):
            return Pub(topic)

        def create_subscription(self, typ, topic, cb, depth):
            s = Sub(topic, cb, depth)
            world.subs.append(s)
            return s

        def destroy_subscription(self, s):
            if s in world.subs:
                world.subs.remove(s)

        def get_clock(self):
            return ns(now=lambda: ns(to_msg=lambda: ns(sec=world.steps, nanosec=0)))

        def get_logger(self):
            return ns(info=print, warn=print, error=print)

        def destroy_node(self):
            pass

    state = {"ok": False}
    rclpy = pytypes.ModuleType("rclpy")
    rclpy.init = lambda *a, **k: state.update(ok=True)
    rclpy.ok = lambda: state["ok"]
    rclpy.shutdown = lambda *a, **k: state.update(ok=False)
    rclpy.spin_once = lambda node, timeout_sec=0.0: world.spin_once(node, timeout_sec)
    rnode = pytypes.ModuleType("rclpy.node")
    rnode.Node = Node
    rclpy.node = rnode
    sm = pytypes.ModuleType("sensor_msgs")
    smm = pytypes.ModuleType("sensor_msgs.msg")

    class JointState:
        def __init__(self):
            self.header = ns(stamp=None)
            self.name, self.position = [], []
    smm.JointState = JointState
    smm.Image = type("Image", (), {})
    smm.CameraInfo = type("CameraInfo", (), {})
    sm.msg = smm
    gm = pytypes.ModuleType("geometry_msgs")
    gmm = pytypes.ModuleType("geometry_msgs.msg")
    gmm.PoseStamped = type("PoseStamped", (), {})
    gm.msg = gmm
    sys.modules.update({"rclpy": rclpy, "rclpy.node": rnode, "sensor_msgs": sm, "sensor_msgs.msg": smm,
                        "geometry_msgs": gm, "geometry_msgs.msg": gmm})


# ----------------------------------------------------------------------------
# Fake ER 2
# ----------------------------------------------------------------------------
class FakeER2:
    def __init__(self, world, sc):
        self.w, self.sc = world, sc
        self.turn = 0
        self.n_align = 0
        self.think_s = sc.get("think_s", 3.0)

    # -- request checks ---------------------------------------------------------
    def check_request(self, contents, config):
        imgs = sum(1 for c in contents for p in (c.parts or []) if getattr(p, "inline_data", None))
        placeholders = sum(1 for c in contents for p in (c.parts or [])
                           if (getattr(p, "text", None) or "").startswith("[earlier "))
        roles = [c.role for c in contents]
        alternates = all(roles[i] != roles[i + 1] for i in range(len(roles) - 1)) and roles[0] == "user"
        decls = [d.name for t in config.tools for d in t.function_declarations]
        sigs_kept = all(any(getattr(p, "thought_signature", None) for p in c.parts)
                        for c in contents if c.role == "model" and c.parts and
                        any(getattr(p, "function_call", None) for p in c.parts))
        # every request must serialize the way the SDK will send it
        for c in contents:
            c.model_dump_json(exclude_none=True)
        rec = dict(turn=self.turn, images=imgs, placeholders=placeholders, alternates=alternates,
                   decls=decls, thought_signatures_kept=sigs_kept, n_contents=len(contents))
        self.w.requests.append(rec)
        return rec

    @staticmethod
    def responses(contents):
        out = []
        for c in contents:
            if c.role == "user":
                for p in c.parts or []:
                    if getattr(p, "function_response", None):
                        out.append((p.function_response.name, dict(p.function_response.response or {})))
        return out

    def wrist_err(self):
        errs = self.sc.get("wrist_err_mm") or [(0.0, 0.0)]
        e = errs[min(self.n_align, len(errs) - 1)]
        return e

    def decide(self, contents):
        hook = (self.sc.get("turns") or {}).get(self.turn)
        resp = self.responses(contents)
        last = resp[-1] if resp else None
        hovered = any(n == "hover_above_point" and r.get("status") == "reached" for n, r in resp)
        if hook in ("text", "empty"):
            return hook, None
        if hook == "align_first":
            return "call", ("align_to_point", {"wrist_y": 500, "wrist_x": 500, "label": "red cube"})
        if hook == "bad_align":
            self.n_align += 1
            return "call", ("align_to_point", {"wrist_y": 1500, "wrist_x": 500, "label": "red cube"})
        if hook == "front_coords":
            self.n_align += 1
            y, x = self.w.front_yx()
            return "call", ("align_to_point", {"wrist_y": y, "wrist_x": x, "label": "red cube"})
        if not hovered:
            y, x = self.w.front_yx(self.sc.get("front_err_mm", (0.0, 0.0)))
            return "call", ("hover_above_point", {"front_y": y, "front_x": x, "label": "red cube top face"})
        if last and last[0] == "align_to_point" and not self.sc.get("never_complete"):
            st = last[1].get("status")
            if st == "within_deadband":
                return "call", ("task_complete", {"status": "success",
                                                  "reason": "align_to_point returned within_deadband."})
            if st == "limit_reached":
                return "call", ("task_complete", {"status": "failure",
                                                  "reason": "The align limit was reached without within_deadband."})
        y, x = self.w.wrist_yx(self.wrist_err())
        self.n_align += 1
        return "call", ("align_to_point", {"wrist_y": y, "wrist_x": x, "label": "red cube top face"})

    # -- the client surface the script uses -----------------------------------------
    def generate_content(self, model, contents, config):
        from google.genai import types
        self.turn += 1
        rec = self.check_request(contents, config)
        self.w.idle(self.think_s)
        kind, call = self.decide(contents)
        pt = 900 + 1450 * rec["images"] + 25 * rec["n_contents"]
        usage = types.GenerateContentResponseUsageMetadata(
            prompt_token_count=pt, candidates_token_count=35, thoughts_token_count=90,
            total_token_count=pt + 125)
        if kind == "empty":
            return types.GenerateContentResponse(
                candidates=[types.Candidate(content=None, finish_reason=types.FinishReason.OTHER)],
                usage_metadata=usage, model_version="mock-er2")
        thought = types.Part(text="(mock thought summary)", thought=True)
        if kind == "text":
            parts = [thought, types.Part(text="I cannot find the cube clearly in this view.")]
        else:
            name, args = call
            parts = [thought, types.Part(function_call=types.FunctionCall(id=f"fc{self.turn}", name=name, args=args),
                                         thought_signature=b"mock-signature")]
        return types.GenerateContentResponse(
            candidates=[types.Candidate(content=types.Content(role="model", parts=parts),
                                        finish_reason=types.FinishReason.STOP)],
            usage_metadata=usage, model_version="mock-er2")


def install_fake_genai(fake):
    import google.genai as genai

    class FakeClient:
        def __init__(self, api_key=None, http_options=None, **kw):
            self.models = fake
            self.vertexai = False
    genai.Client = FakeClient


def install_faults(world):
    import stage6a3c_offline_predict_v2 as op
    real_solve = op.solve

    def solve(panda, T, q0):
        out = real_solve(panda, T, q0)
        if world.flip_pending and inspect.stack()[1].function == "align_to_point":
            out = dict(out)
            out["q"] = out["q"].copy()
            out["q"][6] += 1.2                  # AFTER op's gates: they still read ik_ok True
            world.flip_pending = False
            world.notes.append("flip injected: +1.2 rad on j7 after op's gates")
        return out
    op.solve = solve


# ----------------------------------------------------------------------------
def run_one(name, script, out_root):
    sc = SCENARIOS[name]
    sys.path.insert(0, os.path.dirname(os.path.abspath(script)))
    import stage6a3c_offline_predict_v2 as op
    world = World(sc, (0.5, 0.0), 0.05, os.path.join(os.path.dirname(os.path.abspath(script)), "calib_dump.json"))
    world.q = op.HOME_Q.copy()
    world.q_target = op.HOME_Q.copy()
    install_fake_ros(world)
    fake = FakeER2(world, sc)
    install_fake_genai(fake)
    install_faults(world)
    os.environ["GEMINI_API_KEY"] = "mock"
    runs = os.path.join(out_root, name)
    os.makedirs(runs, exist_ok=True)
    spec = importlib.util.spec_from_file_location("loop_under_test", script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sys.argv = [script, "--cube-xy", "0.5,0.0", "--runs-dir", runs] + sc["args"]
    t0 = time.time()
    mod.main()
    wall = time.time() - t0
    run_dir = sorted(os.path.join(runs, d) for d in os.listdir(runs))[-1]
    summ = json.load(open(os.path.join(run_dir, "summary.json")))
    report = check(name, sc, summ, world, wall, run_dir)
    with open(os.path.join(run_dir, "mock_report.json"), "w") as fh:
        json.dump(report, fh, indent=2, default=str)
    print("MOCK_REPORT " + json.dumps(report, default=str))


def check(name, sc, s, world, wall, run_dir):
    exp = sc["expect"]
    seq = [f"{c['tool'].split('_')[0]}:{c['status']}" for c in s["calls"]]
    claim = (s.get("er2_claim") or {}).get("status")
    truth = s.get("measured_truth", {})
    res = {"scenario": name, "desc": sc["desc"], "outcome": s.get("outcome"), "turns": s.get("turns"),
           "seq": seq, "claim": claim, "agreement": truth.get("agreement"),
           "final_offset_mm": truth.get("horizontal_offset_mm"), "counts": s.get("counts"),
           "cost_usd": s.get("cost_usd"), "wall_s": round(wall, 1), "notes": world.notes,
           "max_images_per_request": max(r["images"] for r in world.requests),
           "requests": world.requests, "run_dir": run_dir}
    al = s.get("align", [])
    res["align"] = [{k: a.get(k) for k in ("tag", "status", "offset_mm", "motion_err_mm", "dq_max_rad",
                                            "er2_point_err_mm", "true_offset_after_mm", "wall_s",
                                            "sim_steps", "reason", "sent_to_er2")} for a in al]
    fails = []
    if exp.get("outcome") and s.get("outcome") != exp["outcome"]:
        fails.append(f"outcome {s.get('outcome')} != {exp['outcome']}")
    if exp.get("claim") and claim != exp["claim"]:
        fails.append(f"claim {claim} != {exp['claim']}")
    if exp.get("seq") and seq != exp["seq"]:
        fails.append(f"seq {seq} != {exp['seq']}")
    if exp.get("seq_prefix") and seq[:len(exp["seq_prefix"])] != exp["seq_prefix"]:
        fails.append(f"seq prefix {seq[:len(exp['seq_prefix'])]} != {exp['seq_prefix']}")
    if exp.get("agree") and truth.get("agreement") != exp["agree"]:
        fails.append(f"agreement {truth.get('agreement')}")
    if "reprompts" in exp and (s.get("counts") or {}).get("reprompts") != exp["reprompts"]:
        fails.append(f"reprompts {(s.get('counts') or {}).get('reprompts')}")
    if exp.get("turns") and s.get("turns") != exp["turns"]:
        fails.append(f"turns {s.get('turns')} != {exp['turns']}")
    if exp.get("msg2"):
        msgs = [(c.get("sent_to_er2") or {}).get("message") for c in s["calls"]]
        if len(msgs) < 2 or msgs[1] != exp["msg2"]:
            fails.append(f"call-2 message {msgs[1] if len(msgs) > 1 else None!r}")
    for r in world.requests:
        if r["images"] > 2:
            fails.append(f"turn {r['turn']}: {r['images']} images (latest-only broken)")
        if not r["alternates"]:
            fails.append(f"turn {r['turn']}: user/model turns do not alternate")
        if not r["thought_signatures_kept"]:
            fails.append(f"turn {r['turn']}: thought signature lost")
        if r["decls"] != ["hover_above_point", "align_to_point", "task_complete"]:
            fails.append(f"turn {r['turn']}: declarations {r['decls']}")
    if exp.get("claim") == "success" and truth.get("horizontal_offset_mm", 99) > 1.0:
        fails.append(f"final true offset {truth.get('horizontal_offset_mm'):.3f} mm > 1 mm")
    res["pass"] = not fails
    res["fails"] = fails
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--script", default=DEFAULT_SCRIPT)
    ap.add_argument("--out", default=os.path.join(HERE, "mock_runs"))
    a = ap.parse_args()
    if a.list:
        for k, v in SCENARIOS.items():
            print(f"{k}  {v['desc']}")
        return
    if a.scenario:
        run_one(a.scenario, a.script, a.out)
        return
    if a.all:
        results = []
        for k in SCENARIOS:
            p = subprocess.run([sys.executable, "-W", "ignore", __file__, "--scenario", k, "--script", a.script,
                                "--out", a.out], capture_output=True, text=True)
            line = [l for l in p.stdout.splitlines() if l.startswith("MOCK_REPORT ")]
            if not line:
                print(f"{k} CRASHED\n{p.stdout[-3000:]}\n{p.stderr[-3000:]}")
                results.append({"scenario": k, "pass": False, "fails": ["crashed"]})
                continue
            r = json.loads(line[0][len("MOCK_REPORT "):])
            results.append(r)
            print(f"{k} {'PASS' if r['pass'] else 'FAIL'}  {r['outcome']:14s} turns {r['turns']}  "
                  f"{' -> '.join(r['seq'])}  final {r['final_offset_mm'] if r['final_offset_mm'] is None else round(r['final_offset_mm'], 3)} mm"
                  f"  ${r['cost_usd']:.4f}  {r['wall_s']} s" + ("" if r["pass"] else f"\n    FAILS: {r['fails']}"))
        with open(os.path.join(a.out, "all_results.json"), "w") as fh:
            json.dump(results, fh, indent=2, default=str)
        print(f"\n{sum(r['pass'] for r in results)}/{len(results)} scenarios pass")


if __name__ == "__main__":
    main()
