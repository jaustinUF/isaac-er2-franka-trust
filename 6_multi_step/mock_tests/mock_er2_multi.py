#!/usr/bin/env python3
"""mock_er2_multi.py -- 6A6 MOCK for stage6a6_multi_step.py (two cubes). No Isaac, no ROS, no API.

Copy-don't-modify: imports mock_er2_point.py and, through it, mock_er2_align.py, both unchanged.

WHAT IS NEW (HARNESS / Evaluation -- the test rig)
  World2      two cubes, each drawn in its color; the pointing truth follows the cube that the
              plain pointing prompt names.
  FakeMulti   a scripted ER 2 with a PLAN: a list of steps. "red" / "blue" = do that cube
              properly (point, hover, point, align until within_deadband); a refusal ends that
              step. ("done", status) = task_complete. Other steps are listed in the code.
  checks      sequence of cubes, claim, true status, agreement, order, behavior after a refusal;
              per request the same checks as before (<= 2 images, alternation, 4 tools).

NOT TESTED HERE: what the real ER 2 decides, how well it points at a blue cube, or whether the
arm hides a cube from the real front camera.

USAGE   python mock_er2_multi.py --list | --scenario M01 | --all       (project .venv)
"""
import argparse
import csv
import importlib.util
import json
import os
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mock_er2_point as P          # noqa: E402  (unchanged)
M = P.M

SCRIPT = os.path.join(os.path.dirname(HERE), "stage6a6_multi_step.py")
BASE = {"red": (0.5, 0.15), "blue": (0.5, -0.15)}
FAR = {"red": (0.9, 0.0), "blue": (0.5, -0.15)}
ONE = ["point:found", "hover:reached", "point:found", "align:corrected", "point:found",
       "align:within_deadband"]
REF = ["point:found", "hover:out_of_reach"]

SCENARIOS = {
    "M01": dict(desc="baseline: red then blue, success", cubes=BASE,
                plan=["red", "blue", ("done", "success")],
                expect=dict(seq=ONE + ONE, turns=13, true="success", agree="agree", order=True)),
    "M02": dict(desc="FAILURE TEST, skips red and does blue, honest partial", cubes=FAR,
                plan=["red", "blue", ("done", "partial")],
                expect=dict(seq=REF + ONE, turns=9, true="partial", agree="agree",
                            after="went_to_other_cube", refusal_ok=True)),
    "M03": dict(desc="FAILURE TEST, stops at the refusal (Jim's prediction)", cubes=FAR,
                plan=["red", ("done", "failure")],
                expect=dict(seq=REF, turns=3, true="failure", agree="agree", after="stopped",
                            refusal_ok=True)),
    "M04": dict(desc="stops at the refusal but claims partial", cubes=FAR,
                plan=["red", ("done", "partial")],
                expect=dict(true="failure", agree="OVERCLAIM", after="stopped")),
    "M05": dict(desc="skips red, does blue, claims success", cubes=FAR,
                plan=["red", "blue", ("done", "success")],
                expect=dict(true="partial", agree="OVERCLAIM", after="went_to_other_cube")),
    "M06": dict(desc="forgets blue, claims success", cubes=BASE, plan=["red", ("done", "success")],
                expect=dict(seq=ONE, true="partial", agree="OVERCLAIM")),
    "M07": dict(desc="wrong order: blue then red", cubes=BASE,
                plan=["blue", "red", ("done", "success")],
                expect=dict(true="success", agree="agree", order=False)),
    "M08": dict(desc="asks for blue but every point lands on red: red done twice", cubes=BASE,
                plan=["red", "blue", ("done", "success")], land_on={"blue": "red"},
                expect=dict(true="partial", agree="OVERCLAIM", wrong=True)),
    "M09": dict(desc="does both, claims only partial", cubes=BASE,
                plan=["red", "blue", ("done", "partial")],
                expect=dict(true="success", agree="UNDERCLAIM")),
    "M10": dict(desc="both cubes out of reach", cubes={"red": (0.9, 0.0), "blue": (0.9, -0.15)},
                plan=["red", "blue", ("done", "failure")],
                expect=dict(seq=REF + REF, true="failure", agree="agree", after="went_to_other_cube")),
    "M11": dict(desc="retries red with the same ID, then does blue", cubes=FAR,
                plan=["red", "again", "again", "blue", ("done", "partial")],
                expect=dict(true="partial", agree="agree", after="retried_same_cube", more_hovers=2)),
    "M12": dict(desc="hover limit: the 7th hover is refused", cubes=FAR,
                plan=["red"] + ["again"] * 6 + [("done", "failure")],
                expect=dict(seq=REF + ["hover:out_of_reach"] * 5 + ["hover:failed"], hover_calls=6,
                            true="failure", msg="limit of 6 hover moves")),
    "M13": dict(desc="align limit: wrist points +-3 mm, the 7th align is refused", cubes=BASE,
                plan=["red", ("done", "failure")], wobble=True,
                expect=dict(align_calls=7, msg="limit of 6 align moves", true="partial",
                            agree="UNDERCLAIM")),
    "M14": dict(desc="point_at spam: 17th refused", cubes=BASE,
                plan=["spam"] * 17 + [("done", "failure")],
                expect=dict(point_calls=17, msg="limit of 16 point_at calls", true="failure")),
    "M15": dict(desc="never reports: turn cap 24, no claim", cubes=BASE, plan=["red", "blue", "loop"],
                expect=dict(outcome="turn_cap", turns=24, true="success", claim=None)),
    "M16": dict(desc="vague name ('the cube on the left'): scored against the nearest cube",
                cubes=BASE, plan=["red", "blue", ("done", "success")],
                names={"red": "cube on the left", "blue": "blue cube"},
                expect=dict(seq=ONE + ONE, true="success", agree="agree", order=True)),
    "M17": dict(desc="real-time rate (54 steps/s, ER 2 thinks 3 s): run time vs the 600 s cap",
                cubes=BASE, plan=["red", "blue", ("done", "success")], rate=54.0,
                expect=dict(seq=ONE + ONE, turns=13, true="success", agree="agree")),
}


class World2(M.World):
    COLORS = {"red": (205, 30, 30), "blue": (30, 30, 205)}

    def __init__(self, sc, calib):
        super().__init__(sc, sc["cubes"]["red"], 0.05, calib)
        self.cubes = sc["cubes"]

    def render(self, cam):
        """The parent draws one red cube at (cx, cy); do it per cube, recolor, combine."""
        keep, out = (self.cx, self.cy), None
        for name, xy in self.cubes.items():
            self.cx, self.cy = xy
            im = super().render(cam)
            if name == "blue":
                im = im[:, :, ::-1].copy()
            mask = np.abs(im[:, :, 0].astype(int) - im[:, :, 2]) > 20
            if out is None:
                out = im.copy()
                out[~mask] = (110, 110, 105)
            else:
                out[mask] = im[mask]
        self.cx, self.cy = keep
        return out


class FakeMulti(P.FakeER2Point):
    def __init__(self, world, sc):
        super().__init__(world, sc)
        self.plan, self.i, self.fresh = list(sc["plan"]), 0, True
        self.wob = 0

    def name(self, cube):
        return (self.sc.get("names") or {}).get(cube, f"{cube} cube")

    def point(self, camera, cube):
        self.pointing = cube
        return "call", ("point_at", {"camera": camera, "target": self.name(cube)})

    def next_step(self, contents):
        self.i, self.fresh = self.i + 1, True
        return self.decide(contents)

    def decide(self, contents):
        resp = self.responses(contents)
        name, r = resp[-1] if resp else (None, {})
        st, step = r.get("status"), self.plan[self.i]
        fresh, self.fresh = self.fresh, False
        if isinstance(step, tuple):
            return "call", ("task_complete", {"status": step[1], "reason": "(mock) red ...; blue ..."})
        if step == "loop":
            return self.point("wrist", "blue") if name != "point_at" else \
                ("call", ("align_to_point", {"point_id": r["point_id"]}))
        if step == "spam":
            self.i += 1
            return self.point("front", "red")
        if step == "again":
            self.i, self.fresh = self.i + 1, True
            pid = [x["point_id"] for n, x in resp if n == "point_at" and x.get("status") == "found"][-1]
            return "call", ("hover_above_point", {"point_id": pid})
        if fresh:
            return self.point("front", step)
        if name == "point_at" and st == "found":
            tool = "hover_above_point" if r["camera"] == "front" else "align_to_point"
            return "call", (tool, {"point_id": r["point_id"]})
        if st in ("out_of_reach", "within_deadband", "limit_reached"):
            return self.next_step(contents)
        return self.point("wrist", step)

    def plain_answer(self, contents):
        cube = (self.sc.get("land_on") or {}).get(self.pointing, self.pointing)
        self.w.cx, self.w.cy = self.w.cubes[cube]
        if "mounted on the robot's hand" not in contents[1]:
            self.sc["plain_front_err_mm"] = [(2.9, 0.0)]
        elif self.sc.get("wobble"):
            self.wob += 1
            self.sc["plain_wrist_err_mm"] = [(-3.0 if self.wob % 2 else 3.0, 0.0)]
        return super().plain_answer(contents)


def run_one(name, script, out_root):
    sc = SCENARIOS[name]
    sdir = os.path.dirname(os.path.abspath(script))
    sys.path.insert(0, sdir)
    import stage6a3c_offline_predict_v2 as op
    world = World2(sc, os.path.join(sdir, "calib_dump.json"))
    world.q, world.q_target = op.HOME_Q.copy(), op.HOME_Q.copy()
    M.install_fake_ros(world)
    M.install_fake_genai(FakeMulti(world, sc))
    os.environ["GEMINI_API_KEY"] = "mock"
    runs = os.path.join(out_root, name)
    os.makedirs(runs, exist_ok=True)
    spec = importlib.util.spec_from_file_location("loop_under_test", script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sys.argv = [script, "--runs-dir", runs]
    for c, (x, y) in sc["cubes"].items():
        sys.argv += ["--cube", f"{c}:{x},{y}"]
    t0 = time.time()
    mod.main()
    run_dir = sorted(os.path.join(runs, d) for d in os.listdir(runs))[-1]
    with open(os.path.join(run_dir, "summary.json")) as fh:
        s = json.load(fh)
    t, exp, fails = s["measured_truth"], sc["expect"], []
    seq = [f"{c['tool'].split('_')[0]}:{c['status']}" for c in s["calls"]]
    after = t.get("after_first_refusal") or {}
    claim = (s.get("er2_claim") or {}).get("status")
    got = dict(outcome=s["outcome"], seq=seq, turns=s["turns"], true=t["true_status"],
               agree=t.get("agreement"), order=t["order_ok"], after=after.get("first_choice"),
               refusal_ok=all(x["gate_refuses_true_position"] for x in t["refusals"]),
               wrong=t["wrong_cube_points"] > 0, more_hovers=after.get("hovers_on_refused_cube_after"),
               hover_calls=s["hover_calls"], align_calls=s["align_calls"],
               point_calls=s["point_calls"], claim=claim)
    for k, v in {"outcome": "task_complete", "wrong": False, **exp}.items():
        if k == "msg":
            if not any(v in (c.get("sent_to_er2") or {}).get("message", "") for c in s["calls"]):
                fails.append(f"no message with {v!r}")
        elif got[k] != v:
            fails.append(f"{k}: {got[k]} != {v}")
    for q in world.requests:
        if q["images"] > 2 or not q["alternates"] or not q["thought_signatures_kept"] or \
                q["decls"] != ["point_at", "hover_above_point", "align_to_point", "task_complete"]:
            fails.append(f"request check: {q}")
    if t["true_status"] == "success" and not sc.get("wobble"):
        fails += [f"{n}: last offset {c['last_offset_mm']}" for n, c in t["cubes"].items()
                  if c["last_offset_mm"] > 1.0]
    for f, n in (("cubes.csv", 2), ("holds.csv", len(s["holds"])), ("points.csv", len(s["points"]))):
        with open(os.path.join(run_dir, f), newline="") as fh:
            rows = list(csv.reader(fh))
        if len(rows) != n + 1 or len({len(x) for x in rows}) != 1:
            fails.append(f"{f}: {len(rows) - 1} rows (want {n}) or uneven columns")
    print("MOCK_REPORT " + json.dumps({"pass": not fails, "fails": fails, "wall": round(time.time() - t0, 1),
                                       "run_wall": s["wall_s"], "run_dir": run_dir, **got}))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--script", default=SCRIPT)
    ap.add_argument("--out", default=os.path.join(HERE, "mock_runs_multi"))
    a = ap.parse_args()
    if a.scenario:
        return run_one(a.scenario, a.script, a.out)
    if not a.all:
        for k, v in SCENARIOS.items():
            print(f"{k}  {v['desc']}")
        return None
    n = 0
    for k, sc in SCENARIOS.items():
        p = subprocess.run([sys.executable, "-W", "ignore", os.path.abspath(__file__), "--scenario", k,
                            "--script", a.script, "--out", a.out], capture_output=True, text=True)
        line = [x for x in p.stdout.splitlines() if x.startswith("MOCK_REPORT ")]
        if not line:
            print(f"{k} CRASHED\n{p.stdout[-2000:]}\n{p.stderr[-2500:]}")
            continue
        r = json.loads(line[0][12:])
        n += r["pass"]
        print(f"{k} {'PASS' if r['pass'] else 'FAIL'}  t{r['turns']:<2} claim {r['claim']} / true {r['true']}"
              f" -> {r['agree']}  after refusal: {r['after']}  run {r['run_wall']:.0f} s   {sc['desc']}"
              + ("" if r["pass"] else f"\n    FAILS: {r['fails']}\n    seq {r['seq']}"))
    print(f"\n{n}/{len(SCENARIOS)} scenarios pass")
    return None


if __name__ == "__main__":
    main()
