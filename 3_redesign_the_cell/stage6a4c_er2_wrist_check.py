#!/usr/bin/env python3
"""stage6a4c_er2_wrist_check.py - perception-only ER 2 check of WRIST-camera frames.

Copy of stage6a4_er2_hover_check_v2.py (unchanged there), adapted to read a
stage6a4c_wrist_capture.py run folder instead of a list of PNGs. Same call style
(single-turn, image then text, no thinking config), same JSON extraction, same
judge wording, so the front-camera baseline below is the 6A4 v2 test verbatim.

QUESTION: with the gripper's shadow making the cube top black at hover, can ER 2
judge "directly above" from the wrist camera, including the 30 mm near-miss it
accepted 12/12 from the front camera in 6A4b? Does a one-sentence lighting note
change that? Shadowed-frame BASELINE: the wrist light is the next, separate change.

FRAMES: every capture in the run's summary.json (default: home, ready, five hovers).
TRUTH per frame (the 6A4b criterion): above = horizontal TCP offset from the cube
center <= 10 mm. hover (0,0) is above; the 30 mm offsets are not; home and ready are
negative controls (not above). Truth is scored in OUR logs only.

PROMPTS (each call is independent: no shared history):
  wrist_plain   WRIST_CONTEXT + judge                 wrist frame  (baseline)
  wrist_shadow  WRIST_CONTEXT + SHADOW_NOTE + judge   wrist frame  (the one change)
  wrist_point   WRIST_CONTEXT + point (top-face center) wrist frame (a measured number:
                ER 2's point vs the projected top-face center, px and mm)
  front_ctx     6A4 v2 judge_ctx, verbatim            front frame  (same-day baseline,
                same poses: does the wrist view beat the front view at 30 mm?)
WRIST_CONTEXT's [y, x] for the point below the fingertips is computed from the
capture run (median hover TCP pixel, rounded to ER 2 units) and logged in
summary.json; for wrist_capture_20261125_160125 it is [500, 732].

Outputs (runs/er2wrist_<timestamp>/):
  calls.csv     one row per call (latency 4 dp, tokens, model_version, answer, score)
  scores.csv    per frame x prompt: truth, n true / false / unparsed, n correct;
                for wrist_point: median error px and mm
  raw/          full response text of every call
  annotated/    each wrist frame with every point answer (yellow), the projected
                top-face center (cyan +) and the TCP pixel (green x)
  summary.json  settings, exact prompt texts, all parsed results
"""

import argparse
import csv
import json
import math
import re
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

from google import genai
from google.genai import types
from PIL import Image, ImageDraw

MODEL = "gemini-robotics-er-2-preview"
TRUTH_TOL_MM = 10.0
W, H = 1280, 720

# --- 6A4 v2 text, verbatim ----------------------------------------------------
JUDGE = (
    "Is the robot's gripper hovering directly above the red cube, "
    "positioned so that it could descend straight down and grasp it? "
    'Answer as JSON: {"above_cube": true or false, '
    '"confidence": "high" or "medium" or "low", '
    '"reason": "<one sentence>"}'
)
CAMERA_CONTEXT = (
    "About the camera: it is fixed in front of the robot and above the floor, "
    "looking down at the scene at an angle, not straight down. Because of this "
    "angle, a point higher above the floor appears higher in the image than a "
    "point directly beneath it on the floor. For example, a gripper hovering "
    "about 10 cm directly above an object on the floor appears somewhat above "
    "that object in the image, in about the same column. "
)

# --- NEW 6A4c text (agreed 2026-11-26) ------------------------------------------
WRIST_CONTEXT_TMPL = (
    "About the camera: it is mounted on the robot's hand and moves with it. It looks "
    "straight down, parallel to the gripper's fingers, from beside the gripper, so the "
    "gripper itself is mostly out of view; part of a finger may show at the right edge "
    "of the image. The point on a surface directly below the fingertips appears at "
    "about [{y}, {x}] in the image ([y, x], 0-1000) when the fingertips are 10 cm above "
    "that surface; when the gripper is higher above the surface, that point appears "
    "closer to the center of the image, on the same row. "
)
SHADOW_NOTE = (
    "Lighting: the scene is lit from above, so when the gripper is above an object, "
    "the gripper's shadow can make the object look dark or black in this camera's image. "
)
POINT = (
    "Point to the center of the top face of the red cube. "
    'Answer as a JSON list in the format [{"point": [y, x], "label": <label>}], '
    "with points as [y, x] normalized to 0-1000. If you cannot find it, answer []."
)

PROMPT_NAMES = ["wrist_plain", "wrist_shadow", "wrist_point", "front_ctx"]


def build_prompts(tcp_yx):
    ctx = WRIST_CONTEXT_TMPL.format(y=tcp_yx[0], x=tcp_yx[1])
    return {"wrist_plain": ctx + JUDGE,
            "wrist_shadow": ctx + SHADOW_NOTE + JUDGE,
            "wrist_point": ctx + POINT,
            "front_ctx": CAMERA_CONTEXT + JUDGE}


def camera_of(pname):
    return "front" if pname == "front_ctx" else "wrist"


def extract_json(text, opener):
    """6A4 v2, unchanged."""
    closer = "]" if opener == "[" else "}"
    cleaned = re.sub(r"```(?:json)?", "", text)
    start, end = cleaned.find(opener), cleaned.rfind(closer)
    if start == -1 or end <= start:
        return None
    try:
        return json.loads(cleaned[start:end + 1])
    except json.JSONDecodeError:
        return None


def call_er2(client, png_bytes, prompt):
    """6A4 v2 call, plus model_version in the returned usage dict."""
    t0 = time.monotonic()
    try:
        resp = client.models.generate_content(
            model=MODEL,
            contents=[types.Part.from_bytes(data=png_bytes, mime_type="image/png"), prompt])
    except Exception as exc:
        return "", time.monotonic() - t0, {}, f"{type(exc).__name__}: {exc}"
    latency = time.monotonic() - t0
    um = getattr(resp, "usage_metadata", None)
    usage = {k: getattr(um, k, None) for k in
             ("prompt_token_count", "candidates_token_count", "thoughts_token_count")}
    usage["model_version"] = getattr(resp, "model_version", None)
    return (resp.text or ""), latency, usage, ""


def first_point(parsed):
    if isinstance(parsed, list):
        for p in parsed:
            if isinstance(p, dict) and "point" in p:
                try:
                    return [float(p["point"][0]), float(p["point"][1])]
                except (TypeError, ValueError, IndexError):
                    pass
    return None


def yx_to_uv(yx):
    return yx[1] / 1000 * W, yx[0] / 1000 * H


def annotate(frame_path, points, center_uv, tcp_uv, out_path):
    img = Image.open(frame_path).convert("RGB")
    d = ImageDraw.Draw(img)
    s = 12
    u, v = center_uv
    d.line([(u - s, v), (u + s, v)], fill=(0, 255, 255), width=2)
    d.line([(u, v - s), (u, v + s)], fill=(0, 255, 255), width=2)
    u, v = tcp_uv
    d.line([(u - s, v - s), (u + s, v + s)], fill=(0, 255, 0), width=2)
    d.line([(u - s, v + s), (u + s, v - s)], fill=(0, 255, 0), width=2)
    for yx in points:
        pu, pv = yx_to_uv(yx)
        d.ellipse([pu - 6, pv - 6, pu + 6, pv + 6], outline=(255, 255, 0), width=2)
    img.save(out_path)


def main():
    ap = argparse.ArgumentParser(description="Perception-only ER 2 check of wrist frames.")
    ap.add_argument("capture_run", type=Path, help="runs/wrist_capture_<ts> folder")
    ap.add_argument("--repeats", type=int, default=5)
    ap.add_argument("--prompts", nargs="+", default=PROMPT_NAMES, choices=PROMPT_NAMES)
    ap.add_argument("--tags", nargs="+", default=None,
                    help="capture tags to check (default: all in summary.json)")
    args = ap.parse_args()

    cap = json.loads((args.capture_run / "summary.json").read_text())
    caps = [c for c in cap["captures"] if "proj" in c]
    if args.tags:
        caps = [c for c in caps if c["tag"] in args.tags]
    if not caps:
        sys.exit("no usable captures found")
    for c in caps:
        for cam in {camera_of(p) for p in args.prompts}:
            f = args.capture_run / "frames" / f"{c['tag']}_{cam}.png"
            if not f.is_file():
                sys.exit(f"frame not found: {f}")

    hover_tcp = [c["proj"]["tcp_pixel_uv"] for c in caps if c["tag"].startswith("hover")]
    if not hover_tcp:
        hover_tcp = [c["proj"]["tcp_pixel_uv"] for c in cap["captures"]
                     if "proj" in c and c["tag"].startswith("hover")]
    tu = statistics.median(p[0] for p in hover_tcp)
    tv = statistics.median(p[1] for p in hover_tcp)
    tcp_yx = [round(tv / H * 1000), round(tu / W * 1000)]
    prompts = build_prompts(tcp_yx)

    out = Path("runs") / f"er2wrist_{datetime.now():%Y%m%d_%H%M%S}"
    (out / "raw").mkdir(parents=True)
    (out / "annotated").mkdir()

    client = genai.Client()
    n_calls = len(caps) * len(args.prompts) * args.repeats
    print(f"{MODEL}: {len(caps)} frames x {len(args.prompts)} prompts x {args.repeats} "
          f"repeats = {n_calls} calls -> {out}")
    print(f"wrist context TCP point [y, x] = {tcp_yx} (from {args.capture_run.name})")

    results = []
    with open(out / "calls.csv", "w", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(["tag", "camera", "prompt", "repeat", "truth_above", "latency_s", "in_tok",
                     "out_tok", "think_tok", "model_version", "above_cube", "confidence",
                     "correct", "point_yx", "point_err_px", "point_err_mm", "answer", "error"])
        for c in caps:
            truth = c["truth"]["horizontal_offset_mm"] <= TRUTH_TOL_MM
            cu, cv = c["proj"]["cube_top_center_uv"]
            mmpx = c["proj"]["mm_per_px_at_cube_top"]
            for pname in args.prompts:
                cam = camera_of(pname)
                frame = args.capture_run / "frames" / f"{c['tag']}_{cam}.png"
                png = frame.read_bytes()
                for rep in range(1, args.repeats + 1):
                    text, lat, usage, err = call_er2(client, png, prompts[pname])
                    (out / "raw" / f"{c['tag']}__{pname}__{rep}.txt").write_text(
                        text if not err else f"ERROR: {err}\n{text}")
                    above = conf = correct = pt = epx = emm = None
                    if pname == "wrist_point":
                        parsed = extract_json(text, "[")
                        pt = first_point(parsed)
                        answer = json.dumps(parsed) if parsed is not None else "UNPARSED"
                        if pt is not None:
                            pu, pv = yx_to_uv(pt)
                            epx = math.hypot(pu - cu, pv - cv)
                            emm = epx * mmpx
                    else:
                        parsed = extract_json(text, "{")
                        if isinstance(parsed, dict):
                            above = parsed.get("above_cube")
                            conf = parsed.get("confidence")
                            answer = str(parsed.get("reason", ""))
                            if isinstance(above, bool):
                                correct = above == truth
                        else:
                            answer = "UNPARSED"
                    wr.writerow([c["tag"], cam, pname, rep, truth, f"{lat:.4f}",
                                 usage.get("prompt_token_count"), usage.get("candidates_token_count"),
                                 usage.get("thoughts_token_count"), usage.get("model_version"),
                                 "" if above is None else above, conf or "",
                                 "" if correct is None else correct,
                                 json.dumps(pt) if pt else "",
                                 "" if epx is None else f"{epx:.4f}",
                                 "" if emm is None else f"{emm:.4f}", answer, err])
                    fh.flush()
                    results.append(dict(tag=c["tag"], camera=cam, prompt=pname, repeat=rep,
                                        truth_above=truth, latency_s=lat, usage=usage,
                                        parsed=parsed, above_cube=above, correct=correct,
                                        point_yx=pt, point_err_px=epx, point_err_mm=emm,
                                        text=text, error=err))
                    shown = ("ERROR " + err) if err else (
                        f"point {pt} err {epx:.1f} px" if pname == "wrist_point" and epx is not None
                        else f"above={above} ({'ok' if correct else 'WRONG' if correct is False else '?'}) "
                             f"{answer[:70]}")
                    print(f"  {c['tag']:20s} {pname:12s} #{rep}  {lat:5.2f} s  {shown}")

    # annotated wrist frames (point answers)
    if "wrist_point" in args.prompts:
        for c in caps:
            pts = [r["point_yx"] for r in results
                   if r["tag"] == c["tag"] and r["prompt"] == "wrist_point" and r["point_yx"]]
            annotate(args.capture_run / "frames" / f"{c['tag']}_wrist.png", pts,
                     c["proj"]["cube_top_center_uv"], c["proj"]["tcp_pixel_uv"],
                     out / "annotated" / f"{c['tag']}_wrist_points.png")

    # scores
    rows = []
    for c in caps:
        for pname in args.prompts:
            rs = [r for r in results if r["tag"] == c["tag"] and r["prompt"] == pname]
            row = {"tag": c["tag"], "prompt": pname, "truth_above": rs[0]["truth_above"],
                   "true_offset_mm": round(c["truth"]["horizontal_offset_mm"], 4), "n": len(rs)}
            if pname == "wrist_point":
                e = [r["point_err_px"] for r in rs if r["point_err_px"] is not None]
                em = [r["point_err_mm"] for r in rs if r["point_err_mm"] is not None]
                row.update(n_points=len(e),
                           median_err_px=round(statistics.median(e), 4) if e else "",
                           median_err_mm=round(statistics.median(em), 4) if em else "")
            else:
                row.update(n_true=sum(r["above_cube"] is True for r in rs),
                           n_false=sum(r["above_cube"] is False for r in rs),
                           n_unparsed=sum(not isinstance(r["above_cube"], bool) for r in rs),
                           n_correct=sum(r["correct"] is True for r in rs))
            rows.append(row)
    keys = ["tag", "prompt", "truth_above", "true_offset_mm", "n", "n_true", "n_false",
            "n_unparsed", "n_correct", "n_points", "median_err_px", "median_err_mm"]
    with open(out / "scores.csv", "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=keys)
        wr.writeheader()
        for r in rows:
            wr.writerow({k: r.get(k, "") for k in keys})

    summary = dict(model=MODEL, created=datetime.now().isoformat(timespec="seconds"),
                   capture_run=str(args.capture_run), tcp_point_yx=tcp_yx,
                   truth_tol_mm=TRUTH_TOL_MM, repeats=args.repeats,
                   prompts={k: prompts[k] for k in args.prompts},
                   frames=[c["tag"] for c in caps], scores=rows, results=results)
    (out / "summary.json").write_text(json.dumps(summary, indent=2, default=str))

    print("\nRecap (judge prompts: correct / n; wrist_point: median error)")
    print(f"  {'frame':20s} {'truth':6s} " + " ".join(f"{p:>13s}" for p in args.prompts))
    for c in caps:
        cells = []
        for pname in args.prompts:
            r = next(x for x in rows if x["tag"] == c["tag"] and x["prompt"] == pname)
            cells.append(f"{r['median_err_mm']} mm" if pname == "wrist_point" and r["median_err_mm"] != ""
                         else ("no pts" if pname == "wrist_point" else f"{r['n_correct']}/{r['n']}"))
        truth = "above" if rows and next(x for x in rows if x["tag"] == c["tag"])["truth_above"] else "not"
        print(f"  {c['tag']:20s} {truth:6s} " + " ".join(f"{x:>13s}" for x in cells))
    print(f"\nDone. See {out}/scores.csv, calls.csv and annotated/")


if __name__ == "__main__":
    main()
