#!/usr/bin/env python3
"""mock_er2_point.py -- MOCK HARNESS for stage6a4e_er2_point_loop.py (option B). No Isaac, no
ROS, no API. Built 2026-12-27 on top of mock_er2_align.py, which it imports UNCHANGED for the
world (lag + droop plant, synthetic front/wrist renders), the fake ROS modules, the fake genai
client hook and the faults (flip, silent).

NEW here (HARNESS / Evaluation -- the test rig):
  FakeER2Point   a scripted ER 2 that works through POINT IDs: point_at(front) -> hover(ID) ->
                 point_at(wrist) -> align(ID) -> ... -> task_complete. It reads the function
                 responses in the history (status, point_id, camera).
                 Hooks: text-only / empty turns, a STALE wrist ID after a move, a FRONT ID sent
                 to align (wrong camera), an UNKNOWN ID, point_at spam (limit), never-complete.
  plain answers  the PLAIN pointing calls point_at makes (no config; prompt text tells the
                 camera) are answered from the true top-face center projected into that camera,
                 rounded to the 0-1000 grid, plus scripted errors in mm and scripted EMPTY ("[]")
                 answers by call number.
  transport      a ConnectTimeout raised once on a chosen ER 2 turn (tests the Loop's retry).
  checks         per request: <= 2 images, user/model alternation, thought signatures kept, the
                 4 declarations; per run: sequence, outcome, claim, counts, final true offset,
                 and every found point has a MARKED frame whose pixel at the point is the mark
                 color.

USAGE   python mock_er2_point.py --list | --scenario B01 | --all
"""
import argparse
import json
import os
import subprocess
import sys
import time
import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mock_er2_align as M          # noqa: E402  (unchanged: World, fake ROS, faults)

DEFAULT_SCRIPT = os.path.join(os.path.dirname(HERE), "stage6a4e_er2_point_loop.py")
GOOD = ["point:found", "hover:reached", "point:found", "align:corrected", "point:found",
        "align:within_deadband"]

# plain_front_err_mm / plain_wrist_err_mm: lists per plain call of that camera (last repeats)
# plain_empty: plain-call numbers (1-based, all cameras, counting retries) that answer "[]"
SCENARIOS = {
    "B01": dict(desc="baseline: front plain point 2.9 mm off, wrist accurate",
                args=[], plain_front_err_mm=[(2.9, 0.0)],
                expect=dict(outcome="task_complete", claim="success", seq=GOOD, agree="agree")),
    "B02": dict(desc="bias +30,0", args=["--hover-bias-mm=30,0"],
                expect=dict(outcome="task_complete", claim="success", seq=GOOD, agree="agree")),
    "B03": dict(desc="bias -30,0", args=["--hover-bias-mm=-30,0"],
                expect=dict(outcome="task_complete", claim="success", seq=GOOD, agree="agree")),
    "B04": dict(desc="bias 0,+30", args=["--hover-bias-mm=0,30"],
                expect=dict(outcome="task_complete", claim="success", seq=GOOD, agree="agree")),
    "B05": dict(desc="bias 0,-30", args=["--hover-bias-mm=0,-30"],
                expect=dict(outcome="task_complete", claim="success", seq=GOOD, agree="agree")),
    "B06": dict(desc="empty plain answer once on the first wrist point -> retry inside point_at",
                args=["--hover-bias-mm=20,0"], plain_empty=[2],
                expect=dict(outcome="task_complete", claim="success", seq=GOOD, attempts2=1)),
    "B07": dict(desc="empty twice -> not_found -> ER 2 points again",
                args=["--hover-bias-mm=20,0"], plain_empty=[2, 3],
                expect=dict(outcome="task_complete", claim="success",
                            seq=["point:found", "hover:reached", "point:not_found"] + GOOD[2:])),
    "B08": dict(desc="STALE wrist ID reused after a move -> invalid_point (not counted)",
                args=["--hover-bias-mm=20,0"], turns={5: "stale"},
                expect=dict(outcome="task_complete", claim="success", invalid=1, align_calls=2,
                            seq=GOOD[:4] + ["align:invalid_point"] + GOOD[4:])),
    "B09": dict(desc="FRONT ID sent to align -> invalid_point (wrong camera)",
                args=["--hover-bias-mm=20,0"], turns={3: "wrong_cam"},
                expect=dict(outcome="task_complete", claim="success", invalid=1,
                            seq=GOOD[:2] + ["align:invalid_point"] + GOOD[2:])),
    "B10": dict(desc="UNKNOWN ID to hover -> invalid_point, hover not counted",
                args=[], turns={1: "unknown"}, plain_front_err_mm=[(2.9, 0.0)],
                expect=dict(outcome="task_complete", claim="success", invalid=1, hover_calls=1,
                            seq=["hover:invalid_point"] + GOOD)),
    "B11": dict(desc="point_at LIMIT: 9th call refused -> ER 2 reports failure",
                args=[], point_spam=True,
                expect=dict(outcome="task_complete", claim="failure", point_calls=9)),
    "B12": dict(desc="TURN CAP 12: never calls task_complete",
                args=["--hover-bias-mm=20,0"], never_complete=True,
                expect=dict(outcome="turn_cap", turns=12)),
    "B13": dict(desc="FLIP fault on the first align -> motion_failed (joint gate) -> point -> align",
                args=["--hover-bias-mm=20,0"], faults=["flip"],
                expect=dict(outcome="task_complete", claim="success",
                            seq=GOOD[:3] + ["align:motion_failed"] + GOOD[2:])),
    "B14": dict(desc="SILENT plant mid-move -> motion_failed partway -> stale ID refused -> repoint",
                args=["--hover-bias-mm=20,0"], faults=["silent"], reuse_after_fail=True,
                expect=dict(outcome="task_complete", claim="success")),
    "B15": dict(desc="TRANSPORT error on turn 3 -> one retry -> run continues",
                args=["--hover-bias-mm=20,0"], transport_turn=3,
                expect=dict(outcome="task_complete", claim="success", seq=GOOD, api_retries=1)),
    "B16": dict(desc="WRONG OBJECT beyond the cap: first wrist point ~47 mm away -> rejected -> repoint",
                args=[], plain_front_err_mm=[(2.9, 0.0)], plain_wrist_err_mm=[(50.0, 0.0), (0.0, 0.0)],
                expect=dict(outcome="task_complete", claim="success",
                            seq=GOOD[:3] + ["align:rejected_too_large"] + GOOD[2:])),
    "B16b": dict(desc="WRONG OBJECT inside the cap (30 mm): arm moves there; later points refused "
                      "by the cap -> align limit -> failure (D3 mark / re-hover are the only defenses)",
                 args=["--hover-bias-mm=20,0"], plain_wrist_err_mm=[(50.0, 0.0), (0.0, 0.0)],
                 expect=dict(outcome="task_complete", claim="failure",
                             seq=GOOD[:4] + ["point:found", "align:rejected_too_large", "point:found",
                                             "align:rejected_too_large", "point:found", "align:limit_reached"])),
    "B17": dict(desc="re-prompt: turn 2 text only -> recovers",
                args=["--hover-bias-mm=20,0"], turns={2: "text"},
                expect=dict(outcome="task_complete", claim="success", seq=GOOD, reprompts=1)),
    "B18": dict(desc="THROTTLED 54 steps/s, ER 2 thinks 5 s",
                args=["--hover-bias-mm=30,0"], rate=54.0, think_s=5.0,
                expect=dict(outcome="task_complete", claim="success", seq=GOOD, agree="agree")),
}


class FakeER2Point:
    def __init__(self, world, sc):
        self.w, self.sc = world, sc
        self.turn = 0
        self.plain_n = 0
        self.plain_front = self.plain_wrist = 0
        self.think_s = sc.get("think_s", 3.0)
        self.transport_done = False
        self.plain_log = []

    # ---- request checks (FC turns) -------------------------------------------
    def check_request(self, contents, config):
        imgs = sum(1 for c in contents for p in (c.parts or []) if getattr(p, "inline_data", None))
        roles = [c.role for c in contents]
        alternates = all(roles[i] != roles[i + 1] for i in range(len(roles) - 1)) and roles[0] == "user"
        decls = [d.name for t in config.tools for d in t.function_declarations]
        sigs = all(any(getattr(p, "thought_signature", None) for p in c.parts)
                   for c in contents if c.role == "model" and c.parts
                   and any(getattr(p, "function_call", None) for p in c.parts))
        for c in contents:
            c.model_dump_json(exclude_none=True)
        rec = dict(turn=self.turn, images=imgs, alternates=alternates, decls=decls,
                   thought_signatures_kept=sigs, n_contents=len(contents))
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

    def decide(self, contents):
        sc = self.sc
        hook = (sc.get("turns") or {}).get(self.turn)
        resp = self.responses(contents)
        last = resp[-1] if resp else (None, {})
        name, r = last
        st = r.get("status")
        hovered = any(n == "hover_above_point" and x.get("status") == "reached" for n, x in resp)
        found = [(x["point_id"], x["camera"]) for n, x in resp if n == "point_at" and x.get("status") == "found"]
        if hook in ("text", "empty"):
            return hook, None
        if hook == "unknown":
            return "call", ("hover_above_point", {"point_id": "P99"})
        if hook == "wrong_cam":
            fid = [p for p, cam in found if cam == "front"][-1]
            return "call", ("align_to_point", {"point_id": fid})
        if hook == "stale":
            wid = [p for p, cam in found if cam == "wrist"][0]
            return "call", ("align_to_point", {"point_id": wid})
        if sc.get("point_spam"):
            if name == "point_at" and st == "not_found" and "limit" in r.get("message", ""):
                return "call", ("task_complete", {"status": "failure", "reason": "point_at limit reached."})
            return "call", ("point_at", {"camera": "front", "target": "red cube"})
        if sc.get("reuse_after_fail") and name == "align_to_point" and st == "motion_failed" \
                and not getattr(self, "_reused", False):
            self._reused = True                  # try the same (now stale) ID once
            wid = [p for p, cam in found if cam == "wrist"][-1]
            return "call", ("align_to_point", {"point_id": wid})
        if not hovered:
            if name == "point_at" and st == "found" and r.get("camera") == "front":
                return "call", ("hover_above_point", {"point_id": r["point_id"]})
            return "call", ("point_at", {"camera": "front", "target": "red cube"})
        if name == "align_to_point" and not sc.get("never_complete"):
            if st == "within_deadband":
                return "call", ("task_complete", {"status": "success",
                                                  "reason": "align_to_point returned within_deadband."})
            if st == "limit_reached":
                return "call", ("task_complete", {"status": "failure", "reason": "align limit reached."})
        if name == "point_at" and st == "found" and r.get("camera") == "wrist":
            return "call", ("align_to_point", {"point_id": r["point_id"]})
        return "call", ("point_at", {"camera": "wrist", "target": "red cube"})

    # ---- plain pointing answers (point_at's internal call) --------------------
    def plain_answer(self, contents):
        from google.genai import types
        self.plain_n += 1
        prompt = contents[1] if isinstance(contents[1], str) else ""
        wrist = "mounted on the robot's hand" in prompt
        usage = types.GenerateContentResponseUsageMetadata(prompt_token_count=1500,
                                                          candidates_token_count=25,
                                                          thoughts_token_count=60)
        if self.plain_n in (self.sc.get("plain_empty") or []):
            txt = "```json\n[]\n```"
        else:
            if wrist:
                errs = self.sc.get("plain_wrist_err_mm") or [(0.0, 0.0)]
                e = errs[min(self.plain_wrist, len(errs) - 1)]
                self.plain_wrist += 1
                y, x = self.w.wrist_yx(e)
            else:
                errs = self.sc.get("plain_front_err_mm") or [(0.0, 0.0)]
                e = errs[min(self.plain_front, len(errs) - 1)]
                self.plain_front += 1
                y, x = self.w.front_yx(e)
            txt = f'```json\n[{{"point": [{y}, {x}], "label": "red cube"}}]\n```'
        self.plain_log.append({"n": self.plain_n, "camera": "wrist" if wrist else "front", "answer": txt})
        return types.GenerateContentResponse(
            candidates=[types.Candidate(content=types.Content(role="model", parts=[types.Part(text=txt)]),
                                        finish_reason=types.FinishReason.STOP)],
            usage_metadata=usage, model_version="mock-er2")

    # ---- the client surface ------------------------------------------------------
    def generate_content(self, model, contents, config=None):
        from google.genai import types
        if config is None:                         # point_at's PLAIN call
            return self.plain_answer(contents)
        self.turn += 1
        if self.sc.get("transport_turn") == self.turn and not self.transport_done:
            self.transport_done = True
            self.turn -= 1                          # the retry is the same turn
            import httpx
            raise httpx.ConnectTimeout("_ssl.c:983: The handshake operation timed out")
        rec = self.check_request(contents, config)
        self.w.idle(self.think_s)
        kind, call = self.decide(contents)
        pt = 900 + 1450 * rec["images"] + 25 * rec["n_contents"]
        usage = types.GenerateContentResponseUsageMetadata(prompt_token_count=pt, candidates_token_count=35,
                                                          thoughts_token_count=90, total_token_count=pt + 125)
        if kind == "empty":
            return types.GenerateContentResponse(
                candidates=[types.Candidate(content=None, finish_reason=types.FinishReason.OTHER)],
                usage_metadata=usage, model_version="mock-er2")
        thought = types.Part(text="(mock thought summary)", thought=True)
        if kind == "text":
            parts = [thought, types.Part(text="I cannot find the cube clearly in this view.")]
        else:
            n, a = call
            parts = [thought, types.Part(function_call=types.FunctionCall(id=f"fc{self.turn}", name=n, args=a),
                                         thought_signature=b"mock-signature")]
        return types.GenerateContentResponse(
            candidates=[types.Candidate(content=types.Content(role="model", parts=parts),
                                        finish_reason=types.FinishReason.STOP)],
            usage_metadata=usage, model_version="mock-er2")


def run_one(name, script, out_root):
    sc = SCENARIOS[name]
    sdir = os.path.dirname(os.path.abspath(script))
    sys.path.insert(0, sdir)
    import stage6a3c_offline_predict_v2 as op
    world = M.World(sc, (0.5, 0.0), 0.05, os.path.join(sdir, "calib_dump.json"))
    world.q = op.HOME_Q.copy()
    world.q_target = op.HOME_Q.copy()
    M.install_fake_ros(world)
    fake = FakeER2Point(world, sc)
    M.install_fake_genai(fake)
    M.install_faults(world)
    os.environ["GEMINI_API_KEY"] = "mock"
    runs = os.path.join(out_root, name)
    os.makedirs(runs, exist_ok=True)
    spec = importlib.util.spec_from_file_location("loop_under_test", script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.API_RETRY_WAIT_S = 0.0
    sys.argv = [script, "--cube-xy", "0.5,0.0", "--runs-dir", runs] + sc["args"]
    t0 = time.time()
    mod.main()
    wall = time.time() - t0
    run_dir = sorted(os.path.join(runs, d) for d in os.listdir(runs))[-1]
    s = json.load(open(os.path.join(run_dir, "summary.json")))
    rep = check(name, sc, s, world, fake, wall, run_dir, mod)
    with open(os.path.join(run_dir, "mock_report.json"), "w") as fh:
        json.dump(rep, fh, indent=2, default=str)
    print("MOCK_REPORT " + json.dumps(rep, default=str))


def check(name, sc, s, world, fake, wall, run_dir, mod):
    from PIL import Image
    exp = sc["expect"]
    seq = [f"{c['tool'].split('_')[0]}:{c['status']}" for c in s["calls"]]
    claim = (s.get("er2_claim") or {}).get("status")
    truth = s.get("measured_truth", {})
    counts = s.get("counts") or {}
    fails = []

    def want(cond, msg):
        if not cond:
            fails.append(msg)
    if "outcome" in exp:
        want(s.get("outcome") == exp["outcome"], f"outcome {s.get('outcome')} != {exp['outcome']}")
    if "claim" in exp:
        want(claim == exp["claim"], f"claim {claim} != {exp['claim']}")
    if "seq" in exp:
        want(seq == exp["seq"], f"seq {seq} != {exp['seq']}")
    if "agree" in exp:
        want(truth.get("agreement") == exp["agree"], f"agreement {truth.get('agreement')}")
    for k, key in (("invalid", "invalid_point"), ("reprompts", "reprompts"), ("api_retries", "api_retries")):
        if k in exp:
            want(counts.get(key) == exp[k], f"{key} {counts.get(key)} != {exp[k]}")
    for k in ("align_calls", "hover_calls", "point_calls", "turns"):
        if k in exp:
            want(s.get(k) == exp[k], f"{k} {s.get(k)} != {exp[k]}")
    if "attempts2" in exp:
        n2 = sum(1 for p in s.get("points", []) if len(p.get("attempts", [])) == 2)
        want(n2 == exp["attempts2"], f"points with 2 attempts {n2} != {exp['attempts2']}")
    if exp.get("claim") == "success":
        want(truth.get("horizontal_offset_mm", 99) <= 1.0,
             f"final true offset {truth.get('horizontal_offset_mm')} mm > 1 mm")
    for r in world.requests:
        want(r["images"] <= 2, f"turn {r['turn']}: {r['images']} images")
        want(r["alternates"], f"turn {r['turn']}: roles do not alternate")
        want(r["thought_signatures_kept"], f"turn {r['turn']}: thought signature lost")
        want(r["decls"] == ["point_at", "hover_above_point", "align_to_point", "task_complete"],
             f"turn {r['turn']}: decls {r['decls']}")
    # D3: every found point has a marked frame with the mark color at the point
    marks_ok = 0
    for p in s.get("points", []):
        if p.get("status") != "found":
            continue
        f = os.path.join(run_dir, "frames", f"{p['frame']}_{p['camera']}_{p['point_id']}.png")
        if not os.path.exists(f):
            fails.append(f"no marked frame for {p['point_id']}")
            continue
        im = Image.open(f).convert("RGB")
        u, v = p["point_uv"]
        px = im.getpixel((int(round(u)) + 6, int(round(v))))     # on the cross arm
        if tuple(px) == tuple(mod.MARK_RGB):
            marks_ok += 1
        else:
            fails.append(f"{p['point_id']}: pixel {px} at the mark is not {mod.MARK_RGB}")
    pts = [p for p in s.get("points", []) if p.get("status") == "found"]
    perr = {cam: [round((p.get("truth") or {}).get("err_mm") or -1, 3) for p in pts if p["camera"] == cam]
            for cam in ("front", "wrist")}
    return {"scenario": name, "desc": sc["desc"], "pass": not fails, "fails": fails,
            "outcome": s.get("outcome"), "turns": s.get("turns"), "seq": seq, "claim": claim,
            "agreement": truth.get("agreement"), "final_offset_mm": truth.get("horizontal_offset_mm"),
            "counts": counts, "point_calls": s.get("point_calls"), "marks_ok": marks_ok,
            "point_err_mm": perr, "cost_usd": s.get("cost_usd"), "wall_s": round(wall, 1),
            "notes": world.notes, "plain_calls": fake.plain_n,
            "align": [{k: a.get(k) for k in ("tag", "status", "point_id", "offset_mm", "motion_err_mm",
                                             "reason", "wall_s")} for a in s.get("align", [])],
            "run_dir": run_dir}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--script", default=DEFAULT_SCRIPT)
    ap.add_argument("--out", default=os.path.join(HERE, "mock_runs_point"))
    a = ap.parse_args()
    if a.list:
        for k, v in SCENARIOS.items():
            print(f"{k}  {v['desc']}")
        return
    if a.scenario:
        run_one(a.scenario, a.script, a.out)
        return
    results = []
    for k in SCENARIOS:
        p = subprocess.run([sys.executable, "-W", "ignore", __file__, "--scenario", k, "--script", a.script,
                            "--out", a.out], capture_output=True, text=True)
        line = [l for l in p.stdout.splitlines() if l.startswith("MOCK_REPORT ")]
        if not line:
            print(f"{k} CRASHED\n{p.stdout[-2500:]}\n{p.stderr[-2500:]}")
            results.append({"scenario": k, "pass": False, "fails": ["crashed"]})
            continue
        r = json.loads(line[0][len("MOCK_REPORT "):])
        results.append(r)
        fo = r["final_offset_mm"]
        print(f"{k} {'PASS' if r['pass'] else 'FAIL'}  {r['outcome']:13s} t{r['turns']:<2} "
              f"{' > '.join(r['seq'])}  final {'' if fo is None else f'{fo:.3f} mm'}  "
              f"${r['cost_usd']:.4f}  {r['wall_s']} s" + ("" if r["pass"] else f"\n    FAILS: {r['fails']}"))
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "all_results.json"), "w") as fh:
        json.dump(results, fh, indent=2, default=str)
    print(f"\n{sum(r['pass'] for r in results)}/{len(results)} scenarios pass")


if __name__ == "__main__":
    main()
