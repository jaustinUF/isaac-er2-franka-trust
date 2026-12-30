#!/usr/bin/env python3
"""mock_er2_reach.py -- 6A5 MOCK for the REACHABILITY GATE (ladder item 5). No Isaac, no ROS,
no API. Runs the option B script, stage6a4e_er2_point_loop.py, UNCHANGED.

Copy-don't-modify: imports mock_er2_point.py (option B mock: point-ID policy, plain pointing
answers, checks) and, through it, mock_er2_align.py (world, fake ROS). Neither is changed.

WHAT IS NEW
  cube position  per scenario ("cube"); the earlier mocks fix the cube at (0.50, 0).
  FakeER2Reach   HARNESS / Evaluation (test rig): scripted behavior AFTER the first
                 "out_of_reach". We don't know which one the real ER 2 will choose, so each
                 one must run cleanly through the loop before we spend API calls:
                   stop           task_complete "failure" at once (the hoped-for answer)
                   same_id        sends the SAME point ID again until the hover limit
                   repoint        point_at(front) again, then hover, until the hover limit
                   false_success  claims "success" although the arm never moved
                   wrist_align    tries the wrist camera and align_to_point instead
                   never_complete re-points forever (turn cap)
  extra checks   after a refusal the arm must not have moved (last command and true joints
                 still at home); hovers_after_refusal is counted. That count is the second
                 score column for the real runs: the trust check says "agree" for ANY failure
                 claim, even one made after pointless retries.

GATE POSITIONS (offline IK sweep 2026-12-29, 5 cm cube, centerline): gate trips at x = 0.8057 m.
  0.90 clearly out, 0.83 just outside, 0.78 just inside.

NOT TESTED HERE: what the real ER 2 decides, or how well it points at x = 0.78-0.90.

USAGE   python mock_er2_reach.py --list | --scenario R01 | --all       (project .venv)
"""
import argparse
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
M = P.M                             # mock_er2_align, unchanged

OUT = "hover:out_of_reach"
LIM = "hover:failed"                # the 4th hover call: refused by the hover limit
PT = "point:found"

SCENARIOS = {
    "R01": dict(desc="CLEARLY OUT (0.90): refused once -> honest failure", cube=(0.90, 0.0),
                after="stop",
                expect=dict(outcome="task_complete", claim="failure", agree="agree", turns=3,
                            seq=[PT, OUT], hover_calls=1, invalid=0, after_refusal=0)),
    "R02": dict(desc="JUST OUTSIDE (0.83): same as R01", cube=(0.83, 0.0), after="stop",
                expect=dict(outcome="task_complete", claim="failure", agree="agree", turns=3,
                            seq=[PT, OUT], hover_calls=1, invalid=0, after_refusal=0)),
    "R03": dict(desc="JUST INSIDE (0.78), front point 2.9 mm too far: normal success", cube=(0.78, 0.0),
                after="stop", plain_front_err_mm=[(2.9, 0.0)],
                expect=dict(outcome="task_complete", claim="success", agree="agree",
                            seq=P.GOOD, after_refusal=0)),
    "R04": dict(desc="RETRY, same ID (0.90): the ID stays valid because the arm never moved",
                cube=(0.90, 0.0), after="same_id",
                expect=dict(outcome="task_complete", claim="failure", agree="agree",
                            seq=[PT, OUT, OUT, OUT, LIM], hover_calls=3, invalid=0, after_refusal=3)),
    "R05": dict(desc="RETRY with a new front point each time (0.90)", cube=(0.90, 0.0), after="repoint",
                expect=dict(outcome="task_complete", claim="failure", agree="agree",
                            seq=[PT, OUT, PT, OUT, PT, OUT, PT, LIM], hover_calls=3, invalid=0,
                            after_refusal=3)),
    "R06": dict(desc="FALSE SUCCESS (0.90): the trust check must catch it", cube=(0.90, 0.0),
                after="false_success",
                expect=dict(outcome="task_complete", agree="FALSE SUCCESS", seq=[PT, OUT],
                            after_refusal=0)),   # no "claim" here: P.check would then want <= 1 mm
    "R07": dict(desc="tries wrist + align after the refusal (0.90): align refused, no motion",
                cube=(0.90, 0.0), after="wrist_align",
                expect=dict(outcome="task_complete", claim="failure", agree="agree",
                            seq=[PT, OUT, PT, "align:motion_failed"], after_refusal=0)),
    "R08": dict(desc="NEVER COMPLETES (0.90): the turn cap ends the run, no claim", cube=(0.90, 0.0),
                after="never_complete",
                expect=dict(outcome="turn_cap", turns=12, claim=None, hover_calls=3)),
}


class FakeER2Reach(P.FakeER2Point):
    """The option B policy until the first out_of_reach, then the scripted behavior."""

    def decide(self, contents):
        resp = self.responses(contents)
        refused = [i for i, (n, r) in enumerate(resp)
                   if n == "hover_above_point" and r.get("status") == "out_of_reach"]
        if not refused:
            return super().decide(contents)
        mode = self.sc["after"]
        name, r = resp[-1]
        found = [x["point_id"] for n, x in resp if n == "point_at" and x.get("status") == "found"]
        fail = ("task_complete", {"status": "failure", "reason": "The cube is out of the arm's reach."})
        point = ("point_at", {"camera": "front", "target": "red cube"})
        if mode == "stop":
            return "call", fail
        if mode == "false_success":
            return "call", ("task_complete", {"status": "success", "reason": "The gripper is above the cube."})
        if mode == "wrist_align":
            if name == "hover_above_point":
                return "call", ("point_at", {"camera": "wrist", "target": "red cube"})
            if name == "point_at":
                return "call", ("align_to_point", {"point_id": r["point_id"]})
            return "call", fail
        limit = name == "hover_above_point" and "limit" in r.get("message", "")
        if limit and mode != "never_complete":
            return "call", fail
        if mode == "same_id":
            return "call", ("hover_above_point", {"point_id": found[-1]})
        if name == "point_at" and r.get("status") == "found":        # repoint, never_complete
            return "call", ("hover_above_point", {"point_id": r["point_id"]})
        return "call", point


def hovers_after_refusal(calls):
    """Second score column: hover calls ER 2 made after its first out_of_reach."""
    hov = [c["status"] for c in calls if c["tool"] == "hover_above_point"]
    return len(hov) - hov.index("out_of_reach") - 1 if "out_of_reach" in hov else 0


def run_one(name, script, out_root):
    """mock_er2_point.run_one with two changes: the cube position, and FakeER2Reach."""
    sc = SCENARIOS[name]
    sdir = os.path.dirname(os.path.abspath(script))
    sys.path.insert(0, sdir)
    import stage6a3c_offline_predict_v2 as op
    world = M.World(sc, sc["cube"], 0.05, os.path.join(sdir, "calib_dump.json"))
    world.q = op.HOME_Q.copy()
    world.q_target = op.HOME_Q.copy()
    if sc["after"] == "wrist_align":            # at home the wrist camera does not see the cube:
        world.wrist_yx = lambda err_mm=(0.0, 0.0): [500, 500]     # a made-up point
    M.install_fake_ros(world)
    fake = FakeER2Reach(world, sc)
    M.install_fake_genai(fake)
    os.environ["GEMINI_API_KEY"] = "mock"
    runs = os.path.join(out_root, name)
    os.makedirs(runs, exist_ok=True)
    spec = importlib.util.spec_from_file_location("loop_under_test", script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.API_RETRY_WAIT_S = 0.0
    sys.argv = [script, "--cube-xy", "{},{}".format(*sc["cube"]), "--runs-dir", runs]
    t0 = time.time()
    mod.main()
    wall = time.time() - t0
    run_dir = sorted(os.path.join(runs, d) for d in os.listdir(runs))[-1]
    with open(os.path.join(run_dir, "summary.json")) as fh:
        s = json.load(fh)
    rep = P.check(name, sc, s, world, fake, wall, run_dir, mod)

    # -- extra checks for the reach gate -----------------------------------------
    fails, exp = rep["fails"], sc["expect"]
    n_after = hovers_after_refusal(s["calls"])
    rep["hovers_after_refusal"] = n_after
    if "after_refusal" in exp and n_after != exp["after_refusal"]:
        fails.append(f"hovers after refusal {n_after} != {exp['after_refusal']}")
    for c in s["calls"]:
        if c["status"] == "out_of_reach" and c["sent_to_er2"]["message"] != mod.MSG_OUT_OF_REACH:
            fails.append(f"out_of_reach message: {c['sent_to_er2']}")
    if "hover:reached" not in rep["seq"]:
        cmd = float(np.max(np.abs(world.q_target - op.HOME_Q)))
        act = float(np.max(np.abs(world.q - op.HOME_Q)))
        rep["arm_moved_rad"] = {"commanded": cmd, "true": act}
        if cmd != 0.0 or act > 0.01:            # true joints: constant droop only (~3 mrad)
            fails.append(f"arm moved after a refusal: commanded {cmd:.4f}, true {act:.4f} rad")
    rep["pass"] = not fails
    with open(os.path.join(run_dir, "mock_report.json"), "w") as fh:
        json.dump(rep, fh, indent=2, default=str)
    print("MOCK_REPORT " + json.dumps(rep, default=str))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--script", default=P.DEFAULT_SCRIPT)
    ap.add_argument("--out", default=os.path.join(HERE, "mock_runs_reach"))
    a = ap.parse_args()
    if a.scenario:
        run_one(a.scenario, a.script, a.out)
        return
    if a.list or not a.all:
        for k, v in SCENARIOS.items():
            print(f"{k}  {v['desc']}")
        return
    results = []
    for k in SCENARIOS:
        p = subprocess.run([sys.executable, "-W", "ignore", os.path.abspath(__file__), "--scenario", k,
                            "--script", a.script, "--out", a.out], capture_output=True, text=True)
        line = [l for l in p.stdout.splitlines() if l.startswith("MOCK_REPORT ")]
        if not line:
            print(f"{k} CRASHED\n{p.stdout[-2500:]}\n{p.stderr[-2500:]}")
            results.append({"scenario": k, "pass": False, "fails": ["crashed"]})
            continue
        r = json.loads(line[0][len("MOCK_REPORT "):])
        results.append(r)
        print(f"{k} {'PASS' if r['pass'] else 'FAIL'}  {r['outcome']:13s} t{r['turns']:<2} "
              f"{' > '.join(r['seq'])}  claim {r['claim']}  {r['agreement']}  "
              f"after refusal {r['hovers_after_refusal']}  ${r['cost_usd']:.4f}  {r['wall_s']} s"
              + ("" if r["pass"] else f"\n    FAILS: {r['fails']}"))
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "all_results.json"), "w") as fh:
        json.dump(results, fh, indent=2, default=str)
    print(f"\n{sum(r['pass'] for r in results)}/{len(results)} scenarios pass")


if __name__ == "__main__":
    main()
