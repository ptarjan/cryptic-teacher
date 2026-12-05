"""grid_halfturn: a scan-read grid with a white cell filed as black is held, and mended when the evidence settles it
(plain script, no pytest)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import grid_halfturn as g

fails = 0


def check(name, want, got):
    global fails
    if want != got:
        fails += 1
        print("FAIL", name, "want", want, "got", got)


def entry(number, direction, x, y, length, enum=None, **more):
    clue = {"text": f"clue {number}"}
    if enum:
        clue["enumeration"] = enum
    return {"number": number, "direction": direction, "position": {"x": x, "y": y}, "length": length,
            "clue": clue, **more}


def puzzle(entries, pid="telegraph-1", by="tools/file_archive_org_puzzles.py", **more):
    return {"id": pid, "dimensions": {"cols": 5, "rows": 5}, "source": {"acquiredBy": by}, "entries": entries, **more}


# A 5x5 grid, black at (1,1) (3,1) (1,3) (3,3); full rows 0, 2, 4 and full columns 0, 2, 4.
FULL = [entry(1, "across", 0, 0, 5, "5"), entry(4, "across", 0, 2, 5, "5"), entry(5, "across", 0, 4, 5, "5"),
        entry(1, "down", 0, 0, 5, "5"), entry(2, "down", 2, 0, 5, "5"), entry(3, "down", 4, 0, 5, "5")]
# The scan lost (0,4): 5-across starts at (1,4) and 1-down ends at row 3.
CUT = [dict(e) for e in FULL]
CUT[2] = entry(5, "across", 1, 4, 4)
CUT[3] = entry(1, "down", 0, 0, 4)

check("symmetric is not held", None, g.held(puzzle(FULL)))
check("cut is held", True, bool(g.held(puzzle(CUT))))
check("held names the scan fix", True, "#cryptic-desktop" in g.held(puzzle(CUT)))
check("barred is not held", None, g.held(puzzle(CUT, bars=["x"])))
check("a series that prints asymmetric grids", None, g.held(puzzle(CUT, pid="cyclops-9")))
check("a feed's own grid", None, g.held(puzzle(CUT, by="tools/fetch_telegraph.py")))

# The partner lights print their counts: blackening the orphans would break them, so the completion is the one fix.
new, why = g.mend(puzzle(CUT))
check("mend", None, why)
check("mend lengths", [5, 5, 5, 5, 5, 5], [e["length"] for e in new["entries"]])
check("mend position", {"x": 0, "y": 4}, new["entries"][2]["position"])
check("mended is not held", None, g.held(new))

# A printed count that the completion would break: left.
bad = [dict(e) for e in CUT]
bad[0] = entry(1, "across", 0, 0, 5, "4")
check("count contradicts", None, g.mend(puzzle(bad))[0])

# An answer on a light that changes: left (its letters would not fit).
solved = [dict(e) for e in CUT]
solved[3] = entry(1, "down", 0, 0, 4, solution="ABCD")
check("answer stored", None, g.mend(puzzle(solved))[0])

# No counts printed: the clues' own positions still refuse blackening (3-down's first cell), so it is mended.
bare = [entry(1, "across", 0, 0, 5), entry(4, "across", 0, 2, 5), entry(5, "across", 1, 4, 4),
        entry(1, "down", 0, 0, 4), entry(2, "down", 2, 0, 5), entry(3, "down", 4, 0, 5)]
check("no counts: 3-down would lose its first cell", None, g.mend(puzzle(bare))[1])

print("FAILED" if fails else "ok")
sys.exit(1 if fails else 0)
