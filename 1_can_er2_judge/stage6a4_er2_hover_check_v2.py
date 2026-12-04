#!/usr/bin/env python3
"""stage6a4_er2_hover_check_v2.py - perception-only ER 2 check of post-hover frames.

CHANGE FROM v1 (one change): adds the prompt "judge_ctx" = the v1 judge prompt
with a CAMERA_CONTEXT paragraph in front of it, describing the camera's
oblique view (information about the setup, not about any particular frame).
v1 result: perception passed, but judge got 2/6 hover answers right; on the
(0.50, 0) frame ER 2 said "not above" because "the gripper is further up in
the image" - reading image height as horizontal offset.
Defaults changed to match the test: --prompts judge judge_ctx (the unchanged
judge re-runs alongside, as a same-day baseline), --repeats 5 (v1's +0.30
frame flipped between answers, so 3 was too few). describe/point still
available via --prompts. Output folder: runs/er2hover_v2_<timestamp>/.

Stage 6A4, pre-design check. At the hover pose (TCP 0.10 m above the 5 cm cube)
the gripper shadows the cube's top face; in the saved frames the cube looks
black. Question: what does ER 2 "see"? Can it still
  (a) notice the cube at all,
  (b) point to the cube and to the gripper tip,
  (c) judge that the gripper is hovering above the cube?

No motion, no ROS: reads saved PNG frames from disk and calls ER 2.
For each frame, three INDEPENDENT single-turn prompts (no shared history,
so one answer can't prime another):
  describe : open question - what is on the floor below/near the gripper.
             Never mentions a cube; the unprimed test of (a).
  point    : point to the red cube and to the gripper tip (JSON points).
  judge    : is the gripper hovering directly above the red cube? (JSON).
Each prompt is repeated --repeats times (v1 default 3; v2 default 5) to see consistency.

Include at least one NEGATIVE CONTROL frame (gripper NOT above the cube, e.g.
the pre-move frame of a 3c run). A judge that always answers "yes" would pass
the hover frames too; only a control can catch that.

Reference (3c, unshadowed cube, same camera): ER 2 pointed at the cube top at
[785, 500] for cube (0.50, 0) and [784, 601] for (0.50, +0.30), as [y, x] 0-1000.

Outputs (runs/er2hover_v2_<timestamp>/):
  calls.csv     one row per call (latency 4 dp, tokens, parsed answer)
  raw/          full response text of every call
  annotated/    each frame with every 'point' answer drawn on it
                (yellow = cube, magenta = gripper tip, white = other label)
  summary.json  settings and all parsed results
"""

import argparse
import csv
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

from google import genai
from google.genai import types
from PIL import Image, ImageDraw

MODEL = "gemini-robotics-er-2-preview"

PROMPTS = {
    "describe": (
        "Describe what is on the floor directly below and near the robot's "
        "gripper. List each object you see there, with its color and shape. "
        "Answer in two or three sentences."
    ),
    "point": (
        "Point to the red cube and to the tip of the robot gripper's fingers. "
        "Answer as a JSON list in the format "
        '[{"point": [y, x], "label": <label>}], with points as [y, x] '
        'normalized to 0-1000. Use the labels "red cube" and "gripper tip". '
        "If you cannot find one of them, leave it out."
    ),
    "judge": (
        "Is the robot's gripper hovering directly above the red cube, "
        "positioned so that it could descend straight down and grasp it? "
        'Answer as JSON: {"above_cube": true or false, '
        '"confidence": "high" or "medium" or "low", '
        '"reason": "<one sentence>"}'
    ),
}

# v2: camera description, placed in front of the judge question.
CAMERA_CONTEXT = (
    "About the camera: it is fixed in front of the robot and above the floor, "
    "looking down at the scene at an angle, not straight down. Because of this "
    "angle, a point higher above the floor appears higher in the image than a "
    "point directly beneath it on the floor. For example, a gripper hovering "
    "about 10 cm directly above an object on the floor appears somewhat above "
    "that object in the image, in about the same column. "
)
PROMPTS["judge_ctx"] = CAMERA_CONTEXT + PROMPTS["judge"]

EXPECT = {"point": "[", "judge": "{", "judge_ctx": "{"}   # JSON shape per prompt
DEFAULT_PROMPTS = ["judge", "judge_ctx"]


def extract_json(text, opener):
    """First JSON value starting with `opener` ('[' or '{') in text, else None.
    ER 2 is a thinking model: the JSON may be fenced or wrapped in prose."""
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
    """One single-turn call. Returns (text, latency_s, usage dict, error)."""
    t0 = time.monotonic()
    try:
        resp = client.models.generate_content(
            model=MODEL,
            contents=[types.Part.from_bytes(data=png_bytes, mime_type="image/png"),
                      prompt])
    except Exception as exc:                      # log and carry on
        return "", time.monotonic() - t0, {}, f"{type(exc).__name__}: {exc}"
    latency = time.monotonic() - t0
    um = getattr(resp, "usage_metadata", None)
    usage = {k: getattr(um, k, None) for k in
             ("prompt_token_count", "candidates_token_count", "thoughts_token_count")}
    return (resp.text or ""), latency, usage, ""


def points_by_label(points):
    """Split a parsed point list into (cube [y,x] or None, tip [y,x] or None, others)."""
    cube = tip = None
    others = []
    for p in points if isinstance(points, list) else []:
        if not isinstance(p, dict) or "point" not in p:
            continue
        label = str(p.get("label", "")).lower()
        if "cube" in label and cube is None:
            cube = p["point"]
        elif ("gripper" in label or "tip" in label) and tip is None:
            tip = p["point"]
        else:
            others.append(p)
    return cube, tip, others


def annotate(frame_path, point_answers, out_path):
    """Draw every 'point' answer for one frame (0-1000 [y,x] -> pixels)."""
    img = Image.open(frame_path).convert("RGB")
    w, h = img.size
    draw = ImageDraw.Draw(img)
    for pts in point_answers:
        for p in pts if isinstance(pts, list) else []:
            if not isinstance(p, dict) or "point" not in p:
                continue
            try:
                y, x = float(p["point"][0]), float(p["point"][1])
            except (TypeError, ValueError, IndexError):
                continue
            px, py = x / 1000 * w, y / 1000 * h
            label = str(p.get("label", ""))
            color = ("yellow" if "cube" in label.lower() else
                     "magenta" if ("gripper" in label.lower() or "tip" in label.lower())
                     else "white")
            draw.ellipse([px - 6, py - 6, px + 6, py + 6], outline=color, width=2)
            draw.text((px + 9, py - 7), label, fill=color)
    img.save(out_path)


def main():
    ap = argparse.ArgumentParser(description="Perception-only ER 2 check of hover frames.")
    ap.add_argument("frames", nargs="+", type=Path, help="PNG frames to check")
    ap.add_argument("--repeats", type=int, default=5, help="calls per prompt per frame")
    ap.add_argument("--prompts", nargs="+", default=DEFAULT_PROMPTS, choices=list(PROMPTS))
    args = ap.parse_args()

    for f in args.frames:
        if not f.is_file():
            sys.exit(f"frame not found: {f}")

    out = Path("runs") / f"er2hover_v2_{datetime.now():%Y%m%d_%H%M%S}"
    (out / "raw").mkdir(parents=True)
    (out / "annotated").mkdir()

    client = genai.Client()                       # reads GEMINI_API_KEY
    results = []
    n_calls = len(args.frames) * len(args.prompts) * args.repeats
    print(f"{MODEL}: {len(args.frames)} frames x {len(args.prompts)} prompts x "
          f"{args.repeats} repeats = {n_calls} calls -> {out}")

    with open(out / "calls.csv", "w", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(["frame", "prompt", "repeat", "latency_s", "in_tok", "out_tok",
                     "think_tok", "cube_yx", "tip_yx", "above_cube", "confidence",
                     "answer", "error"])
        for frame in args.frames:
            png = frame.read_bytes()
            for pname in args.prompts:
                for rep in range(1, args.repeats + 1):
                    text, lat, usage, err = call_er2(client, png, PROMPTS[pname])
                    (out / "raw" / f"{frame.stem}__{pname}__{rep}.txt").write_text(
                        text if not err else f"ERROR: {err}\n{text}")
                    parsed = extract_json(text, EXPECT[pname]) if pname in EXPECT else None
                    cube = tip = above = conf = None
                    answer = ""
                    if pname == "describe":
                        answer = " ".join(text.split())
                    elif pname == "point":
                        cube, tip, others = points_by_label(parsed)
                        answer = json.dumps(parsed) if parsed is not None else "UNPARSED"
                    elif pname.startswith("judge"):
                        if isinstance(parsed, dict):
                            above = parsed.get("above_cube")
                            conf = parsed.get("confidence")
                            answer = str(parsed.get("reason", ""))
                        else:
                            answer = "UNPARSED"
                    wr.writerow([frame.name, pname, rep, f"{lat:.4f}",
                                 usage.get("prompt_token_count"),
                                 usage.get("candidates_token_count"),
                                 usage.get("thoughts_token_count"),
                                 json.dumps(cube) if cube is not None else "",
                                 json.dumps(tip) if tip is not None else "",
                                 above if above is not None else "",
                                 conf or "", answer, err])
                    fh.flush()
                    results.append(dict(frame=frame.name, prompt=pname, repeat=rep,
                                        latency_s=lat, usage=usage, parsed=parsed,
                                        text=text, error=err))
                    print(f"  {frame.name:28s} {pname:8s} #{rep}  {lat:5.2f} s  "
                          f"{'ERROR ' + err if err else answer[:90]}")

    # annotated frames (point answers only)
    for frame in args.frames:
        pts = [r["parsed"] for r in results
               if r["frame"] == frame.name and r["prompt"] == "point"]
        if pts:
            annotate(frame, pts, out / "annotated" / f"{frame.stem}_points.png")

    summary = dict(model=MODEL, created=datetime.now().isoformat(timespec="seconds"),
                   frames=[f.name for f in args.frames], repeats=args.repeats,
                   prompts={k: PROMPTS[k] for k in args.prompts}, results=results)
    (out / "summary.json").write_text(json.dumps(summary, indent=2))

    # readable recap
    print("\nRecap")
    for frame in args.frames:
        rs = [r for r in results if r["frame"] == frame.name]
        print(f"  {frame.name}")
        for p in [p for p in args.prompts if p.startswith("judge")]:
            judges = [r["parsed"].get("above_cube") if isinstance(r["parsed"], dict) else "?"
                      for r in rs if r["prompt"] == p]
            print(f"    {p:9s} above_cube = {judges}")
        cubes = [points_by_label(r["parsed"])[0] for r in rs if r["prompt"] == "point"]
        if cubes:
            print(f"    point     cube points = {cubes}")
    print(f"\nDone. See {out}/calls.csv and {out}/annotated/")


if __name__ == "__main__":
    main()
