#!/bin/bash
# TEMPORARY (ci-slow): where do the slow scripts spend their seconds? Always exits 0.
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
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
