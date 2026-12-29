"""Run a mock scenario, capture every request the loop sends, then rebuild each turn's request
with stage6a4e_point_replay.rebuild_request() and compare (JSON equality)."""
import sys, os, json, importlib.util, glob
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(0, ROOT)
import mock_er2_align as M
captured = []
orig = M.FakeER2.generate_content
def cap(self, model, contents, config):
    captured.append([c.model_dump(mode="json", exclude_none=True) for c in contents])
    return orig(self, model, contents, config)
M.FakeER2.generate_content = cap
name = sys.argv[1]
out = os.path.join(HERE, "replay_test_runs")
M.run_one(name, os.path.join(ROOT, "stage6a4e_er2_align_loop.py"), out)
run_dir = sorted(glob.glob(os.path.join(out, name, "er2_align_*")))[-1]
def load(n, p):
    s = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
R = load("replay", os.path.join(ROOT, "stage6a4e_point_replay.py"))
L = load("loopmod", os.path.join(ROOT, "stage6a4e_er2_align_loop.py"))
from google.genai import types
run = R.load_run(run_dir)
ok = True
for T in range(1, len(captured) + 1):
    try:
        rb = [c.model_dump(mode="json", exclude_none=True) for c in R.rebuild_request(L, types, run, T)]
    except Exception as e:
        print(f"REBUILD T{T}: cannot ({type(e).__name__}: {e})"); continue
    same = rb == captured[T - 1]
    ok &= same
    print(f"REBUILD T{T}: {'IDENTICAL' if same else 'DIFFERENT'}  ({len(rb)} contents)")
    if not same:
        for i,(a,b) in enumerate(zip(rb, captured[T-1])):
            if a != b: print("   first diff at content", i, json.dumps(a)[:300], "\n   vs", json.dumps(b)[:300]); break
print("ALL_IDENTICAL" if ok else "SOME_DIFFERENT")
