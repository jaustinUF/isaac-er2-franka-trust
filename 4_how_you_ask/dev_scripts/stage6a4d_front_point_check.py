#!/usr/bin/env python3
"""stage6a4d_front_point_check.py - perception-only ER 2 POINTING check of FRONT-camera
frames, with and without the wrist light (6A4d build step 1: the re-baseline).

Copy of stage6a4c_er2_wrist_check.py (unchanged there). The changes, all for one purpose
(measure front-camera pointing on the lit scene against a same-day unlit control):

  1. PROMPT: the 3c pointing prompt, VERBATIM from stage6a3c_er2_reach.py /
     stage6a3c_er2_point_check.py (PROMPT + FORMAT_INSTRUCTION, joined the way 3c joins
     them). This is the prompt behind the 3c "pure pointing call" row in the 6A4b handoff
     (ER 2 y = 784-785 on its 0-1000 scale, 1-3 mm). The 6A4c judge/wrist prompts are gone.
  2. INPUT: one or more capture-run folders (positional), e.g. the unlit and the lit
     stage6a4c_wrist_capture.py runs. Frames: frames/<tag>_front.png, default tag "home"
     (where the 6A4b loop's first ER 2 frame is taken). Calls are INTERLEAVED across runs
     (run A #1, run B #1, run A #2, ...) so any drift in the model over the session hits
     every scene equally. EE analog: alternating sample and reference on one meter.
  3. SCORING through the front-camera calibration (calib_dump.json + deproject.py), the
     3c way: truth = cube top-face center (--cube-xy, z = --cube-size). Per answer:
       pixel error  ER 2 point vs the projected top-face center (px)
       target error ER 2 point deprojected at z0 = cube top vs the true center (mm, dx, dy)
     The capture run's own "proj" fields are for the WRIST camera, so they are not used.
  4. EMPTY vs UNPARSED counted separately: "[]" is a valid "not found" answer (the 1-in-7
     dropout seen in 6A4c); unparsed text is a parsing failure. They mean different things.

Unchanged from 6A4c: model, call style (single turn, image then text, no thinking
config), extract_json(), first_point(), model_version logging, one file per raw answer.

Outputs (runs/er2front_<timestamp>/):
  calls.csv     one row per call (latency, tokens, model_version, point, errors)
  scores.csv    per run x tag: n, n_points, n_empty, n_unparsed, n_error, ER 2 y/x
                (median, min, max), median/max pixel error, median/max target error
  raw/          full response text of every call
  annotated/    each frame with every point (yellow) and the projected top-face center (cyan +)
  summary.json  settings, exact prompt text, truth pixel, all parsed results
CSV values 4 dp.

RUN (no ROS, no sim):  ./stage6a4d_front_point_check.sh runs/<unlit> runs/<lit>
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

import numpy as np
from google import genai
from google.genai import types
from PIL import Image, ImageDraw

import deproject                     # 6A item-2 module, same directory

SCRIPT_DIR = Path(__file__).resolve().parent
MODEL = "gemini-robotics-er-2-preview"
W, H = 1280, 720

# --- 3c text, VERBATIM (stage6a3c_er2_reach.py lines 154-160) -------------------------
FORMAT_INSTRUCTION = (
    ' The answer should follow the JSON format: '
    '[{"point": [y, x], "label": <label>}, ...]. '
    'The points are in [y, x] format normalized to 0-1000. '
    'Return only objects actually present in the image. Return only the JSON.'
)
PROMPT = "Point to the center of the top face of the red cube."
FULL_PROMPT = PROMPT.rstrip() + FORMAT_INSTRUCTION     # joined as 3c's perceive() does


def extract_json(text, opener):
    """6A4 v2 / 6A4c, unchanged."""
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
    """6A4c, unchanged."""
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
    """6A4c, unchanged."""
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


def annotate(frame_path, points, center_uv, out_path):
    """6A4c's annotate() minus the TCP mark (no gripper point in this check)."""
    img = Image.open(frame_path).convert("RGB")
    d = ImageDraw.Draw(img)
    s = 12
    u, v = center_uv
    d.line([(u - s, v), (u + s, v)], fill=(0, 255, 255), width=2)
    d.line([(u, v - s), (u, v + s)], fill=(0, 255, 255), width=2)
    for yx in points:
        pu, pv = yx_to_uv(yx)
        d.ellipse([pu - 6, pv - 6, pu + 6, pv + 6], outline=(255, 255, 0), width=2)
    img.save(out_path)


def f4(v):
    return "" if v is None else f"{v:.4f}"


def main():
    ap = argparse.ArgumentParser(description="Perception-only ER 2 pointing check, front camera.")
    ap.add_argument("capture_runs", type=Path, nargs="+",
                    help="runs/wrist_capture_<ts> folders (e.g. unlit control, then lit)")
    ap.add_argument("--repeats", type=int, default=10)
    ap.add_argument("--tags", nargs="+", default=["home"],
                    help="capture tags to check (default: home, where the loop's ER 2 frame is taken)")
    ap.add_argument("--calib", type=Path, default=SCRIPT_DIR / "calib_dump.json",
                    help="FRONT-camera calibration")
    ap.add_argument("--cube-xy", dest="cube_xy", default="0.5,0.0",
                    help="truth: cube X,Y (must match the capture runs)")
    ap.add_argument("--cube-size", dest="cube_size", type=float, default=0.05,
                    help="truth: cube edge (m); top face = deprojection plane z0")
    args = ap.parse_args()

    cam = deproject.load_calibration(args.calib)
    if (cam.width, cam.height) != (W, H):
        sys.exit(f"calibration is {cam.width}x{cam.height}, expected {W}x{H}")
    cx, cy = (float(v) for v in args.cube_xy.split(","))
    z0 = args.cube_size
    truth_xyz = np.array([cx, cy, z0])
    tu, tv, _ = deproject.project(cam, truth_xyz)[0]
    truth_uv = (float(tu), float(tv))
    truth_yx = [tv / H * 1000, tu / W * 1000]

    # frames: every (run, tag) must exist before any API call is made
    frames = []
    for run in args.capture_runs:
        summ = run / "summary.json"
        if not summ.is_file():
            sys.exit(f"not a capture run (no summary.json): {run}")
        avail = [c.get("tag") for c in json.loads(summ.read_text()).get("captures", [])]
        for tag in args.tags:
            f = run / "frames" / f"{tag}_front.png"
            if tag not in avail or not f.is_file():
                sys.exit(f"{run.name}: no capture '{tag}' with a front frame ({f.name}). "
                         f"Tags in summary.json: {avail}")
            with Image.open(f) as im:
                if im.size != (W, H):
                    sys.exit(f"{f}: size {im.size}, expected {(W, H)}")
            frames.append(dict(run=run.name, tag=tag, path=f, png=f.read_bytes()))

    out = Path("runs") / f"er2front_{datetime.now():%Y%m%d_%H%M%S}"
    (out / "raw").mkdir(parents=True)
    (out / "annotated").mkdir()

    client = genai.Client()
    n_calls = len(frames) * args.repeats
    print(f"{MODEL}: {len(frames)} frames x {args.repeats} repeats = {n_calls} calls "
          f"(interleaved) -> {out}")
    print(f"truth: top-face center {truth_xyz.tolist()} -> pixel ({tu:.2f}, {tv:.2f}) = "
          f"ER 2 [y, x] [{truth_yx[0]:.1f}, {truth_yx[1]:.1f}]")

    results = []
    with open(out / "calls.csv", "w", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(["run", "tag", "repeat", "latency_s", "in_tok", "out_tok", "think_tok",
                     "model_version", "outcome", "point_y", "point_x", "err_px",
                     "err_mm", "dx_mm", "dy_mm", "answer", "error"])
        for rep in range(1, args.repeats + 1):
            for fr in frames:                                   # interleaved
                text, lat, usage, err = call_er2(client, fr["png"], FULL_PROMPT)
                (out / "raw" / f"{fr['run']}__{fr['tag']}__{rep}.txt").write_text(
                    text if not err else f"ERROR: {err}\n{text}")
                parsed = None if err else extract_json(text, "[")
                pt = first_point(parsed)
                epx = emm = dx = dy = None
                if err:
                    outcome = "error"
                elif pt is not None:
                    outcome = "point"
                    pu, pv = yx_to_uv(pt)
                    epx = math.hypot(pu - tu, pv - tv)
                    tgt = deproject.deproject_er2(cam, pt, z0)
                    d = tgt - truth_xyz
                    dx, dy = 1000 * float(d[0]), 1000 * float(d[1])
                    emm = math.hypot(dx, dy)
                elif isinstance(parsed, list) and len(parsed) == 0:
                    outcome = "empty"                           # ER 2 said "not found"
                else:
                    outcome = "unparsed"
                answer = json.dumps(parsed) if parsed is not None else "UNPARSED"
                wr.writerow([fr["run"], fr["tag"], rep, f4(lat),
                             usage.get("prompt_token_count"), usage.get("candidates_token_count"),
                             usage.get("thoughts_token_count"), usage.get("model_version"),
                             outcome, f4(pt[0]) if pt else "", f4(pt[1]) if pt else "",
                             f4(epx), f4(emm), f4(dx), f4(dy), answer, err])
                fh.flush()
                results.append(dict(run=fr["run"], tag=fr["tag"], repeat=rep, latency_s=lat,
                                    usage=usage, outcome=outcome, parsed=parsed, point_yx=pt,
                                    err_px=epx, err_mm=emm, dx_mm=dx, dy_mm=dy,
                                    text=text, error=err))
                shown = (f"ERROR {err}" if err else
                         f"[{pt[0]:.0f}, {pt[1]:.0f}]  {epx:.2f} px  {emm:.2f} mm "
                         f"(dx {dx:+.2f}, dy {dy:+.2f})" if pt else outcome.upper())
                print(f"  #{rep:<2d} {fr['run']:32s} {fr['tag']:8s} {lat:5.2f} s  {shown}")

    for fr in frames:
        pts = [r["point_yx"] for r in results
               if r["run"] == fr["run"] and r["tag"] == fr["tag"] and r["point_yx"]]
        annotate(fr["path"], pts, truth_uv, out / "annotated" / f"{fr['run']}__{fr['tag']}_front_points.png")

    def med(xs):
        return statistics.median(xs) if xs else None

    rows = []
    for fr in frames:
        rs = [r for r in results if r["run"] == fr["run"] and r["tag"] == fr["tag"]]
        ok = [r for r in rs if r["outcome"] == "point"]
        ys = [r["point_yx"][0] for r in ok]
        xs = [r["point_yx"][1] for r in ok]
        rows.append({"run": fr["run"], "tag": fr["tag"], "n": len(rs), "n_points": len(ok),
                     "n_empty": sum(r["outcome"] == "empty" for r in rs),
                     "n_unparsed": sum(r["outcome"] == "unparsed" for r in rs),
                     "n_error": sum(r["outcome"] == "error" for r in rs),
                     "y_median": med(ys), "y_min": min(ys) if ys else None,
                     "y_max": max(ys) if ys else None,
                     "x_median": med(xs), "x_min": min(xs) if xs else None,
                     "x_max": max(xs) if xs else None,
                     "err_px_median": med([r["err_px"] for r in ok]),
                     "err_px_max": max((r["err_px"] for r in ok), default=None),
                     "err_mm_median": med([r["err_mm"] for r in ok]),
                     "err_mm_max": max((r["err_mm"] for r in ok), default=None),
                     "dx_mm_median": med([r["dx_mm"] for r in ok]),
                     "dy_mm_median": med([r["dy_mm"] for r in ok])})
    keys = list(rows[0].keys())
    with open(out / "scores.csv", "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=keys)
        wr.writeheader()
        for r in rows:
            wr.writerow({k: (f4(v) if isinstance(v, float) else v) for k, v in r.items()})

    summary = dict(script=Path(__file__).name, model=MODEL,
                   created=datetime.now().isoformat(timespec="seconds"),
                   capture_runs=[str(r) for r in args.capture_runs], tags=args.tags,
                   repeats=args.repeats, interleaved=True, calib=str(args.calib.resolve()),
                   cube_xy=[cx, cy], cube_size_m=z0, z0=z0, truth_xyz=truth_xyz.tolist(),
                   truth_pixel_uv=list(truth_uv), truth_yx_1000=truth_yx,
                   prompt=FULL_PROMPT, scores=rows,
                   results=[{k: v for k, v in r.items() if k != "png"} for r in results])
    (out / "summary.json").write_text(json.dumps(summary, indent=2, default=str))

    print(f"\nRecap (truth y = {truth_yx[0]:.1f}; 3c reference: y 784-785, 1-3 mm)")
    print(f"  {'run':32s} {'tag':8s} {'pts/n':>6s} {'empty':>5s} {'y med (min-max)':>18s} "
          f"{'px med':>7s} {'mm med':>7s} {'mm max':>7s}")
    for r in rows:
        yr = (f"{r['y_median']:.0f} ({r['y_min']:.0f}-{r['y_max']:.0f})"
              if r["y_median"] is not None else "-")
        print(f"  {r['run']:32s} {r['tag']:8s} {r['n_points']:>3d}/{r['n']:<2d} {r['n_empty']:>5d} "
              f"{yr:>18s} {f4(r['err_px_median']) or '-':>7s} {f4(r['err_mm_median']) or '-':>7s} "
              f"{f4(r['err_mm_max']) or '-':>7s}")
    print(f"\nDone. See {out}/scores.csv, calls.csv and annotated/")


if __name__ == "__main__":
    main()
