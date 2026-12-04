"""stage6a4b_sdk_probe.py — read-only check of the installed google-genai SDK (6A4b).

New script (not a copy). Answers three questions before the tool loop is written:
  1. Which call styles does the installed SDK offer: client.models.generate_content
     (what the 3c scripts use) and/or client.interactions.create (Google's newer docs)?
  2. What tool schema does the SDK build from the draft-v1 docstrings? This is the
     exact text ER 2 will see: are the Args descriptions included or dropped?
  3. Can a function response carry an image (multimodal function response), or must
     the post-settle frame ride as a separate part in the same turn?

Makes NO model calls (no tokens). With --online it also does one free metadata lookup
(models.get) to confirm the ER 2 model ID is visible to your API key.
Writes nothing; prints a report to the terminal.
"""
import argparse
import inspect
import json
import os
import sys

MODEL_ID = "gemini-robotics-er-2-preview"


# --- Draft v1 tool functions (docstrings verbatim from Stage_6A4b_ER2_text_draft_v1.md).
# Bodies are stubs: only the signature and docstring matter here.

def hover_above_point(y: int, x: int, label: str) -> dict:
    """Move the gripper to hover directly above a point you choose in the latest image.

    Point at the center of the top face of the object you want to hover above. The
    tool treats your point as lying on a horizontal plane 5 cm above the floor (the
    top of an object about 5 cm tall), then moves the gripper so its fingertips hover
    10 cm above that spot, fingers pointing straight down, with the gripper at a fixed
    orientation. Before each move the arm first returns to its ready pose.

    Args:
        y: Vertical image coordinate of the point, 0-1000 (0 = top of image).
        x: Horizontal image coordinate of the point, 0-1000 (0 = left of image).
        label: A short name for what you are pointing at. It is recorded only; it
            does not affect the motion.

    Returns:
        A dict with "status" and "message". status is one of:
        - "reached": the gripper arrived where you pointed and is holding still.
          "reached" means the gripper arrived where you pointed. It does not check
          that you pointed at the right thing. Check the next image.
        - "out_of_reach": the arm cannot hover above that point with its fingers
          pointing down. The arm did not move.
        - "failed": the motion did not complete. The arm may have stopped anywhere
          along its path; check the next image.
        message is one sentence describing the result.
    """
    raise NotImplementedError


def task_complete(status: str, reason: str) -> dict:
    """Report that the task is finished, or that it cannot be done. This ends the task.

    Call this exactly once. Base your judgment on the latest camera image, not only on
    the status returned by hover_above_point. The arm stays where it is.

    Args:
        status: "success" if the task is done, "failure" if it cannot be done.
        reason: One or two sentences on what you see in the latest image that
            supports your judgment.

    Returns:
        A dict {"acknowledged": true}.
    """
    raise NotImplementedError


def header(text):
    print("\n" + "=" * 78 + "\n" + text + "\n" + "=" * 78)


def build_declaration(types, client, fn):
    """Try the SDK's known builders in turn; return (method_name, declaration)."""
    attempts = []
    if hasattr(types.FunctionDeclaration, "from_callable"):
        attempts.append(("FunctionDeclaration.from_callable(client=, callable=)",
                         lambda: types.FunctionDeclaration.from_callable(client=client, callable=fn)))
    if hasattr(types.FunctionDeclaration, "from_callable_with_api_option"):
        attempts.append(("FunctionDeclaration.from_callable_with_api_option(callable=)",
                         lambda: types.FunctionDeclaration.from_callable_with_api_option(callable=fn)))
    errors = []
    for name, make in attempts:
        try:
            return name, make()
        except Exception as e:  # report and try the next builder
            errors.append(f"{name}: {type(e).__name__}: {e}")
    return None, errors


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--online", action="store_true",
                    help="also look up the ER 2 model ID (free metadata call, needs GEMINI_API_KEY)")
    args = ap.parse_args()

    header("0. Environment")
    print("python      :", sys.executable, sys.version.split()[0])
    try:
        import google.genai as genai
        from google.genai import types
    except ImportError as e:
        print("google-genai NOT importable:", e)
        return 1
    print("google-genai:", getattr(genai, "__version__", "unknown"), "at", os.path.dirname(genai.__file__))
    key_set = bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"))
    print("API key env :", "set" if key_set else "NOT set")

    # A client is needed for some builders; a dummy key is fine (no network call is made).
    client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY") or "dummy-key-no-calls")

    header("1. Call styles available")
    has_gc = hasattr(client, "models") and hasattr(client.models, "generate_content")
    has_int = hasattr(client, "interactions")
    print("client.models.generate_content :", "YES" if has_gc else "no")
    print("client.interactions            :", "YES" if has_int else "no")
    if has_int:
        create = getattr(client.interactions, "create", None)
        print("client.interactions.create     :", "YES" if create else "no")
        if create:
            try:
                print("  signature:", inspect.signature(create))
            except (TypeError, ValueError):
                print("  signature: (not introspectable)")

    header("2. Tool schema built from the draft-v1 docstrings (what ER 2 will read)")
    for fn in (hover_above_point, task_complete):
        method, decl = build_declaration(types, client, fn)
        print(f"\n--- {fn.__name__} ---")
        if method is None:
            print("Could not build a declaration:")
            for err in decl:
                print("  ", err)
            continue
        print("built with:", method)
        d = decl.model_dump(exclude_none=True)
        print(json.dumps(d, indent=2))
        desc = d.get("description", "") or ""
        props = (d.get("parameters") or {}).get("properties") or {}
        per_param = {k: bool(v.get("description")) for k, v in props.items()}
        print("CHECK description contains 'Args:' section :", "Args:" in desc)
        print("CHECK description contains 'Returns:'      :", "Returns:" in desc)
        print("CHECK per-parameter descriptions present   :", per_param)

    header("3. Can a function response carry an image?")
    fr_fields = sorted(types.FunctionResponse.model_fields)
    print("FunctionResponse fields:", fr_fields)
    print("types.FunctionResponsePart exists:", hasattr(types, "FunctionResponsePart"))
    if hasattr(types, "FunctionResponsePart"):
        print("FunctionResponsePart fields:", sorted(types.FunctionResponsePart.model_fields))
    print("NOTE: the SDK having the field shows the CLIENT can send it; whether the ER 2 "
          "model accepts it is confirmed only by the first live call.")

    if args.online:
        header("4. Online: is the ER 2 model visible to this key? (metadata only, no tokens)")
        if not key_set:
            print("Skipped: no API key in the environment.")
        else:
            try:
                m = client.models.get(model=MODEL_ID)
                print("found:", m.name)
                for attr in ("display_name", "input_token_limit", "output_token_limit",
                             "supported_actions"):
                    if getattr(m, attr, None) is not None:
                        print(f"  {attr}: {getattr(m, attr)}")
            except Exception as e:
                print("lookup failed:", type(e).__name__, e)

    print("\nDone. Paste this whole output back into the chat.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
