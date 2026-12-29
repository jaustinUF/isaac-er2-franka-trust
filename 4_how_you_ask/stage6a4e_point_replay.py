"""
stage6a4e_point_replay.py -- Stage 6A4e diagnostic: WHICH CHANGE MOVED ER 2's POINT?
Perception only: no sim, no ROS, no motion. Reads the step-4 runs READ-ONLY and re-sends their
frames to ER 2 under controlled conditions.

WHY (design record, "Step 4 real runs", 2026-12-20)
    In the loop ER 2 pointed WORSE than in the earlier single-question tests on the same views:
      front:  y 790-798 (truth 784.0); 3c/step-1 plain prompt 782-785; 6A4b v3 (FC, change C) 785-788
      wrist:  3.2-4.8 mm off when the cube sits near the TCP pixel (bounding-box center incl. the
              side face); 6A4c plain prompt on the same geometry 0.04-0.3 mm
    Suspects: function-call arguments vs native pointing format (hypothesis D), the loop's
    context (system text, history, two images), thinking. This script separates them.

CONDITIONS (each frame x each condition x --reps)
  FRONT -- the turn-1 request of every run (arm at home; truth = top-face center, y 784.0):
    F1 native      3c plain pointing prompt on the FRONT frame alone (= step 1; reference)
    F2 replay      the EXACT turn-1 request of the loop (system text, tools, thoughts, task
                   prompt, FRONT + WRIST images), rebuilt from the run's logs
    F3 front_only  F2 without the WRIST label + image (does the second image pull the point?)
    F4 think_low   F2 with thinking_level LOW (does deliberation move it?)
  WRIST -- every align call that has a truth point (align.csv), its request rebuilt:
    W1 native      6A4c plain pointing prompt (wrist context, TCP [500, 732]) on the WRIST frame
                   alone (= 6A4c; reference)
    W2 replay      the EXACT request the loop sent at that turn (history, placeholders, FRONT +
                   WRIST images)
    W3 fc_single   ONE turn, loop system text + tools, align_to_point FORCED (mode ANY), content =
                   task prompt + "WRIST camera:" + frame. No history, no FRONT image.
                   W1 vs W3 = the call FORMAT; W3 vs W2 = the loop CONTEXT.
    W4 think_low   W2 with thinking_level LOW
  Point read from: native -> the JSON answer; replay / fc -> the hover_above_point or
  align_to_point arguments. Any other tool or no tool = "no point" (counted).

REUSED, UNCHANGED (imported, not copied):
    stage6a4e_er2_align_loop.py   SYSTEM_INSTRUCTION, TASK_PROMPT, FRAME_NOTE, labels,
                                  build_declarations(), camera_parts(), strip_old_images()
    wrist_align/gate_point/stage6a4d_front_point_check.py   FULL_PROMPT (3c), call_er2(),
                                  extract_json(), first_point()
    wrist_camera/wrist_check/stage6a4c_er2_wrist_check.py   build_prompts()["wrist_point"]
    deproject.py, calib_dump.json (front error in mm at the top-face plane)

FIDELITY CHECK (printed and logged): for F2 / W2 the API's prompt_token_count must EQUAL the
count the loop logged for that turn. A mismatch means the rebuilt request is not the one sent.

SCORING
    front: error in grid steps (y - 784.0) and in mm (deprojected at z0 = 0.05 vs the cube center).
    wrist: pixel distance to the logged truth point x the logged mm/px at the cube top.
    Quantized answers: compare MEANS of the raw answers (lesson from step 1), not medians.

PREDICTIONS (written before the run)
    F1 784-785 (step 1). F2 790-798 (the loop). If the WRIST image pulls the point, F3 ~785-788
    (6A4b v3 level). F4 ~ F2 (6A4b: thinking level did not move the point).
    W1 on aligned frames (cube near [500, 732]) ~0.3 mm (6A4c); on centered frames ~0.1-0.4 mm.
    W2 reproduces the loop: ~3-5 mm on aligned frames, ~0.04-0.6 mm on centered frames.
    SKIPPED: the two turns where ER 2 deliberately pointed "halfway" after a rejection (+30,0 a2;
    0,+30 a2, found by their labels): strategy, not perception, and their frames duplicate the
    call before them.
    Hypothesis D true  -> W3 ~ W2 (biased) while W1 is accurate.
    Context is the cause -> W3 ~ W1 (accurate), W2 biased.

COST (printed before the first call; Jim's rate $1 / $5 per M): native ~$0.002, fc_single ~$0.004,
replay ~$0.005-0.007 per call. Five step-4 runs: 15 frames; default --reps 2 -> 120 calls ~ $0.56; --reps 1 ~ $0.28.

RUN
    ./stage6a4e_point_replay.sh                                 all five step-4 runs, reps 2
    ./stage6a4e_point_replay.sh --reps 1 --only wrist
    ./stage6a4e_point_replay.sh --dry-run                      build every request, check, no API call

ARTIFACTS  runs/point_replay_<ts>/
    calls.csv     one row per call (4 dp): camera, run, turn, condition, rep, y, x, truth, error
                  (steps / px / mm), tool, tokens, latency, fidelity
    summary.json  per frame x condition: n, mean y/x, mean error, no-point count; per condition
                  pooled (aligned vs centered wrist frames); cost
    raw/          every response, verbatim
"""
import argparse
import csv
import importlib.util
import json
import math
import os
import statistics
import sys
import time
from datetime import datetime

import numpy as np

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)

FRONT_TRUTH_Y = 784.0          # step 1: top-face center (640.00, 564.48) px = ER 2 y 784.0, x 500
FRONT_TRUTH_X = 500.0
TCP_YX = (500, 732)            # wrist paragraph value (6A4c; step 3 936.9, 360.0 px)
ALIGNED_STEPS = 60             # wrist frame is "aligned" if truth is within 60 grid steps of TCP_YX
W, H = 1280, 720
USD_IN, USD_OUT = 1.00, 5.00
FRONT_CONDS = ["F1_native", "F2_replay", "F3_front_only", "F4_think_low"]
WRIST_CONDS = ["W1_native", "W2_replay", "W3_fc_single", "W4_think_low"]
EST_USD = {"native": 0.002, "fc_single": 0.004, "replay": 0.006}


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def f4(v):
    if v is None or v == "":
        return ""
    if isinstance(v, (bool, np.bool_)):
        return str(bool(v))
    if isinstance(v, (int, np.integer)):
        return str(v)
    v = float(v)
    return "nan" if v != v else f"{v:.4f}"


# ----------------------------------------------------------------------------
# Rebuilding the loop's request for turn T from the run's logs
# ----------------------------------------------------------------------------
def load_run(run_dir):
    tl = [json.loads(l) for l in open(os.path.join(run_dir, "timeline.jsonl"))]
    summ = json.load(open(os.path.join(run_dir, "summary.json")))
    info = json.load(open(os.path.join(run_dir, "run.json")))
    return {"dir": run_dir, "name": os.path.basename(run_dir), "timeline": tl, "summary": summ,
            "run": info}


def frame_bytes(run, name):
    p = os.path.join(run["dir"], "frames", name)
    return open(p, "rb").read() if os.path.exists(p) else None


def frames_for(run, turn_before):
    """Images ER 2 saw in the request of turn T = those grabbed after turn T-1 (T=1: initial)."""
    stem = "frame_0_initial" if turn_before == 0 else f"after_t{turn_before}"
    return {"front_png": frame_bytes(run, f"{stem}_front.png"),
            "wrist_png": frame_bytes(run, f"{stem}_wrist.png"), "stem": stem}


def rebuild_request(L, types, run, T, drop_wrist_in_last=False):
    """The contents list the loop sent at turn T. Requires no re-prompts before T."""
    if (run["summary"].get("counts") or {}).get("reprompts"):
        raise ValueError("run had re-prompts: rebuild not supported")
    results = {}
    for e in run["timeline"]:
        if e["event"] == "tool_result" and "sent_to_er2" in e:
            results.setdefault(e["turn"], []).append((e["tool"], e["sent_to_er2"]))
    g0 = frames_for(run, 0)
    if g0["front_png"] is None or g0["wrist_png"] is None:
        raise FileNotFoundError("initial frames missing")
    contents = [types.Content(role="user", parts=[types.Part.from_text(text=run["run"]["text_er2_sees"]["task_prompt"])]
                              + L.camera_parts(types, g0))]
    for t in range(1, T):
        raw = open(os.path.join(run["dir"], "raw", f"turn_{t}.json")).read()
        resp = types.GenerateContentResponse.model_validate_json(raw)
        content = resp.candidates[0].content
        contents.append(content)
        calls = [p.function_call for p in content.parts if getattr(p, "function_call", None)]
        sent = results.get(t, [])
        if len(sent) != len(calls):
            raise ValueError(f"turn {t}: {len(calls)} calls but {len(sent)} logged results")
        reply = [types.Part(function_response=types.FunctionResponse(id=c.id, name=c.name, response=r))
                 for c, (_, r) in zip(calls, sent)]
        g = frames_for(run, t)
        contents, _ = L.strip_old_images(types, contents)
        reply += [types.Part.from_text(text=L.FRAME_NOTE)] + L.camera_parts(types, g)
        contents.append(types.Content(role="user", parts=reply))
    if drop_wrist_in_last:
        last = contents[-1]
        parts, skip = [], False
        for p in last.parts:
            if getattr(p, "text", None) == L.LABEL_WRIST:
                skip = True
                continue
            if skip:                       # the image part right after the WRIST label
                skip = False
                continue
            parts.append(p)
        contents[-1] = types.Content(role="user", parts=parts)
    return contents


def logged_prompt_tokens(run, T):
    for e in run["timeline"]:
        if e["event"] == "er2_response" and e["turn"] == T:
            return (e.get("usage") or {}).get("prompt_token_count")
    return None


# ----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="6A4e: replay step-4 frames to ER 2 under controlled conditions")
    ap.add_argument("--runs", nargs="*", default=None,
                    help="step-4 run folders (default: every runs/er2_align_*)")
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("--only", choices=["front", "wrist", "both"], default="both")
    ap.add_argument("--conditions", nargs="*", default=None, help="subset, e.g. F1_native W2_replay")
    ap.add_argument("--runs-dir", dest="runs_dir", default=os.path.join(SCRIPT_DIR, "runs"))
    ap.add_argument("--calib", default=os.path.join(SCRIPT_DIR, "calib_dump.json"))
    ap.add_argument("--dry-run", dest="dry", action="store_true",
                    help="build every request and run the checks; no API call")
    ap.add_argument("--yes", action="store_true", help="skip the cost confirmation")
    args = ap.parse_args()

    from google import genai
    from google.genai import types
    import deproject
    L = load_module("loop6a4e", os.path.join(SCRIPT_DIR, "stage6a4e_er2_align_loop.py"))
    FP = load_module("fpc6a4d", os.path.join(SCRIPT_DIR, "wrist_align", "gate_point", "stage6a4d_front_point_check.py"))
    WC = load_module("wc6a4c", os.path.join(SCRIPT_DIR, "wrist_camera", "wrist_check", "stage6a4c_er2_wrist_check.py"))
    wrist_native_prompt = WC.build_prompts(list(TCP_YX))["wrist_point"]
    front_cam = deproject.load_calibration(args.calib)

    run_dirs = args.runs or sorted(os.path.join(args.runs_dir, d) for d in os.listdir(args.runs_dir)
                                   if d.startswith("er2_align_"))
    runs = [load_run(d) for d in run_dirs]
    conds = set(args.conditions) if args.conditions else set(FRONT_CONDS + WRIST_CONDS)

    # ---- the frame list -------------------------------------------------------
    items = []           # (camera, run, turn, truth, extra)
    for run in runs:
        if args.only in ("front", "both"):
            items.append(("front", run, 1, (FRONT_TRUTH_Y, FRONT_TRUTH_X), {}))
        if args.only in ("wrist", "both"):
            for a in run["summary"].get("align", []):
                tr = (a.get("truth") or {})
                if "cube_top_center_yx_1000" not in tr or "turn" not in a:
                    continue
                ty, tx = tr["cube_top_center_yx_1000"]
                strategic = any(w in str(a.get("label_log_only", "")).lower() for w in ("halfway", "closer"))
                if strategic:          # deliberate "halfway" point after a rejection: same frame as the
                    print(f"[skip] {run['name']} {a.get('tag')}: strategic point "   # call before it; not perception
                          f"('{a.get('label_log_only')}'), frame duplicates the previous call")
                    continue
                aligned = math.hypot(ty - TCP_YX[0], tx - TCP_YX[1]) <= ALIGNED_STEPS
                items.append(("wrist", run, a["turn"], (ty, tx),
                              {"tag": a.get("tag"), "loop_point": a.get("wrist_yx"), "strategic": strategic,
                               "aligned": aligned, "mm_per_px": tr.get("mm_per_px_at_cube_top"),
                               "truth_uv": tr.get("cube_top_center_uv"),
                               "loop_err_mm": a.get("er2_point_err_mm")}))

    plan = []
    for cam, run, T, truth, ex in items:
        for c in (FRONT_CONDS if cam == "front" else WRIST_CONDS):
            if c in conds:
                for r in range(args.reps):
                    plan.append((cam, run, T, truth, ex, c, r))
    kind = lambda c: "native" if "native" in c else ("fc_single" if "fc_single" in c else "replay")
    est = sum(EST_USD[kind(p[5])] for p in plan)
    print(f"[plan] {len(items)} frames, {len(plan)} calls, estimated ${est:.2f} "
          f"({len(runs)} runs; reps {args.reps})")
    for cam, run, T, truth, ex in items:
        print(f"   {cam:5s} {run['name'][-22:]:22s} turn {T}  truth [{truth[0]:.1f}, {truth[1]:.1f}]"
              + (f"  {ex['tag']} {'ALIGNED' if ex['aligned'] else 'centered'}"
                 f"{' STRATEGIC' if ex['strategic'] else ''}  loop point {ex['loop_point']}" if cam == "wrist" else ""))

    # ---- build every request first (catches rebuild problems before spending) ---
    built = {}
    for cam, run, T, truth, ex in items:
        key = (run["name"], T, cam)
        built[key] = {"replay": rebuild_request(L, types, run, T),
                      "front_only": rebuild_request(L, types, run, T, drop_wrist_in_last=True) if cam == "front" else None,
                      "frames": frames_for(run, T - 1)}
        n_img = L.n_images(built[key]["replay"])
        if n_img != 2:
            sys.exit(f"[error] rebuilt request {key} has {n_img} images (expected 2)")
    print(f"[check] {len(built)} requests rebuilt; each carries exactly 2 images")
    if args.dry:
        print("[dry-run] no API calls made")
        return
    if not os.environ.get("GEMINI_API_KEY"):
        sys.exit("[error] GEMINI_API_KEY not set.")
    if not args.yes:
        if input(f"Spend about ${est:.2f}? [y/N] ").strip().lower() != "y":
            sys.exit("stopped")

    out = os.path.join(args.runs_dir, datetime.now().strftime("point_replay_%Y%m%d_%H%M%S"))
    os.makedirs(os.path.join(out, "raw"), exist_ok=True)
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"],
                          http_options=types.HttpOptions(timeout=60000))
    decls = L.build_declarations(types, client)

    def loop_config(thinking_low=False, force_align=False):
        tk = {"include_thoughts": True}
        if thinking_low:
            tk["thinking_level"] = "LOW"
        fcc = (types.FunctionCallingConfig(mode="ANY", allowed_function_names=["align_to_point"])
               if force_align else types.FunctionCallingConfig(mode="AUTO"))
        return types.GenerateContentConfig(system_instruction=L.SYSTEM_INSTRUCTION,
                                           tools=[types.Tool(function_declarations=decls)],
                                           tool_config=types.ToolConfig(function_calling_config=fcc),
                                           thinking_config=types.ThinkingConfig(**tk))

    rows, tok = [], {"prompt": 0, "out": 0}
    hdr = ["camera", "run", "turn", "tag", "frame", "class", "condition", "rep", "tool", "y", "x",
           "truth_y", "truth_x", "err_y_steps", "err_x_steps", "err_px", "err_mm", "prompt_tokens",
           "logged_prompt_tokens", "fidelity", "thoughts_tokens", "latency_s", "note"]
    t_start = time.time()
    for i, (cam, run, T, truth, ex, c, rep) in enumerate(plan, 1):
        key = (run["name"], T, cam)
        b = built[key]
        fr = b["frames"]
        png = fr["front_png"] if cam == "front" else fr["wrist_png"]
        tool, y, x, note, usage, lat = "", None, None, "", {}, None
        t0 = time.perf_counter()
        try:
            if c in ("F1_native", "W1_native"):
                prompt = FP.FULL_PROMPT if cam == "front" else wrist_native_prompt
                text, lat, usage, err = FP.call_er2(client, png, prompt)
                if err:
                    raise RuntimeError(err)
                pt = FP.first_point(FP.extract_json(text, "["))
                tool = "json"
                if pt:
                    y, x = pt
                else:
                    note = "no point: " + text[:120].replace("\n", " ")
                raw_txt = text
            else:
                if c == "W3_fc_single":
                    contents = [types.Content(role="user", parts=[
                        types.Part.from_text(text=run["run"]["text_er2_sees"]["task_prompt"]),
                        types.Part.from_text(text=L.LABEL_WRIST),
                        types.Part.from_bytes(data=png, mime_type="image/png")])]
                    cfg = loop_config(force_align=True)
                else:
                    contents = b["front_only"] if c == "F3_front_only" else b["replay"]
                    cfg = loop_config(thinking_low=c.endswith("think_low"))
                resp = client.models.generate_content(model=L.MODEL_ID, contents=contents, config=cfg)
                lat = time.perf_counter() - t0
                um = resp.usage_metadata
                usage = {k: getattr(um, k, None) for k in ("prompt_token_count", "candidates_token_count",
                                                            "thoughts_token_count")}
                raw_txt = resp.model_dump_json(exclude_none=True)
                cand = resp.candidates[0].content if resp.candidates else None
                calls = [p.function_call for p in (cand.parts if cand and cand.parts else [])
                         if getattr(p, "function_call", None)]
                if calls:
                    fc = calls[0]
                    tool = fc.name
                    a = dict(fc.args or {})
                    want = "hover_above_point" if cam == "front" else "align_to_point"
                    if fc.name == want:
                        ky, kx = ("front_y", "front_x") if cam == "front" else ("wrist_y", "wrist_x")
                        y, x = float(a.get(ky)), float(a.get(kx))
                    else:
                        note = f"other tool {fc.name}"
                else:
                    tool = "none"
                    note = "no tool call"
        except Exception as e:
            note = f"ERROR {type(e).__name__}: {e}"
            raw_txt = note
        with open(os.path.join(out, "raw", f"{i:03d}_{cam}_{run['name'][-14:]}_t{T}_{c}_r{rep}.txt"), "w") as fh:
            fh.write(raw_txt if isinstance(raw_txt, str) else str(raw_txt))
        pt_tokens = usage.get("prompt_token_count")
        logged = logged_prompt_tokens(run, T) if c in ("F2_replay", "W2_replay") else None
        fid = "" if logged is None or pt_tokens is None else ("MATCH" if pt_tokens == logged else "MISMATCH")
        tok["prompt"] += pt_tokens or 0
        tok["out"] += (usage.get("candidates_token_count") or 0) + (usage.get("thoughts_token_count") or 0)
        ey = ex_ = epx = emm = None
        if y is not None:
            ey, ex_ = y - truth[0], x - truth[1]
            if cam == "front":
                u, v = x / 1000 * W, y / 1000 * H
                Pw = deproject.deproject_pixel(front_cam, u, v, 0.05)
                emm = 1000 * float(np.hypot(Pw[0] - 0.5, Pw[1] - 0.0)) if Pw is not None else None
                epx = math.hypot(ey / 1000 * H, ex_ / 1000 * W)
            else:
                epx = math.hypot(ey / 1000 * H, ex_ / 1000 * W)
                emm = epx * ex["mm_per_px"] if ex.get("mm_per_px") else None
        cls = "front" if cam == "front" else ("strategic" if ex["strategic"] else ("aligned" if ex["aligned"] else "centered"))
        row = dict(camera=cam, run=run["name"], turn=T, tag=ex.get("tag", ""), frame=fr["stem"], **{"class": cls},
                   condition=c, rep=rep, tool=tool, y=y, x=x, truth_y=truth[0], truth_x=truth[1],
                   err_y_steps=ey, err_x_steps=ex_, err_px=epx, err_mm=emm, prompt_tokens=pt_tokens,
                   logged_prompt_tokens=logged, fidelity=fid, thoughts_tokens=usage.get("thoughts_token_count"),
                   latency_s=lat, note=note)
        rows.append(row)
        print(f"[{i:3d}/{len(plan)}] {cam:5s} {run['name'][-10:]:10s} t{T} {cls:9s} {c:14s} r{rep} "
              f"-> {tool:18s} [{'' if y is None else f'{y:.0f}'}, {'' if x is None else f'{x:.0f}'}] "
              f"err {'' if emm is None else f'{emm:.2f} mm'} {fid} {note}")

    with open(os.path.join(out, "calls.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(hdr)
        for r in rows:
            w.writerow([f4(r[h]) if isinstance(r[h], (float, np.floating)) else r[h] for h in hdr])

    # ---- summary ---------------------------------------------------------------
    def stats(rs):
        pts = [r for r in rs if r["y"] is not None]
        if not pts:
            return {"n": len(rs), "n_point": 0}
        return {"n": len(rs), "n_point": len(pts),
                "mean_y": statistics.mean(r["y"] for r in pts), "mean_x": statistics.mean(r["x"] for r in pts),
                "mean_err_y_steps": statistics.mean(r["err_y_steps"] for r in pts),
                "mean_err_x_steps": statistics.mean(r["err_x_steps"] for r in pts),
                "mean_err_mm": statistics.mean(r["err_mm"] for r in pts if r["err_mm"] is not None)
                if any(r["err_mm"] is not None for r in pts) else None,
                "max_err_mm": max((r["err_mm"] for r in pts if r["err_mm"] is not None), default=None),
                "no_point": len(rs) - len(pts)}
    per_frame, pooled = {}, {}
    for r in rows:
        per_frame.setdefault(f"{r['run']}|t{r['turn']}|{r['camera']}|{r['condition']}", []).append(r)
        pooled.setdefault(f"{r['class']}|{r['condition']}", []).append(r)
    summ = {"script": os.path.basename(__file__), "runs": [r["name"] for r in runs], "reps": args.reps,
            "per_frame": {k: stats(v) for k, v in per_frame.items()},
            "pooled": {k: stats(v) for k, v in sorted(pooled.items())},
            "fidelity": {"match": sum(r["fidelity"] == "MATCH" for r in rows),
                         "mismatch": sum(r["fidelity"] == "MISMATCH" for r in rows)},
            "tokens": tok, "cost_usd": (tok["prompt"] * USD_IN + tok["out"] * USD_OUT) / 1e6,
            "wall_s": time.time() - t_start}
    with open(os.path.join(out, "summary.json"), "w") as fh:
        json.dump(summ, fh, indent=2)
    print("\n[pooled]  class|condition: n, points, mean error (steps y / x), mean / max mm")
    for k, s in summ["pooled"].items():
        if s.get("n_point"):
            print(f"  {k:28s} n {s['n']:2d} pts {s['n_point']:2d}  dy {s['mean_err_y_steps']:+6.1f}  "
                  f"dx {s['mean_err_x_steps']:+6.1f}  mean {s['mean_err_mm'] if s['mean_err_mm'] is None else round(s['mean_err_mm'], 2)} mm"
                  f"  max {s['max_err_mm'] if s['max_err_mm'] is None else round(s['max_err_mm'], 2)} mm")
        else:
            print(f"  {k:28s} n {s['n']:2d} no points")
    print(f"[fidelity] replay prompt tokens vs loop log: {summ['fidelity']}")
    print(f"[cost] ${summ['cost_usd']:.4f}  ({tok['prompt']} in, {tok['out']} out)  wall {summ['wall_s']:.0f} s")
    print(f"[done] {out}")


if __name__ == "__main__":
    main()
