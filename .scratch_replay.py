import json, sys
sys.path.insert(0, "tools")
import apply_solution as S
from groups import entry_id
p = json.load(sys.stdin)
fill = {entry_id(e): e.get("solution") for e in p["entries"]}
fill["49-across"] = "ANET"
froms = {entry_id(e): e["alteration"]["from"] for e in p["entries"] if e.get("alteration")}
defs = {entry_id(e): (e.get("annotation") or {}).get("definitions", [{}])[0].get("text", "") for e in p["entries"]}
blank = {**p, "entries": [{k: v for k, v in e.items() if k != "solution"} for e in p["entries"]]}
blank.pop("solutions", None)
cells, n, rest, refused, mid, typos = S.fill_problems(blank, fill, defs, froms=froms)
print("43D", fill["43-down"], froms.get("43-down"), "1D", froms.get("1-down"), "22D", froms.get("22-down"))
for r in rest:
    print("-", r[:600])
print("MID", mid)
print(S.unproved_crossings(blank, fill, froms, cells, ["49-across"]))
