"""
stage6a4d_joint_gate_calc.py -- Stage 6A4d build step 2: OFFLINE joint-gate calculation.
Toolbox only: no Isaac, no ROS, no network, no ER 2.

WHY: the align_to_point correction move gets two independent interlocks (design record,
decision 3): a 40 mm plausibility CAP on the computed offset (catches a perception error)
and a JOINT-CHANGE GATE on the IK answer (catches an IK surprise, e.g. a jump to a different
arm configuration). A gate must sit just outside MEASURED normal behaviour: too tight =
nuisance trips, too loose = no protection. This script measures normal behaviour.

WHAT: for each of the 9 grid cubes (op.GRID_X x op.GRID_Y), the hover pose is solved exactly
as the reach does (op.solve, seed READY, face-aligned heading nearest READY's). Then
horizontal corrections at hover height: radii 5-40 mm (inside the cap) plus 50 and 60 mm
(beyond it, to show the trend), in 16 directions. Each correction is solved two ways:
  DIRECT        op.solve(target, seed = hover q): what the real tool will do.
  CONTINUATION  walk out along the same direction in 1 mm steps, each solve seeded from
                the previous one. This follows the arm's own smooth family of solutions,
                so it cannot flip configuration. EE analog: ramping a setpoint slowly and
                watching for a discontinuity.
  FLIP = DIRECT and CONTINUATION disagree by more than FLIP_RAD on any joint. A flip in this
  table would mean the direct solve can land on a different configuration in normal use.
For every DIRECT answer: |dq| per joint from the hover q, op's IK gates, and the move itself
(min-jerk, FIXED duration CORR_T_S, sampled at op.STREAM_HZ): peak joint speed, how far the TCP
strays from the straight horizontal line (joint interpolation makes a slightly curved path),
lowest TCP height, and TCP clearance from the cube box (op.cube_box_distance).

GATE PROPOSAL: worst |dq| over every in-cap correction (r <= CAP_MM) on the grid, per joint
and overall, times GATE_MARGIN. Printed as a proposal; Jim decides.

Imports stage6a3c_offline_predict_v2.py UNCHANGED (same solve, gates, heading, READY, sizes).

Output: runs/jointgate_<ts>_cube50mm/
  corrections.csv  one row per grid point x radius x direction
  by_point.csv     per grid point: hover joints, worst |dq| per joint at r <= cap, flips, path
  summary.json     settings, per-joint worst, gate proposal, flips, failures
  jointgate.png    worst |dq| vs radius (linearity), per-joint worst at the cap
CSV 4 dp (op.write_csv).

RUN:  ./stage6a4d_joint_gate_calc.sh            (cube 5 cm)
"""

import argparse
import json
import math
import os
from datetime import datetime

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import roboticstoolbox as rtb
from spatialmath import SE3

import stage6a3c_offline_predict_v2 as op     # same directory, unchanged

CAP_MM = 40.0                   # plausibility cap (design record, decision 3)
RADII_MM = (5, 10, 20, 30, 40, 50, 60)     # 50, 60: beyond the cap, trend only
N_DIRS = 16                     # every 22.5 deg
CONT_STEP_MM = 1.0              # continuation step (every radius is a whole number of steps)
FLIP_RAD = 0.05                 # direct vs continuation disagreement that counts as a flip
CORR_T_S = 2.0                  # fixed correction-move duration (decision 4)
GATE_MARGIN = 1.5               # proposal: gate = margin x worst measured in-cap |dq|


def correction_path(panda, q_a, q_b, p_a, p_b, cx, cy):
    """Min-jerk joint move over a FIXED time; how the TCP path behaves."""
    n = int(round(CORR_T_S * op.STREAM_HZ))
    s = op.min_jerk(np.arange(n + 1) / n)
    Q = q_a + np.outer(s, q_b - q_a)
    P = np.array([panda.fkine(q).t for q in Q])
    line = p_b[:2] - p_a[:2]
    L = float(np.linalg.norm(line))
    if L > 0:
        u = line / L
        rel = P[:, :2] - p_a[:2]
        lateral = np.abs(rel[:, 0] * u[1] - rel[:, 1] * u[0])    # distance off the line
    else:
        lateral = np.linalg.norm(P[:, :2] - p_a[:2], axis=1)
    return dict(peak_v=float(np.max(1.875 * np.abs(q_b - q_a) / CORR_T_S)),
                lateral_mm=1000 * float(lateral.max()),
                dz_mm=1000 * float(np.max(np.abs(P[:, 2] - p_a[2]))),
                tcp_min_z=float(P[:, 2].min()),
                cube_clear=float(min(op.cube_box_distance(p, cx, cy) for p in P)))


def main():
    ap = argparse.ArgumentParser(description="6A4d offline joint-gate calculation")
    ap.add_argument("--cube-size", dest="cube_size", type=float, default=0.05)
    args = ap.parse_args()
    op.configure(args.cube_size)
    panda = rtb.models.Panda()
    psi_ready = op.heading_deg(panda.fkine(op.READY_Q).R)
    psi = min((0.0, 90.0, 180.0, -90.0), key=lambda c: abs(op.wrap180(c - psi_ready)))
    R = op.fingers_down_R(psi)
    z = op.CUBE_TOP_Z + op.HOVER_M
    print(f"roboticstoolbox {rtb.__version__}, numpy {np.__version__}, cube {op.CUBE_SIZE * 1000:g} mm, "
          f"hover TCP z {z:.4f} m, heading {psi:+.0f} deg")
    print(f"radii {RADII_MM} mm x {N_DIRS} directions; cap {CAP_MM:g} mm; correction move "
          f"{CORR_T_S:g} s fixed; flip threshold {FLIP_RAD} rad")

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = os.path.join("runs", f"jointgate_{ts}_cube{op.CUBE_SIZE * 1000:.0f}mm")
    os.makedirs(run_dir, exist_ok=True)

    angles = np.arange(N_DIRS) * 360.0 / N_DIRS
    rows, by_point, failures, flips = [], [], [], []
    for cy in op.GRID_Y:
        for cx in op.GRID_X:
            hov = op.solve(panda, SE3.Rt(R, [cx, cy, z]), op.READY_Q)
            if not hov["ik_ok"]:
                failures.append(dict(cx=cx, cy=cy, what="hover", gates=hov["gates"]))
                print(f"  ({cx:.2f},{cy:+.2f}) HOVER IK FAILED {hov['gates']} -- skipped")
                continue
            qh, ph = hov["q"], hov["tcp"]
            worst_j = np.zeros(7)
            path_worst = dict(peak_v=0.0, lateral_mm=0.0, dz_mm=0.0, tcp_min_z=np.inf,
                              cube_clear=np.inf)
            n_flip = 0
            for a in angles:
                d = np.array([math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0])
                # continuation: 2 mm steps out to the largest radius, seeded from the last
                q_c, cont = qh.copy(), {}
                n_steps = int(round(max(RADII_MM) / CONT_STEP_MM))
                for k in range(1, n_steps + 1):
                    r_mm = k * CONT_STEP_MM
                    s = op.solve(panda, SE3.Rt(R, ph + d * r_mm / 1000), q_c)
                    q_c = s["q"]
                    cont[int(round(r_mm))] = q_c.copy()
                for r_mm in RADII_MM:
                    tgt = ph + d * r_mm / 1000
                    s = op.solve(panda, SE3.Rt(R, tgt), qh)               # DIRECT
                    dq = s["q"] - qh
                    q_cont = cont[int(r_mm)]
                    flip_d = float(np.max(np.abs(s["q"] - q_cont)))
                    flip = flip_d > FLIP_RAD
                    pth = correction_path(panda, qh, s["q"], ph, s["tcp"], cx, cy)
                    if not s["ik_ok"]:
                        failures.append(dict(cx=cx, cy=cy, r_mm=r_mm, dir_deg=float(a),
                                             gates=s["gates"]))
                    if flip:
                        flips.append(dict(cx=cx, cy=cy, r_mm=r_mm, dir_deg=float(a),
                                          max_diff_rad=flip_d))
                    if r_mm <= CAP_MM:
                        worst_j = np.maximum(worst_j, np.abs(dq))
                        n_flip += flip
                        for k_ in ("peak_v", "lateral_mm", "dz_mm"):
                            path_worst[k_] = max(path_worst[k_], pth[k_])
                        for k_ in ("tcp_min_z", "cube_clear"):
                            path_worst[k_] = min(path_worst[k_], pth[k_])
                    rows.append([cx, cy, r_mm, float(a), s["ik_ok"], s["pos_mm"], s["tilt_deg"],
                                 s["heading_err_deg"], s["min_margin"], s["limiting_joint"],
                                 float(np.max(np.abs(dq))), int(np.argmax(np.abs(dq))) + 1,
                                 *[float(v) for v in dq], flip_d, flip, pth["peak_v"],
                                 pth["lateral_mm"], pth["dz_mm"], pth["tcp_min_z"],
                                 pth["cube_clear"]])
            by_point.append(dict(cx=cx, cy=cy, q_hover=qh, worst_j=worst_j,
                                 worst=float(worst_j.max()), worst_joint=int(np.argmax(worst_j)) + 1,
                                 hover_margin=hov["min_margin"], hover_limit_joint=hov["limiting_joint"],
                                 n_flip=n_flip, **path_worst))
            print(f"  ({cx:.2f},{cy:+.2f})  worst |dq| at r<={CAP_MM:g} mm: "
                  f"{worst_j.max():.4f} rad (j{np.argmax(worst_j) + 1})  flips {n_flip}  "
                  f"path: lateral {path_worst['lateral_mm']:.4f} mm, dz {path_worst['dz_mm']:.4f} mm, "
                  f"cube clear {path_worst['cube_clear']:.4f} m, peak v {path_worst['peak_v']:.4f} rad/s")

    jcols = [f"dq{k}_rad" for k in range(1, 8)]
    op.write_csv(os.path.join(run_dir, "corrections.csv"),
                 ["cube_x", "cube_y", "r_mm", "dir_deg", "ik_ok", "tcp_err_mm", "tilt_deg",
                  "heading_err_deg", "min_limit_margin_rad", "limiting_joint", "max_abs_dq_rad",
                  "max_dq_joint"] + jcols + ["direct_vs_cont_rad", "flip", "peak_v_rad_s",
                  "path_lateral_mm", "path_dz_mm", "tcp_min_z_m", "tcp_cube_clear_m"], rows)
    op.write_csv(os.path.join(run_dir, "by_point.csv"),
                 ["cube_x", "cube_y", "hover_min_margin_rad", "hover_limiting_joint",
                  "worst_abs_dq_rad", "worst_joint"] + [f"worst_dq{k}_rad" for k in range(1, 8)]
                 + ["n_flip", "peak_v_rad_s", "path_lateral_mm", "path_dz_mm", "tcp_min_z_m",
                    "tcp_cube_clear_m"] + [f"hover_q{k}_rad" for k in range(1, 8)],
                 [[b["cx"], b["cy"], b["hover_margin"], b["hover_limit_joint"], b["worst"],
                   b["worst_joint"], *b["worst_j"], b["n_flip"], b["peak_v"], b["lateral_mm"],
                   b["dz_mm"], b["tcp_min_z"], b["cube_clear"], *b["q_hover"]] for b in by_point])

    # ---- gate proposal ----------------------------------------------------------
    A = np.array([r[12:19] for r in rows], dtype=float)
    radius = np.array([r[2] for r in rows], dtype=float)
    inc = radius <= CAP_MM
    worst_j = np.abs(A[inc]).max(axis=0)
    worst = float(worst_j.max())
    trend = {int(r): float(np.abs(A[radius == r]).max()) for r in RADII_MM}
    gate_overall = GATE_MARGIN * worst
    gate_j = GATE_MARGIN * worst_j
    print(f"\nworst |dq| by radius (all grid points, all directions):")
    for r in RADII_MM:
        tag = "" if r <= CAP_MM else "   (beyond cap)"
        print(f"  {r:>3d} mm  {trend[r]:.4f} rad   ({trend[r] / r * 1000:.4f} mrad/mm){tag}")
    print(f"\nin-cap worst per joint (rad): " + " ".join(f"j{k + 1} {v:.4f}" for k, v in enumerate(worst_j)))
    print(f"flips (direct != continuation by > {FLIP_RAD} rad): {len(flips)} "
          f"(in-cap {sum(f['r_mm'] <= CAP_MM for f in flips)})")
    print(f"IK gate failures: {len(failures)}")
    print(f"\nPROPOSAL: joint-change gate = {GATE_MARGIN:g} x {worst:.4f} = {gate_overall:.4f} rad "
          f"on the largest |dq| of any joint")
    print(f"          (op.SEED_JUMP_MAX, the existing loose gate, is {op.SEED_JUMP_MAX:g} rad)")

    summary = dict(script=os.path.basename(__file__), created=datetime.now().isoformat(timespec="seconds"),
                   rtb=rtb.__version__, numpy=np.__version__, cube_size_m=op.CUBE_SIZE,
                   hover_z_m=z, heading_deg=psi, radii_mm=list(RADII_MM), n_dirs=N_DIRS,
                   cap_mm=CAP_MM, cont_step_mm=CONT_STEP_MM, flip_rad=FLIP_RAD,
                   corr_move_T_s=CORR_T_S, stream_hz=op.STREAM_HZ, gate_margin=GATE_MARGIN,
                   worst_abs_dq_by_radius_rad=trend, in_cap_worst_per_joint_rad=worst_j.tolist(),
                   in_cap_worst_rad=worst, proposed_gate_overall_rad=gate_overall,
                   proposed_gate_per_joint_rad=gate_j.tolist(), flips=flips, failures=failures,
                   n_corrections=len(rows))
    with open(os.path.join(run_dir, "summary.json"), "w") as fh:
        json.dump(summary, fh, indent=2, default=str)

    # ---- plot -------------------------------------------------------------------
    fig, axs = plt.subplots(1, 2, figsize=(14, 5.5))
    ax = axs[0]
    for b in by_point:
        sel = [r for r in rows if r[0] == b["cx"] and r[1] == b["cy"]]
        rr = sorted(set(r[2] for r in sel))
        ax.plot(rr, [max(r[10] for r in sel if r[2] == x) for x in rr], "-o", ms=3,
                label=f"({b['cx']:.2f},{b['cy']:+.2f})")
    ax.axvline(CAP_MM, color="0.4", ls="--", lw=1)
    ax.axhline(gate_overall, color="tab:red", ls=":", lw=1.5)
    ax.text(CAP_MM + 0.5, gate_overall, f" proposed gate {gate_overall:.3f} rad", color="tab:red",
            va="bottom", fontsize=8)
    ax.set_xlabel("correction distance (mm)")
    ax.set_ylabel("largest |joint change| (rad), worst direction")
    ax.set_title(f"(a) joint change vs correction distance, per grid cube\n"
                 f"dashed = {CAP_MM:g} mm cap; beyond it = trend only", fontsize=10)
    ax.legend(fontsize=7, ncol=3)
    ax.grid(True, alpha=0.3)
    ax = axs[1]
    xx = np.arange(7)
    ax.bar(xx, worst_j, color="tab:blue", label=f"worst measured, r <= {CAP_MM:g} mm")
    ax.plot(xx, gate_j, "_", color="tab:red", ms=30, mew=2, label=f"{GATE_MARGIN:g} x worst (per joint)")
    ax.set_xticks(xx)
    ax.set_xticklabels([f"j{k}" for k in range(1, 8)])
    ax.set_ylabel("rad")
    ax.set_title("(b) worst in-cap joint change per joint, all 9 grid cubes", fontsize=10)
    ax.legend(fontsize=8)
    ax.grid(True, axis="y", alpha=0.3)
    fig.suptitle(f"6A4d joint-gate calculation: {op.CUBE_SIZE * 100:g} cm cube, hover TCP z {z:.2f} m, "
                 f"heading {psi:+.0f} deg, {N_DIRS} directions", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(os.path.join(run_dir, "jointgate.png"), dpi=110)
    print(f"\nwrote {run_dir}/: corrections.csv by_point.csv summary.json jointgate.png")


if __name__ == "__main__":
    main()
