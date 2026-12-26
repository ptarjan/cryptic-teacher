import json, sys
sys.path.insert(0, "tools")
import apply_solution as A
from groups import entry_id
p = json.load(open("puzzles/timesjumbo/2011/timesjumbo-926.json"))
fill = {entry_id(e): e["solution"] for e in p["entries"]}
fill["24-down"] = "CEREBRATED"
cells, _, problems = A.check_fill(p, fill)
print("grid problems", problems)
for d in ("Thought", "famous", "one famous here", "famous here"):
    for rej in (None, {"24-down": "CELEBRATED"}):
        print(d, rej, A.check_replaced(p, fill, {"24-down": d}, cells, rej))
every = {c: {"a": 1, "b": 1} for c in cells}
print("all checked", A.check_replaced(p, fill, {"24-down": "Thought"}, every))
