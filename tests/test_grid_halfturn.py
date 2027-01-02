"""grid_halfturn: a scan-read grid with a white cell filed as black is held, and mended when the evidence settles it
(plain script, no pytest)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import grid_halfturn as g
from _check import quiet_want_got_args as check, fails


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

# Two diagrams side by side, the second smaller: each is held to its own half-turn, not the pair's.
SMALL = [entry(1, "across", 6, 0, 3), entry(2, "across", 6, 2, 3), entry(1, "down", 6, 0, 3), entry(3, "down", 8, 0, 3)]
PAIR = {"dimensions": {"cols": 9, "rows": 5}, "numberedParts": [{"name": "L", "x": 0, "y": 0, "cols": 5, "rows": 5},
                                                                 {"name": "S", "x": 6, "y": 0, "cols": 3, "rows": 3}]}
check("two symmetric diagrams are not held", None, g.held(puzzle(FULL + SMALL, **PAIR)))
check("a cut diagram of two is held", True, bool(g.held(puzzle(CUT + SMALL, **PAIR))))
check("nor is it mended by one numbering", None, g.mend(puzzle(CUT + SMALL, **PAIR))[0])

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

# Lopsided, but every light is as long as its printed count and the numbers are the grid's own: the print's grid.
counted = [dict(e) for e in CUT]
counted[2] = entry(5, "across", 1, 4, 4, "4")
counted[3] = entry(1, "down", 0, 0, 4, "4")
check("lopsided as its counts print it", None, g.held(puzzle(counted)))
filled = [dict(e) for e in counted]
filled[3] = dict(filled[3], clue=dict(filled[3]["clue"], countFrom="grid"))
check("a count filled from the grid proves nothing", True, bool(g.held(puzzle(filled))))
# 3-down's letters run on into 5-across: the head prints the sum, the tail only "See 3".
linked = [dict(e) for e in counted]
linked[5] = entry(3, "down", 4, 0, 5, "9")
linked[2] = dict(entry(5, "across", 1, 4, 4), clue={"text": "See 3 down"})
check("a See tail counted by its head", None, g.held(puzzle(linked)))
linked[5] = entry(3, "down", 4, 0, 5, "8")
check("a head whose count does not cover the tail", True, bool(g.held(puzzle(linked))))

# `asymmetric: true` in the puzzle's own file (its printed grid is lopsided): not held.
import json
import tempfile

import failed_inputs
import puzzle_integrity
import puzzle_paths

check("a puzzle saying asymmetric is not held", None, g.held(puzzle(CUT, pid="telegraph-7", asymmetric=True)))
check("one that does not is still held", True, bool(g.held(puzzle(CUT, pid="telegraph-8"))))

# The held record of a puzzle whose file says so is due at once, another's is not (same reason, same puzzle hash).
real_dir = puzzle_paths.PUZZLE_DIR
try:
    puzzle_paths.PUZZLE_DIR = Path(tempfile.mkdtemp())
    for pid, more in (("telegraph-7", {"asymmetric": True}), ("telegraph-8", {})):
        folder = puzzle_paths.PUZZLE_DIR / "telegraph" / "1950"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{pid}.json").write_text(json.dumps(puzzle(CUT, pid=pid, **more)))
    held_rec = {"reason": g.HELD.format(n=1, x=0, y=4), "judged": True, "date": "2999-01-01T00:00:00+00:00",
                "retries": 0, "code": "x"}
    for pid, want in (("telegraph-7", True), ("telegraph-8", False)):
        rec = dict(held_rec, puzzle=failed_inputs.input_hash(pid))
        check(f"{pid}: held record due", want, failed_inputs.due("annotate", pid, rec))
finally:
    puzzle_paths.PUZZLE_DIR = real_dir


# The stale check.
def stale(p):
    flags = []
    puzzle_integrity.check_asymmetric(p, flags)
    return [f[2] for f in flags]


check("lopsided and saying so", [], stale(puzzle(CUT, asymmetric=True)))
check("absent", [], stale(puzzle(FULL)))
check("symmetric grid: stale", True, "half-turn symmetric" in "".join(stale(puzzle(FULL, asymmetric=True))))
check("never false", True, bool(stale(puzzle(CUT, asymmetric=False))))


# A rewrite (write_puzzle_file asks carry): kept on the same grid, gone with a changed or a symmetric one.
def carried(old, new, record=None):
    g.carry(old, new, record)
    return new.get("asymmetric")


was = puzzle(CUT, asymmetric=True)
check("refile of the same grid keeps it", True, carried(was, puzzle(CUT)))
check("a mend to a symmetric grid drops it", None, carried(was, puzzle(FULL, asymmetric=True)))
other = [dict(e) for e in CUT]
other[2] = entry(5, "across", 2, 4, 3)   # (1,4) goes black as well
check("another lopsided grid is not the confirmed one", None, carried(was, puzzle(other, asymmetric=True)))
check("filed from a clues-only record that says so", True, carried(None, puzzle(CUT), {"asymmetric": True}))
check("filed symmetric from such a record", None, carried(None, puzzle(FULL), {"asymmetric": True}))
check("a new puzzle without one", None, carried(None, puzzle(CUT)))

print("FAILED" if fails else "ok")
sys.exit(1 if fails else 0)
