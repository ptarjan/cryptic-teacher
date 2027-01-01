import sys
from pathlib import Path
sys.path.insert(0, "tools")
import apply_solution as S, groups, puzzle_io

n = ans = pub = pans = bare = 0
for f in sorted(Path("puzzles/listener").glob("*/*.json")):
    if '"looseClues": true' not in f.read_text():
        continue
    p = puzzle_io.read_puzzle_file(f)
    lit = [e for e in p["entries"] if e["clue"].get("lines") and e.get("solution")]
    if not lit:
        continue
    fill = {groups.entry_id(e): e["solution"] for e in p["entries"] if e.get("solution")}
    froms = {groups.entry_id(e) for e in p["entries"] if e.get("alteration")}
    n += 1
    ans += len(lit)
    if (p.get("solutions") or {}).get("origin") == "published":
        pub += 1
        pans += len(lit)
    bare += any(not e["clue"].get("lines") and not e["clue"].get("text") for e in p["entries"])
    for said in S.check_traded(p, fill, froms):
        print(p["id"], p["solutions"]["origin"], said[:330])
    if p["id"] == "listener-1190":
        fill.update({"27-down": "DON", "32-across": "HOI", "32-down": "HOO", "36-across": "BLOND", "40-across": "BLOOD"})
        print("MISS", S.check_traded(p, fill))
print(n, "puzzles", ans, "answers;", pub, "published", pans, "answers;", bare, "with unclued lights")
