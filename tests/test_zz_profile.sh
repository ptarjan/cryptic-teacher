#!/bin/bash
# TEMPORARY (ci-slow): where do the slow scripts spend their seconds? Always exits 0.
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
echo "=== GAPS tests/test_edition_queue.py (lines of the test file that ran over 2 s)"
python3 -I - <<'E' 2>&1 | tail -80
import sys, time, runpy
F = "tests/test_edition_queue.py"
last = [None, 0.0]
gaps = []
def local(frame, event, arg):
    if event == "line":
        now = time.monotonic()
        if last[0] is not None and now - last[1] > 2:
            gaps.append((round(now - last[1], 1), last[0]))
        last[0], last[1] = frame.f_lineno, now
    return local
def glob(frame, event, arg):
    return local if frame.f_code.co_filename.endswith("test_edition_queue.py") else None
sys.settrace(glob)
sys.argv = [F]
sys.path.insert(0, "tests")
t0 = time.monotonic()
try:
    runpy.run_path(F, run_name="__main__")
except SystemExit:
    pass
finally:
    sys.settrace(None)
    print("TOTAL", round(time.monotonic() - t0), "s;", "GAPS (s, line):", sorted(gaps, reverse=True)[:60])
E
for t in puzzle_style scan_reread scan_queue row_cache repair_fetched reconstruct_grid vlm_reader; do
  echo "=== PROFILE tests/test_$t.py"
  s=$(date +%s)
  python3 -m cProfile -s cumtime "tests/test_$t.py" 2>&1 | grep -v "^ok " | head -45
  echo "=== took $(( $(date +%s) - s )) s"
done
for t in failed_inputs solve_queue_clues; do
  echo "=== TRACE tests/test_$t.sh (commands over 1 s)"
  PS4='+T $EPOCHREALTIME ' bash -x "tests/test_$t.sh" 2>&1 >/dev/null | python3 -I -c '
import sys
prev=None
for l in sys.stdin:
    if l.startswith("+T "):
        parts=l.split(" ",2)
        try: ts=float(parts[1])
        except ValueError: continue
        if prev and ts-prev[0]>1: print(round(ts-prev[0],1), prev[1][:200].rstrip())
        prev=(ts,parts[2] if len(parts)>2 else "")
'
done
echo "=== PROFILE node tests/test_formula_math.js"
rm -rf /tmp/nodeprof; node --cpu-prof --cpu-prof-dir=/tmp/nodeprof tests/test_formula_math.js 2>&1 | tail -3
python3 -I - <<'E'
import json,glob,collections
for f in glob.glob("/tmp/nodeprof/*.cpuprofile"):
    p=json.load(open(f)); nodes={n["id"]:n for n in p["nodes"]}
    dt=collections.Counter()
    for i,d in zip(p["samples"],p["timeDeltas"]): dt[i]+=d
    by=collections.Counter()
    for i,d in dt.items():
        c=nodes[i]["callFrame"]; by[(c["functionName"],c["url"].split("/")[-1],c["lineNumber"])]+=d
    for k,v in by.most_common(25): print(round(v/1e6,1),k)
E
exit 0
