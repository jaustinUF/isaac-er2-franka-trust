"""
Stage 6A6 - Camera node with MORE THAN ONE CUBE.
    Copy of stage6a4c_camera_node_v2.py (unchanged there). ONE change (HARNESS / Environment):
    --cube COLOR:X,Y   repeat once per cube; replaces --cube-xy. Default: the 6A6 baseline,
                       red:0.5,0.15 and blue:0.5,-0.15. Colors: see CUBE_COLORS.
    All cubes have the same size (--cube-size) and are visual only, like the red cube before.
    Give the loop script the SAME --cube arguments.

      ./stage6a6_camera_node.sh --cube red:0.5,0.15 --cube blue:0.5,-0.15 --wrist-light-intensity 20000

    Everything below is the stage6a4c_camera_node_v2.py docstring, unchanged.

---------------------------------------------------------------------------
Stage 6A4c v2 - Camera node with a WRIST LIGHT added beside the wrist camera.
    Copy of stage6a4c_camera_node.py (unchanged there). ONE change: a light rigidly
    attached to the hand at the wrist camera, aimed along its optical axis -- the sim
    version of the ring light / LED bar real eye-in-hand cells mount beside the camera.

    WHY (session 6A4c, 2026-11-26): at hover the hand blocks the scene's overhead light
    and the cube top renders BLACK in the wrist view (red px 0 at 3 of 5 hovers,
    wrist_capture_20261125_160125). ER 2 still pointed well on most frames, but returned
    no point 4/5 times on the black cube beside the finger (dx-30). A light beside the
    lens also hides shadows from the camera: shadows fall behind objects as seen from
    the light, which here is (almost) where the camera is.

    WRIST LIGHT
      Prim: /World/Franka/panda_hand/wrist_light, a UsdLux.DiskLight (flat emitter,
        closest stock light to a ring light). Child of the hand: moves with it.
      Pose (panda_hand frame): translation = the wrist camera's (-0.065, 0, 0);
        rotation 180 deg about x, because a DiskLight emits along its local -Z and the
        camera looks along hand +Z (checked offline with usd-core: hand pointing down
        -> emission world -Z).
      --wrist-light-intensity I   USD intensity (default 40000; tune). 0 = NO light
                                  prim at all = exactly the v1 node's scene.
      --wrist-light-radius R      disk radius in m (default 0.03, ~a small ring light)
      visibleInPrimaryRay = False so no camera renders the emitter itself.
      Expected side effect: the front camera also sees a brighter cube under the hand
      at hover; ~0.14x the hover illuminance at READY height (inverse square, 0.20 vs
      0.54 m). Re-capture both cameras; the v1 run is the comparison.

    The capture and ER 2 scripts are unchanged. RECORD the intensity used for each
    capture run (the node prints it at startup).

    Everything below is the stage6a4c_camera_node.py docstring, unchanged.

---------------------------------------------------------------------------
Stage 6A4c - Camera node with a WRIST CAMERA (eye-in-hand) added.
    Copy of stage6a3c_camera_node.py (unchanged there). ONE change: a second camera,
    rigidly attached to the hand, published on three new topics. The fixed front
    camera (eye-to-hand), the cube, the plant ports and the loop order are unchanged.

    WRIST CAMERA (decided in session 6A4c, 2026-11-24)
      Hardware modelled: the COLOR sensor of an Intel RealSense D435
        (RGB FOV 69.4 x 42.5 deg H x V, datasheet). 1280 x 720. No depth (a real
        D435's depth Min-Z, ~28 cm at max resolution, exceeds our 0.20 m hover
        distance; Isaac's depth would be ideal and unreachable on hardware).
      Prim: /World/Franka/panda_hand/wrist_cam -- a CHILD of the hand link, so Isaac
        carries it with the hand. The prim has no body: the front camera can't see it
        (a real D435, 90 x 25 x 25 mm, would be visible).
      Mount transform (hand -> camera, ROS optical axes +X right, +Y down, +Z forward):
        translation (-0.065, 0, 0) m in the panda_hand frame = 65 mm off the gripper
        axis, at flange level, toward the robot base at heading 0. Rotation IDENTITY:
        optical axis = hand +z (the gripper's approach axis, straight down at hover),
        image right = hand +x, image down = hand +y. On real hardware this transform
        is what hand-eye calibration measures; here we set it. The native scripts
        hold the SAME constants (WRIST_MOUNT_*) and check them against what this node
        reports.
      Optics: focalLength written directly to the USD attribute (panel units, the
        3c convention-proof path), computed from the 69.4 deg HFOV and the aperture;
        vertical aperture set for square pixels. Expected fx = fy ~ 923 px.
      Near clip 0.01 m (5B gotcha; the fingertips are ~0.10 m from the lens).

    NEW TOPICS (native side reads these):
      /wrist_camera/image_raw    sensor_msgs/Image rgb8, every step (like the front cam)
      /wrist_camera/camera_info  sensor_msgs/CameraInfo, K from Isaac's
                                 get_intrinsics_matrix() (the standard ROS way to ship
                                 intrinsics), every step
      /wrist_camera/pose         geometry_msgs/PoseStamped, Isaac's get_world_pose(
                                 camera_axes="ros") of the wrist camera, every step.
                                 This is the SIM'S account of where the camera is;
                                 the native side compares it with FK x mount (the
                                 deployable account).

    COST TO WATCH: a second 2.7 MB frame per step and a second render product. The
    plant loop is plant-clocked, so a slower loop changes nothing in the motion, but
    measure it: `ros2 topic hz /joint_states` (3c: ~80-82 steps/s).

    Everything below is the 6A.3c node's docstring, unchanged.

---------------------------------------------------------------------------
Stage 6A.3c - Camera node with a PARAMETERIZED cube SIZE.
    Copy of stage6a3b_camera_node.py (unchanged there). ONE change:

    --cube-size S   cube edge length in metres, default 0.05 (was fixed at 0.08).
                    The cube still rests on the floor: center z = S/2, top face
                    at z = S. Why 5 cm (decided 2026-11-03): the Panda opens to
                    ~80 mm, so an 8 cm cube can't be grasped (ladder 6B); 5 cm
                    leaves ~15 mm per side, and ER 2's large error (along world x)
                    runs along the finger pads at heading 0.
                    The native scripts take the SAME --cube-size.

    Everything below is the 6A.3b node's docstring, unchanged.

---------------------------------------------------------------------------
Stage 6A.3b - Camera node with a PARAMETERIZED cube position.
    Forked from stage6a3_camera_node.py (6A.3). ONE change:

    --cube-xy X,Y   places the red cube at world (X, Y, 0.04). Default 0.5,0.0
                    (the 6A.3 centerline position, so a bare run reproduces 6A.3).
    Use one of the nine calibrated positions (x in {0.35,0.50,0.65},
    y in {-0.30,0,+0.30}) -- ER 2's pointing there was measured in tier 3.
    The reach script takes the SAME --cube-xy for its log-only oracle; its
    oracle pixel check flags a mismatch (see stage6a3b_er2_reach.py).

    Args are parsed with parse_known_args BEFORE SimulationApp is created, the
    pattern Isaac's standalone examples use, so any Kit args pass through.

    Everything below is the 6A.3 node's docstring, unchanged.

---------------------------------------------------------------------------
Stage 6A.3 - Camera node (whole-arm framing), forked from stage5e3_camera_node_cube.py.

6A.3 DELTA -- two changes vs. the 5E.3 node, nothing else:
    1. CAM_POSITION = (21.35, 0.0, 14.95), the whole-arm framing. This is the
       camera calib_dump.json (run calib_20260925_161456) describes. (Jim made
       this edit in his project copy; carried here.)
    2. HOLD TARGETS DURING RTX WARM-UP. The 5E.3 node wrote joint targets only in
       its main loop, so for the 60 warm-up steps the Franka had NO targets and
       folded over, then snapped back upright when the loop started (Jim's
       screencast, arm_loading.webm). Same defect class as calibration run 1's
       collapsed arm ("an articulation with no targets is not holding still").
       Fix: write the default pose as position targets before every warm-up
       world.step(), the stage6a_calib_dump.py hold_step() pattern. This also
       makes the node's startup IDENTICAL to the calibration scene (the dump
       held from step 1), removing the one known difference between them.

    Everything below this block is the 5E.3 node's original docstring.

---------------------------------------------------------------------------
Stage 5E.3 - Camera node + CUBE : the proven 5E.2 camera node, additively grown
    with a red perception target.

WHAT THIS IS
    A COPY of the proven Stage 5E.2 camera node (stage5e2_camera_node.py), with
    ONE additive change: a red 8 cm VisualCuboid on the ground ~0.5 m in front of
    the arm base -- the object OWL-ViT will be prompted to find ("red cube"), and
    the same cube the earlier RL arm could never see (the deployable-perception
    payoff). Everything else -- the JointState plant path, the camera, the RTX
    warm-up, the publish loop -- is carried VERBATIM from the proven 5E.2 node.

    Why VisualCuboid (grep-verified against installed 5.1 source):
      - VisualCuboid (isaacsim.core.api.objects.cuboid, line 28) is the PURE
        VISUAL base class -- no collision, no rigid body, no physics material.
        It cannot fall, cannot be knocked, needs no PhysicsMaterial. That is
        exactly right for a see-only perception target, and it sidesteps the 5B
        "a free object falls before it is caught" trap entirely.
      - FixedCuboid (line 157) is also static but drags in a PhysicsMaterial we
        have no use for; DynamicCuboid (line 258) adds mass and WOULD fall.
        VisualCuboid is the simplest reasonable change.
      - Constructor takes `size` (SCALAR edge length, float) and
        `color` (np.ndarray RGB in 0-1). So an 8 cm red cube is
        size=0.08, color=np.array([1.0, 0.0, 0.0]).

    Placement: position=(0.5, 0.0, 0.04). +X is "in front" of the Franka; ground
    is z=0; an 8 cm cube's CENTER sits at half-edge = 0.04, so it rests ON the
    ground rather than half-buried or floating.

WHAT THIS IS *NOT* YET
    Framing is still the deferred open item -- but now it has a CONCRETE target.
    The camera pose is unchanged from the proven 5E.2 node (the base-tight probe
    aim). Once this runs, EYEBALL the saved frame: the pass/fail test is "is the
    red cube clearly in frame and reasonably sized," NOT aesthetics. If the cube
    is out of frame or tiny, re-aim (pitch/yaw) or reposition against THIS target
    -- one reframe, judged against the requirement. No detector yet.

    A COPY of the proven Stage 5C.3 bidirectional plant node
    (stage5c3_bidirectional_node.py), with ONE additive change: the sim node now
    also carries a fixed world-frame camera and publishes its frames as raw
    sensor_msgs/Image on /camera/image_raw, once per step.

    Everything that made 5C.3 the proven plant is UNCHANGED and carried verbatim:
      - OUTPUT port: sensor_msgs/JointState on /joint_states every step (9 DOFs).
      - INPUT port : sensor_msgs/JointState on /joint_command, mapped by name.
      - passive-until-commanded; loop order; RELIABLE QoS; wall-clock stamp.
    The camera is PURELY ADDITIVE -- a new prim, a new publisher, and one extra
    read+publish at the tail of the existing loop. The JointState plant path is
    not touched, so 5C.3's proven behavior is preserved.

    This is 5E step 1: prove a RAW FRAME crosses the proven 5C seam INTACT.
    NEW PAYLOAD (Image), IDENTICAL ARCHITECTURE (same two-process / one-DDS-graph
    seam, same sim-side bundled-rclpy wrapper). No detector anywhere near it yet.

WHAT WE CONFIRMED AGAINST INSTALLED 5.1 SOURCE BEFORE WRITING THIS
    - Read path: Camera.get_rgb() reads self._custom_annotators["rgb"].get_data()
      -- the SAME 'rgb' annotator characterized in 5B -- and slices alpha for us
      (returns (H,W,3)). So 5B's characterization still describes this array
      (~229 Hz execution-bound cadence, noiseless flat regions, edge AA jitter,
      3-frame / ~13-17 ms latency). get_rgb() returns None before the renderer
      has produced a frame -> we GUARD and skip publishing on None.
    - Clipping: Camera.set_clipping_range(near, far) is a real method (camera.py).
      A CREATED camera gets the USD schema near-plane default of 1.0 m, which
      clips a close robot -> uniform grey frames (the 5B gotcha). We override to
      0.01 m up front so the robot is never clipped.
    - Constructor: Camera(prim_path, position=(3,), orientation=(4,) SCALAR-FIRST
      (w,x,y,z), resolution=(w,h), frequency/dt optional). No look-at param, so
      we build the orientation quaternion from an eye+target look-at helper.
    - Payload: sensor_msgs/Image imports and constructs on the sim side through
      the Option-1 wrapper (bundle rclpy), same as JointState in 5C.3.

CAMERA POSE (first guess -- eyeball the saved frame and adjust)
    A fixed "watch the robot work" vantage: out in front of the arm (+X), raised,
    angled down at the workspace where the arm and the eventual red cube sit.
    Position and look-at TARGET are the knobs; move the target to re-aim.

LOOP ORDER (each step) -- 1-6 UNCHANGED from 5C.3; 7 is the additive camera:
    1. spin_once            -- service ROS callbacks (may refresh latest command)
    2. apply latest command -- overwrite addressed joints' targets (by name)
    3. WRITE targets        -- set_joint_position_targets
    4. world.step           -- advance physics one tick
    5. READ all 9 DOFs      -- positions + velocities
    6. PUBLISH JointState   -- current state out on /joint_states
    7. PUBLISH Image        -- current camera frame out on /camera/image_raw (NEW)

RUN
    ./stage5e2_camera_node.sh                    # sim side (bundled rclpy)

    # Terminal 2 (native `rosjazzy`): confirm the image topic is publishing --
    ros2 topic hz /camera/image_raw
    ros2 topic info /camera/image_raw --verbose   # check QoS if no data
    # (The external stage5e2_image_subscriber pulls a frame and saves it.)
"""

# ----------------------------------------------------------------------------
# 1. LAUNCH THE APP FIRST. headless=False to watch the arm respond.
# ----------------------------------------------------------------------------
# 6A.3b: parse --cube-xy BEFORE the app launches (parse_known_args leaves any
# other args alone).
import argparse
_ap = argparse.ArgumentParser(add_help=False, allow_abbrev=False)   # 6A6: --cube is not --cube-size
_ap.add_argument("--cube", dest="cubes", action="append", metavar="COLOR:X,Y",
                 help="6A6: cube color and center world X,Y in meters; repeat per cube")
_ap.add_argument("--cube-size", dest="cube_size", type=float, default=0.05,
                 help="cube edge length in metres (6A.3c; default 0.05)")
_ap.add_argument("--wrist-light-intensity", dest="wl_intensity", type=float, default=40000.0,
                 help="6A4c v2: wrist DiskLight intensity (0 = no light prim)")
_ap.add_argument("--wrist-light-radius", dest="wl_radius", type=float, default=0.03,
                 help="6A4c v2: wrist DiskLight radius in metres")
_ARGS, _UNKNOWN = _ap.parse_known_args()
# 6A6: checked here, before the slow app launch
CUBE_COLORS = {"red": (1.0, 0.0, 0.0), "blue": (0.0, 0.0, 1.0)}     # RGB 0-1
_CUBES = {}
for _item in _ARGS.cubes or ["red:0.5,0.15", "blue:0.5,-0.15"]:
    try:
        _name, _xy = _item.split(":")
        _x, _y = (float(v) for v in _xy.split(","))
    except ValueError:
        raise SystemExit(f"[error] --cube takes color:x,y (got {_item!r})")
    _name = _name.strip().lower()
    if _name not in CUBE_COLORS or _name in _CUBES:
        raise SystemExit(f"[error] --cube {_name}: unknown color or given twice "
                         f"(colors: {sorted(CUBE_COLORS)})")
    _CUBES[_name] = (_x, _y)
if any(a.startswith("--cube-xy") for a in _UNKNOWN):
    raise SystemExit("[error] --cube-xy is now --cube color:x,y (repeat per cube)")
# Hand Kit only the args that aren't ours, so it never sees --cube.
import sys
sys.argv = [sys.argv[0]] + _UNKNOWN

from isaacsim import SimulationApp

simulation_app = SimulationApp({"headless": False})

# ----------------------------------------------------------------------------
# 1a. ENABLE THE ROS 2 BRIDGE, then one app.update() -- probe-confirmed ordering.
# ----------------------------------------------------------------------------
from isaacsim.core.utils.extensions import enable_extension

_ok = enable_extension("isaacsim.ros2.bridge")
print(f"[info] enable_extension('isaacsim.ros2.bridge') -> {_ok}")
simulation_app.update()

# ----------------------------------------------------------------------------
# 1b. POINT ISAAC SIM AT THE LOCAL ASSET PACK.
# ----------------------------------------------------------------------------
import os
import carb.settings

LOCAL_ASSET_ROOT = os.path.expanduser("~/isaacsim_assets/Assets/Isaac/5.1")

_settings = carb.settings.get_settings()
_settings.set("/persistent/isaac/asset_root/default", LOCAL_ASSET_ROOT)
print(f"[info] asset_root set to local: {LOCAL_ASSET_ROOT}")

# ----------------------------------------------------------------------------
# 2. NOW import sim/scene APIs AND rclpy + the message types (bundle rclpy).
# ----------------------------------------------------------------------------
import numpy as np

from isaacsim.core.api import World
from isaacsim.core.prims import Articulation, RigidPrim  # RigidPrim NEW (5E.3 loop)
from isaacsim.core.utils.stage import add_reference_to_stage
from isaacsim.core.api.objects.cuboid import VisualCuboid  # NEW (5E.3) -- red cube
from isaacsim.sensors.camera import Camera          # NEW (5E.2)
import isaacsim.core.utils.numpy.rotations as rot_utils  # euler_angles_to_quats

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState
from sensor_msgs.msg import Image                   # NEW (5E.2)
from geometry_msgs.msg import PoseStamped           # NEW (5E.3) -- gripper pose
from sensor_msgs.msg import CameraInfo              # NEW (6A4c) -- wrist intrinsics
from pxr import UsdLux, UsdGeom, Gf, Sdf            # NEW (6A4c v2) -- wrist light
from isaacsim.core.utils.stage import get_current_stage  # NEW (6A4c v2)

# ----------------------------------------------------------------------------
# CONFIG
# ----------------------------------------------------------------------------
PHYSICS_DT = 1.0 / 60.0

STATE_TOPIC   = "/joint_states"        # OUTPUT: sim state -> world
COMMAND_TOPIC = "/joint_command"       # INPUT:  world -> sim targets
IMAGE_TOPIC   = "/camera/image_raw"    # OUTPUT: camera frames -> world (NEW)
GRIPPER_TOPIC = "/gripper_pose"        # OUTPUT: measured hand world pose (NEW 5E.3)
NODE_NAME     = "isaac_sim_plant"

FRANKA_PRIM_PATH = "/World/Franka"
HAND_PRIM_PATH   = "/World/Franka/panda_hand"   # end-effector link (5E.3 probe)
FRANKA_USD = os.path.join(
    LOCAL_ASSET_ROOT, "Isaac/Robots/FrankaRobotics/FrankaPanda/franka.usd"
)

# --- Red cube (NEW 5E.3) ---------------------------------------------------
# The perception target. size = SCALAR edge (m); color = RGB in 0-1.
# Center at z = half-edge so the cube rests ON the ground (z=0), +X in front.
CUBE_SIZE      = _ARGS.cube_size                   # 6A.3c: from --cube-size (default 5 cm)
# 6A6: positions and colors come from --cube (_CUBES, CUBE_COLORS above)

# --- Camera (NEW 5E.2) -----------------------------------------------------
CAMERA_PRIM_PATH = "/World/workspace_cam"
CAM_RESOLUTION   = (1280, 720)         # (width, height) -- matches 5B
# AIMING VIA THE PROBE'S PROVEN PATH (5E.3 diagnostic). The aim-sweep probe
# rendered the robot cleanly using euler_angles_to_quats(0, 35, 180) applied via
# camera.set_world_pose() AFTER initialize(). The node had instead passed a
# quaternion to the Camera CONSTRUCTOR -- and went black with every quaternion we
# tried. Hypothesis: the constructor's orientation arg does not "take" (stored
# but not applied), so the camera stayed at its default aim regardless of the
# quaternion. This block mirrors the probe EXACTLY to test that: same euler
# angles, same set_world_pose() call, same fixed position the probe used.
#   If the subscriber now shows the arm base -> constructor-vs-set_world_pose was
#   the bug (a real defect + reusable lesson). If still black -> the difference
#   is elsewhere (ROS loop / scene build), and we have a narrow diagnostic.
# Exact framing is deferred; this is a "does the node aim AT ALL" test, using the
# probe's known-good pose (base-of-arm, close, pitch+35/yaw180).
CAM_POSITION = (21.35, 0.0, 14.95)        # far pull-back; whole arm + cube in frame
# CAM_POSITION = (10.3, 0.0, 7.0)          # close framing that gave the arm-wins result
CAM_QUAT_WXYZ    = (0.62576, 0.32927, 0.32927, 0.62576)  # from workspace_cam panel (W,X,Y,Z)
CAM_FOCAL_LENGTH = 181.5                  # telephoto, matches the framed shot
# CAM_EULER_DEG no longer used -- we set the panel quaternion directly, avoiding
# the euler-order (XYZ-vs-YXZ) convention gap that bit us in 5E.2.

CAM_NEAR, CAM_FAR = 0.01, 1.0e5        # override schema 1.0 m near (5B gotcha)

# --- Wrist camera (NEW 6A4c) ------------------------------------------------
WRIST_PRIM_PATH        = HAND_PRIM_PATH + "/wrist_cam"   # child of the hand link
WRIST_IMAGE_TOPIC      = "/wrist_camera/image_raw"
WRIST_INFO_TOPIC       = "/wrist_camera/camera_info"
WRIST_POSE_TOPIC       = "/wrist_camera/pose"
WRIST_RESOLUTION       = (1280, 720)                     # (width, height)
WRIST_HFOV_DEG         = 69.4                            # D435 RGB horizontal FOV
WRIST_HAPERTURE        = 20.955                          # panel units (Isaac default, = front cam)
WRIST_VAPERTURE        = WRIST_HAPERTURE * WRIST_RESOLUTION[1] / WRIST_RESOLUTION[0]  # square px
WRIST_FOCAL            = (WRIST_HAPERTURE / 2.0) / np.tan(np.radians(WRIST_HFOV_DEG) / 2.0)
# Mount transform, panda_hand frame -> camera, ROS optical axes. SAME values in the
# native scripts (WRIST_MOUNT_T / WRIST_MOUNT_Q_WXYZ there).
WRIST_MOUNT_T          = (-0.065, 0.0, 0.0)              # m
WRIST_MOUNT_Q_WXYZ     = (1.0, 0.0, 0.0, 0.0)            # identity: optical axis = hand +z
WRIST_NEAR, WRIST_FAR  = 0.01, 100.0

# --- Wrist light (NEW 6A4c v2) ----------------------------------------------
WRIST_LIGHT_PATH       = HAND_PRIM_PATH + "/wrist_light"
WRIST_LIGHT_INTENSITY  = _ARGS.wl_intensity
WRIST_LIGHT_RADIUS     = _ARGS.wl_radius
WRIST_LIGHT_T          = WRIST_MOUNT_T                  # at the camera
WRIST_LIGHT_ROT_XYZ    = (180.0, 0.0, 0.0)              # DiskLight emits along local -Z


# NOTE (5E.2 aiming fix): the first attempt used a hand-rolled eye->target
# look-at matrix -> quaternion. It produced a quaternion that aimed the camera
# into empty space (frame came back BLACK -- camera looking at nothing, distinct
# from GREY which would be clipping). Replaced with Isaac's SHIPPED converter,
# rot_utils.euler_angles_to_quats(...), which the installed camera TESTS use to
# orient cameras -- the gold-standard working pattern (grep-verified in
# .../isaacsim.sensors.camera/.../tests/test_camera_sensor.py). We orient by
# explicit, reason-about-able Euler angles (roll, pitch, yaw about x, y, z) set
# in CONFIG below, and confirm the aim by eyeballing the saved frame.


class SimPlantNode(Node):
    """The sim-side plant node: BOTH JointState ports on one node, PLUS a camera
    image publisher (5E.2).
      - publisher   on /joint_states     (output)  -- 5C.3, unchanged
      - subscription on /joint_command    (input)  -- 5C.3, unchanged
      - publisher   on /camera/image_raw  (output) -- NEW (5E.2)
    The sim loop publishes state each step, reads latest_cmd each step, and (new)
    publishes the current camera frame each step. Single-threaded via spin_once,
    so latest_cmd needs no lock."""

    def __init__(self):
        super().__init__(NODE_NAME)
        # OUTPUT port -- JointState (5C.3, unchanged).
        self.state_pub = self.create_publisher(JointState, STATE_TOPIC, 10)
        # INPUT port -- JointState (5C.3, unchanged).
        self.latest_cmd = None          # {joint_name: target_pos} or None
        self._n_received = 0
        self.create_subscription(JointState, COMMAND_TOPIC, self._on_command, 10)
        # OUTPUT port -- Image (NEW 5E.2). Depth 1: only the freshest frame
        # matters for step-1 first light; a raw 720p frame is ~2.7 MB, so we do
        # not want a deep queue buffering stale frames.
        self.image_pub = self.create_publisher(Image, IMAGE_TOPIC, 1)
        self._n_frames = 0
        # OUTPUT port -- gripper (panda_hand) world pose (NEW 5E.3). Measured FK
        # from the sim, so the external controller can compute gripper-to-cube
        # distance without needing Isaac. Depth 1: freshest pose only.
        self.gripper_pub = self.create_publisher(PoseStamped, GRIPPER_TOPIC, 1)
        self._n_poses = 0
        # OUTPUT ports -- wrist camera (NEW 6A4c): image, intrinsics, Isaac's pose.
        self.wrist_image_pub = self.create_publisher(Image, WRIST_IMAGE_TOPIC, 1)
        self.wrist_info_pub = self.create_publisher(CameraInfo, WRIST_INFO_TOPIC, 1)
        self.wrist_pose_pub = self.create_publisher(PoseStamped, WRIST_POSE_TOPIC, 1)
        self._n_wrist = 0
        self.get_logger().info(
            f"plant node up: publishing {STATE_TOPIC} + {IMAGE_TOPIC} + "
            f"{GRIPPER_TOPIC}, subscribing {COMMAND_TOPIC}"
        )

    def _on_command(self, msg: JointState):
        if len(msg.name) != len(msg.position):
            self.get_logger().warn(
                f"ignoring command: {len(msg.name)} names vs "
                f"{len(msg.position)} positions"
            )
            return
        self.latest_cmd = dict(zip(msg.name, msg.position))
        self._n_received += 1
        if self._n_received == 1:
            self.get_logger().info(f"FIRST command received: {self.latest_cmd}")

    def publish_state(self, dof_names, pos, vel):
        msg = JointState()
        msg.header.stamp = self.get_clock().now().to_msg()   # WALL-CLOCK stamp
        msg.name = dof_names
        msg.position = [float(x) for x in pos]
        msg.velocity = [float(x) for x in vel]
        # effort left empty (position control); add via get_measured_joint_efforts
        # -- NOT get_applied_ (reads 0) -- if a later stage wants it.
        self.state_pub.publish(msg)

    def publish_image(self, rgb):
        """Publish an (H,W,3) uint8 RGB array as raw sensor_msgs/Image (rgb8).
        Caller MUST pass a non-None, correctly shaped array -- the None-guard
        lives in the loop so we never construct a message from an empty frame."""
        h, w = rgb.shape[0], rgb.shape[1]
        msg = Image()
        msg.header.stamp = self.get_clock().now().to_msg()   # WALL-CLOCK stamp
        msg.header.frame_id = "workspace_cam"
        msg.height = int(h)
        msg.width = int(w)
        msg.encoding = "rgb8"
        msg.is_bigendian = 0
        msg.step = int(w * 3)                                # bytes per row
        # Contiguous uint8 buffer, exactly w*h*3 bytes, row-major -- bit-for-bit
        # what OWL-ViT will later see (raw, no encode/decode).
        msg.data = np.ascontiguousarray(rgb, dtype=np.uint8).tobytes()
        self.image_pub.publish(msg)
        self._n_frames += 1
        if self._n_frames == 1:
            self.get_logger().info(
                f"FIRST frame published: {w}x{h} rgb8, step={msg.step}, "
                f"{len(msg.data)} bytes"
            )

    def publish_gripper_pose(self, pos, quat_wxyz):
        """Publish panda_hand world pose (measured FK) as PoseStamped (NEW 5E.3).
        pos: (3,) xyz metres. quat_wxyz: (4,) scalar-first (w,x,y,z) from Isaac.
        PoseStamped.orientation is (x,y,z,w) order, so we re-order on the way out."""
        msg = PoseStamped()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = "world"
        msg.pose.position.x = float(pos[0])
        msg.pose.position.y = float(pos[1])
        msg.pose.position.z = float(pos[2])
        # Isaac quats are (w,x,y,z); ROS geometry_msgs wants (x,y,z,w).
        msg.pose.orientation.w = float(quat_wxyz[0])
        msg.pose.orientation.x = float(quat_wxyz[1])
        msg.pose.orientation.y = float(quat_wxyz[2])
        msg.pose.orientation.z = float(quat_wxyz[3])
        self.gripper_pub.publish(msg)
        self._n_poses += 1
        if self._n_poses == 1:
            self.get_logger().info(
                f"FIRST gripper pose published: xyz "
                f"({pos[0]:.4f}, {pos[1]:.4f}, {pos[2]:.4f})"
            )

    # --- NEW 6A4c: wrist camera publishers ------------------------------
    def publish_wrist(self, rgb, K, pos, quat_wxyz):
        """Publish the wrist frame (rgb8), its CameraInfo (K from Isaac) and Isaac's
        world pose of the camera (ROS optical axes; quat in (w,x,y,z) from Isaac,
        re-ordered to ROS (x,y,z,w)). All three share one stamp."""
        stamp = self.get_clock().now().to_msg()
        h, w = rgb.shape[0], rgb.shape[1]
        img = Image()
        img.header.stamp = stamp
        img.header.frame_id = "wrist_cam"
        img.height, img.width = int(h), int(w)
        img.encoding = "rgb8"
        img.is_bigendian = 0
        img.step = int(w * 3)
        img.data = np.ascontiguousarray(rgb, dtype=np.uint8).tobytes()
        self.wrist_image_pub.publish(img)

        info = CameraInfo()
        info.header.stamp = stamp
        info.header.frame_id = "wrist_cam"
        info.height, info.width = int(h), int(w)
        info.distortion_model = "plumb_bob"
        info.d = [0.0] * 5                      # pinhole in sim (ledger: not on hardware)
        Kf = [float(v) for v in np.asarray(K, dtype=float).reshape(-1)]
        info.k = Kf
        info.r = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
        info.p = [Kf[0], Kf[1], Kf[2], 0.0, Kf[3], Kf[4], Kf[5], 0.0, Kf[6], Kf[7], Kf[8], 0.0]
        self.wrist_info_pub.publish(info)

        ps = PoseStamped()
        ps.header.stamp = stamp
        ps.header.frame_id = "world"
        ps.pose.position.x, ps.pose.position.y, ps.pose.position.z = (float(v) for v in pos[:3])
        ps.pose.orientation.w = float(quat_wxyz[0])
        ps.pose.orientation.x = float(quat_wxyz[1])
        ps.pose.orientation.y = float(quat_wxyz[2])
        ps.pose.orientation.z = float(quat_wxyz[3])
        self.wrist_pose_pub.publish(ps)

        self._n_wrist += 1
        if self._n_wrist == 1:
            self.get_logger().info(
                f"FIRST wrist frame published: {w}x{h}, fx {Kf[0]:.3f} fy {Kf[4]:.3f}, "
                f"cam xyz ({pos[0]:.4f}, {pos[1]:.4f}, {pos[2]:.4f})")


def main():
    # ------------------------------------------------------------------
    # FAST-FAIL GUARD.
    # ------------------------------------------------------------------
    if not os.path.isfile(FRANKA_USD):
        raise FileNotFoundError(
            f"Franka USD not found at:\n  {FRANKA_USD}\n"
            f"Check LOCAL_ASSET_ROOT and the path under it."
        )
    print(f"[info] Franka USD found: {FRANKA_USD}")

    # ------------------------------------------------------------------
    # 3. BUILD THE WORLD. (5C.3, unchanged.)
    # ------------------------------------------------------------------
    world = World(physics_dt=PHYSICS_DT, rendering_dt=PHYSICS_DT, stage_units_in_meters=1.0)
    world.scene.add_default_ground_plane()
    add_reference_to_stage(usd_path=FRANKA_USD, prim_path=FRANKA_PRIM_PATH)
    franka = Articulation(prim_paths_expr=FRANKA_PRIM_PATH, name="franka")
    world.scene.add(franka)

    # --- Red cube (NEW 5E.3). PURELY ADDITIVE -- a pure-visual prim, added
    #     before reset() alongside the Franka. No collision / no rigid body, so
    #     it neither perturbs physics nor the articulation handle init below.
    #     This is the object OWL-ViT will look for.
    #     6A6: one per --cube argument, prims /World/<color>_cube.
    for name, (x, y) in _CUBES.items():
        pos = (x, y, CUBE_SIZE / 2.0)
        world.scene.add(VisualCuboid(
            prim_path=f"/World/{name}_cube",
            name=f"{name}_cube",
            position=np.array(pos, dtype=np.float32),
            size=CUBE_SIZE,
            color=np.array(CUBE_COLORS[name], dtype=np.float32),
        ))
        print(f"[info] {name} cube at {pos} size {CUBE_SIZE} m color(rgb) {CUBE_COLORS[name]}")

    # --- Gripper pose handle (NEW 5E.3). RigidPrim view on panda_hand -- the
    #     grep-verified per-link pose handle (Articulation.get_world_poses gives
    #     the BASE, not the hand). Read via get_world_poses() -> (1,3),(1,4).
    #     Scene-added so its physics handle is valid after reset().
    hand = RigidPrim(prim_paths_expr=HAND_PRIM_PATH, name="panda_hand_view")
    world.scene.add(hand)

    world.reset()

    # ------------------------------------------------------------------
    # 3a. CAMERA (NEW 5E.2). Create fixed world-frame camera, aim via look-at,
    #     override the near-plane (5B grey-frame gotcha), then initialize so its
    #     'rgb' annotator is attached (that is what get_rgb() reads).
    # ------------------------------------------------------------------
    # MIRROR THE PROBE'S PROVEN AIMING PATH. Construct the camera (orientation
    # here is a placeholder -- identity), initialize (attaches rgb annotator),
    # set clipping/focal, THEN aim via set_world_pose() -- the exact call the
    # aim-sweep probe used to render the robot. This is the one change under test
    # (constructor orientation -> set_world_pose orientation).
    cam_quat = np.array(CAM_QUAT_WXYZ, dtype=np.float32)

    camera = Camera(
        prim_path=CAMERA_PRIM_PATH,
        position=np.array(CAM_POSITION, dtype=np.float32),
        orientation=np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32),  # placeholder
        resolution=CAM_RESOLUTION,
    )
    camera.initialize()                          # attaches the 'rgb' annotator
    camera.set_clipping_range(CAM_NEAR, CAM_FAR) # 0.01 m near -> no robot clip
    # FOCAL LENGTH: write the USD prim attribute DIRECTLY, in PANEL units (what
    # the Property panel's "Focal Length" field shows). This deliberately does
    # NOT use camera.set_focal_length() -- that setter multiplies by 10
    # (USD_CAMERA_TENTHS_TO_STAGE_UNIT, grep-verified) AND had an ordering/reset
    # interaction that left the prim at its 50.0 default. Writing focalLength
    # directly is convention-proof: it sets exactly the attribute the panel reads,
    # in the panel's own units, so CAM_FOCAL_LENGTH=181.5 -> panel shows 181.5.
    camera.prim.GetAttribute("focalLength").Set(float(CAM_FOCAL_LENGTH))

    # The Orient quaternion was harvested from the GUI panel = USD-prim space
    # (+Y up, -Z forward). set_world_pose defaults to camera_axes="world"
    # (+Z up, +X forward), which would RE-INTERPRET the quaternion in the wrong
    # frame (the component-shuffle we saw). Pass camera_axes="usd" so Isaac
    # applies the panel quaternion in the frame it actually came from.
    # (grep-verified: "usd" is an accepted camera_axes value, camera.py ~line 556.)
    camera.set_world_pose(
        position=np.array(CAM_POSITION, dtype=np.float32),
        orientation=cam_quat.astype(np.float32),
        camera_axes="usd",
    )

    print(f"[info] camera at {CAM_POSITION} "
          f"quat(wxyz) {cam_quat.tolist()} focal {CAM_FOCAL_LENGTH} "
          f"res {CAM_RESOLUTION} near/far {CAM_NEAR}/{CAM_FAR}")
    print("[info] orientation applied via set_world_pose() (probe-mirrored path)")

    # ------------------------------------------------------------------
    # 3a'. WRIST CAMERA (NEW 6A4c). Same pattern as the front camera: construct,
    #      initialize (attaches the rgb annotator), clip, write the USD optics
    #      attributes directly, THEN pose it -- here a LOCAL pose relative to its
    #      parent, panda_hand, in ROS optical axes (the axes the native side uses).
    # ------------------------------------------------------------------
    wrist_cam = Camera(prim_path=WRIST_PRIM_PATH, resolution=WRIST_RESOLUTION)
    wrist_cam.initialize()
    wrist_cam.set_clipping_range(WRIST_NEAR, WRIST_FAR)
    wrist_cam.prim.GetAttribute("horizontalAperture").Set(float(WRIST_HAPERTURE))
    wrist_cam.prim.GetAttribute("verticalAperture").Set(float(WRIST_VAPERTURE))
    wrist_cam.prim.GetAttribute("focalLength").Set(float(WRIST_FOCAL))
    wrist_cam.set_local_pose(translation=np.array(WRIST_MOUNT_T, dtype=np.float32),
                             orientation=np.array(WRIST_MOUNT_Q_WXYZ, dtype=np.float32),
                             camera_axes="ros")
    K_wrist = np.asarray(wrist_cam.get_intrinsics_matrix(), dtype=float)
    lt, lq = wrist_cam.get_local_pose(camera_axes="ros")
    print(f"[info] wrist camera {WRIST_PRIM_PATH}: focal {WRIST_FOCAL:.4f} (panel), "
          f"aperture {WRIST_HAPERTURE:.3f} x {WRIST_VAPERTURE:.4f}, res {WRIST_RESOLUTION}")
    print(f"[info] wrist K fx {K_wrist[0, 0]:.3f} fy {K_wrist[1, 1]:.3f} "
          f"cx {K_wrist[0, 2]:.1f} cy {K_wrist[1, 2]:.1f}  (expected fx ~923)")
    print(f"[info] wrist local pose (ros axes) t {np.round(np.asarray(lt), 4).tolist()} "
          f"q(wxyz) {np.round(np.asarray(lq), 4).tolist()}  (expected {WRIST_MOUNT_T}, "
          f"{WRIST_MOUNT_Q_WXYZ})")

    # ------------------------------------------------------------------
    # 3a''. WRIST LIGHT (NEW 6A4c v2). A DiskLight child of the hand, at the camera,
    #       emitting along the camera's optical axis. Created before the RTX warm-up
    #       so lighting converges with it in the scene.
    # ------------------------------------------------------------------
    if WRIST_LIGHT_INTENSITY > 0:
        stage = get_current_stage()
        light = UsdLux.DiskLight.Define(stage, WRIST_LIGHT_PATH)
        light.CreateIntensityAttr(float(WRIST_LIGHT_INTENSITY))
        light.CreateRadiusAttr(float(WRIST_LIGHT_RADIUS))
        light.GetPrim().CreateAttribute("visibleInPrimaryRay", Sdf.ValueTypeNames.Bool).Set(False)
        xf = UsdGeom.Xformable(light.GetPrim())
        xf.AddTranslateOp().Set(Gf.Vec3d(*WRIST_LIGHT_T))
        xf.AddRotateXYZOp().Set(Gf.Vec3f(*WRIST_LIGHT_ROT_XYZ))
        print(f"[info] wrist light {WRIST_LIGHT_PATH}: DiskLight intensity "
              f"{WRIST_LIGHT_INTENSITY:g}, radius {WRIST_LIGHT_RADIUS:g} m, at {WRIST_LIGHT_T}, "
              f"rotXYZ {WRIST_LIGHT_ROT_XYZ}")
    else:
        print("[info] wrist light OFF (--wrist-light-intensity 0): scene = v1 node")

    # ------------------------------------------------------------------
    # 3b. ROS 2 NODE (both JointState ports + image publisher).
    # ------------------------------------------------------------------
    rclpy.init()
    node = SimPlantNode()

    world.reset()  # known starting pose

    # ------------------------------------------------------------------
    # DOF bookkeeping: ordered names for publishing, name->index for commands.
    # (5C.3, unchanged.)
    # ------------------------------------------------------------------
    dof_names = list(franka.dof_names)
    name_to_idx = {n: i for i, n in enumerate(dof_names)}
    print(f"[info] {len(dof_names)} DOFs: {dof_names}")

    # Start from (and hold) the default pose until commanded.
    default_pos = np.array(franka.get_joint_positions(), dtype=np.float32).reshape(-1)
    target_pos = default_pos.copy()

    unknown_warned = set()
    frame_warned = False   # so the "no frame yet" note prints at most once

    # ------------------------------------------------------------------
    # RENDER WARM-UP (5E.3 fix). RTX lighting (the ground plane's SphereLight)
    # takes several frames to CONVERGE -- the ray-traced illumination accumulates.
    # get_rgb() renders through the camera's RTX render product, which sees ONLY
    # real stage lights (NOT the viewport's implicit headlight -- that headlight
    # is why the GUI view looks lit while early published frames are dark). If we
    # publish on the first loop iterations, the scene is still dark (only the
    # arm's EMISSIVE base strips show, since they need no illumination). The
    # aim-sweep probe avoided this by stepping ~8 frames before grabbing; that
    # settle was dropped when the camera merged into this node. Restore it here:
    # step the renderer until lighting converges, THEN start publishing.
    # 6A.3: HOLD the default pose during warm-up (see docstring, change 2).
    # Without this the arm has no position targets for these 60 steps and
    # visibly folds over before the main loop's first target write recovers it.
    print("[info] warming up RTX renderer (letting lighting converge), "
          "holding default pose...")
    for _ in range(60):
        franka.set_joint_position_targets(target_pos.reshape(1, -1))
        world.step(render=True)
    print("[info] renderer warm; starting publish loop.")

    print("[info] plant passive -- holding default pose until commanded.")
    print("[info] close the window (or Ctrl+C) to stop.")

    # ------------------------------------------------------------------
    # 4. THE BIDIRECTIONAL LOOP. Steps 1-6 UNCHANGED from 5C.3; step 7 (camera
    #    publish) is the additive 5E.2 change.
    # ------------------------------------------------------------------
    while simulation_app.is_running():
        # 1. SERVICE ROS callbacks (may refresh node.latest_cmd).
        rclpy.spin_once(node, timeout_sec=0.0)

        # 2. APPLY latest command (by name) onto the target vector.
        if node.latest_cmd is not None:
            for jname, jpos in node.latest_cmd.items():
                idx = name_to_idx.get(jname)
                if idx is None:
                    if jname not in unknown_warned:
                        print(f"[warn] command names unknown joint '{jname}' -- ignoring")
                        unknown_warned.add(jname)
                    continue
                target_pos[idx] = float(jpos)

        # 3. WRITE targets.
        franka.set_joint_position_targets(target_pos.reshape(1, -1))

        # 4. STEP the sim one physics tick.
        world.step(render=True)

        # 5. READ all 9 DOFs AFTER the step (state reflects the tick just taken).
        pos = np.asarray(franka.get_joint_positions()).reshape(-1)
        vel = np.asarray(franka.get_joint_velocities()).reshape(-1)

        # 6. PUBLISH JointState out. (5C.3, unchanged.)
        node.publish_state(dof_names, pos, vel)

        # 7. PUBLISH the current camera frame out (NEW 5E.2). get_rgb() returns
        #    None until the renderer has produced a frame -> GUARD and skip.
        rgb = camera.get_rgb()
        if rgb is None:
            if not frame_warned:
                print("[info] camera warming up -- no frame yet, skipping publish.")
                frame_warned = True
        else:
            node.publish_image(rgb)

        # 8. PUBLISH gripper (panda_hand) world pose out (NEW 5E.3). Measured FK
        #    so the external controller computes gripper-to-cube distance without
        #    Isaac. RigidPrim.get_world_poses() -> (1,3),(1,4); take row 0.
        hpos, hquat = hand.get_world_poses()
        hpos = np.asarray(hpos, dtype=np.float32).reshape(-1)[:3]
        hquat = np.asarray(hquat, dtype=np.float32).reshape(-1)[:4]
        node.publish_gripper_pose(hpos, hquat)

        # 9. PUBLISH the wrist camera (NEW 6A4c): frame + CameraInfo + Isaac's pose
        #    of the camera. Same None-guard as the front camera.
        wrgb = wrist_cam.get_rgb()
        if wrgb is not None:
            wpos, wquat = wrist_cam.get_world_pose(camera_axes="ros")
            node.publish_wrist(wrgb, K_wrist, np.asarray(wpos).reshape(-1),
                               np.asarray(wquat).reshape(-1))

    # ------------------------------------------------------------------
    # 5. CLEAN SHUTDOWN.
    # ------------------------------------------------------------------
    print("[info] shutting down ROS 2 node.")
    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    main()
    simulation_app.close()
