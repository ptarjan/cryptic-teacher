#!/usr/bin/env python3
# Is a reading that fills a light the stored unfiled copy leaves blank joined with the copy (JOIN_UNFILED), and is the reread reason due
# only for a clue read whose listed blanks miss every blank of the copy?
#
#     python3 tests/test_joined_unfiled.py
#
# Pure functions on made-up puzzles, in memory: a fake HOME, nothing written. The copy is read through a stub of the reason's copy_of (no
# file is put, so no test leaves one behind for the next).
import _path  # puts tools/ on sys.path
import copy
import importlib.util
import os
import sys
import tempfile

TMP = tempfile.mkdtemp(prefix="joined_unfiled_")
os.environ["HOME"] = TMP
os.environ["CT_DOWNLOADS"] = TMP
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.join(ROOT, "tools"))

import file_archive_org_puzzles as fa

fails = 0


def check(name, ok, detail=""):
    global fails
    fails += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else detail)


WORDS = ["Garden", "Bird", "Stone", "Silver", "Winter", "Quiet", "Harbour", "Orchard", "Candle", "Ribbon", "Meadow", "Lantern"]


def entry(n, text, enum="5", solution="ABCDE", direction="across"):
    e = {"number": n, "direction": direction, "position": {"x": 0, "y": n}, "length": 5,
         "clue": {"text": text, "enumeration": enum} if text else {}}
    if solution:
        e["solution"] = solution
    return e


def puzzle(texts, solutions=True, number=9999, pid="times-9999", tool=None):
    es = [entry(i + 1, t, solution="ABCDE" if solutions else None) for i, t in enumerate(texts)]
    return {"id": pid, "number": number, "date": "1950-01-01", "dimensions": {"cols": 15, "rows": 15},
            "source": {"publisher": "Times", "acquiredBy": tool or fa.TOOL}, "solutions": {"origin": "unsolved"}, "entries": es}


def clues(p):
    return [((e.get("clue") or {}).get("text") or "") for e in p["entries"]]


TEXTS = [f"{w} {WORDS[(i + 3) % 12].lower()} that sounds like trouble" for i, w in enumerate(WORDS)]
copy_blank = list(TEXTS); copy_blank[3] = ""     # the stored copy: light 4 blank
read_blank = list(TEXTS); read_blank[7] = ""     # the last read: laid light 4, lost light 8
old, new = puzzle(copy_blank), puzzle(read_blank)

# 1. the join: each light takes the clue of the file that holds it, and the union is whole
got = fa.joined_unfiled(new, old, {})
check("join: the read's clue for the copy's blank light and the copy's for the read's blank", got is not None and clues(got[0]) == TEXTS,
      repr(got and clues(got[0])))
check("... the lights taken from the copy are named", got is not None and got[1] == ["8-across"], repr(got and got[1]))
check("... the union is complete() and the inputs are unchanged", fa.complete(got[0]) and clues(new) == read_blank and clues(old) == copy_blank)

# 2. nothing to join
check("no join when the read fills nothing the copy leaves blank", fa.joined_unfiled(puzzle(copy_blank), old, {}) is None)

# 3. another puzzle never joins
other = [f"{WORDS[(i + 5) % 12]} {WORDS[i].lower()} on a different day entirely" for i in range(12)]
other[3] = TEXTS[3]
check("no join when most shared clues differ in words (another puzzle)", fa.joined_unfiled(puzzle(other), old, {}) is None)
check("no join on another number", fa.joined_unfiled(puzzle(read_blank, number=9998), old, {}) is None)
check("no join on another id", fa.joined_unfiled(puzzle(read_blank, pid="times-9998"), old, {}) is None)
check("no join with a copy of another tool", fa.joined_unfiled(new, puzzle(copy_blank, tool="tools/other.py"), {}) is None)
other_grid = copy.deepcopy(new); other_grid["dimensions"] = {"cols": 13, "rows": 13}
check("no join on another grid", fa.joined_unfiled(other_grid, old, {}) is None)
clash = copy.deepcopy(new); clash["entries"][0]["clue"]["enumeration"] = "4"
check("no join when a shared clue's count differs", fa.joined_unfiled(clash, old, {}) is None)
fa.JOIN_UNFILED = False
off = fa.joined_unfiled(new, old, {})
fa.JOIN_UNFILED = True
check("JOIN_UNFILED off: no join", off is None)

# 4. doubt: a clue a file doubts is never carried over
cut = fa.joined_unfiled(new, old, {"cutClues": ["4-across"]})
check("a reading's cutClues light is not taken from it", cut is None, repr(cut and clues(cut[0])))
dup = list(read_blank); dup[3] = dup[0]
check("a repeated clue of the read (duplicated) is not taken", fa.joined_unfiled(puzzle(dup), old, {}) is None)
stray = list(copy_blank); stray[8] = "x"   # a clue the copy doubts (a lone stray letter) is not put back over a blank
stray_old = puzzle(stray); stray_new = puzzle([t if i != 8 else "" for i, t in enumerate(read_blank)])
got = fa.joined_unfiled(stray_new, stray_old, {})
check("a copy clue the copy doubts is not carried into the join", got is None or clues(got[0])[8] == "", repr(got and clues(got[0])[8]))

# 5. answers: the copy's answers all stay
no_sol = puzzle(read_blank, solutions=False)
keep = fa.joined_unfiled(no_sol, old, {})
check("a reading with no answers takes the copy's answers", keep is not None and all(e.get("solution") == "ABCDE" for e in keep[0]["entries"]), repr(keep and [e.get("solution") for e in keep[0]["entries"]]))

# 6. both hold a clue: today's rule (keep_held_clues) decides, a dropped count never replaces held words
both_new = list(read_blank); both_new[0] = "Garden bird that sounds like trouble"; both_new[2] = TEXTS[2].replace(" (", "")
j = fa.joined_unfiled(puzzle(both_new), old, {})
check("a light both hold goes through keep_held_clues", j is not None and clues(j[0])[3] == TEXTS[3] and len(clues(j[0])) == 12)

# 7. the reread reason: due only for a clue read that left the copy's lights unlisted
import fix_reasons
spec = importlib.util.spec_from_file_location("joined_unfiled_reason", os.path.join(ROOT, "tools", "reasons", "20261101_0000_joined_unfiled.py"))
reason = importlib.util.module_from_spec(spec); spec.loader.exec_module(reason)
copies = {"times-9999": old}
reason.copy_of = lambda fa_, pid: copy.deepcopy(copies.get(pid))
real_filed, real_read = fa.filed_state, fa.scan_queue.read_before
fa.filed_state = lambda s, n: None
fa.scan_queue.read_before = lambda row, when: True
v = {"id": "times-9999", "number": 9999, "lights": 12, "clues": 11, "agreed": 11, "unfiled": 1, "blank": {"8-across": "no reading laid a clue on it"}}
row = {"edition": "NewsUK1950UKEnglish/1950-01-01_9", "inputs": "x", "readAt": "2026-12-01T00:00:00+00:00", "verdicts": [v]}
check("reason due: the read's only blank is a light the copy holds", reason.due(row) is True)
check("... not when the read lists the copy's blank light", reason.due({**row, "verdicts": [{**v, "blank": {"4-across": "x"}}]}) is False)
for key in ("refusedWrite", "wrote", "answersOnly", "answered", "mended", "heldWhole", "clipped", "cutClues", "refused", "skip", "heldClues"):
    check(f"... not a read marked {key}", reason.due({**row, "verdicts": [{**v, key: ["x"] if key in ("cutClues", "heldClues") else True}]}) is False)
check("... not when an unfiled clue is not a listed blank", reason.due({**row, "verdicts": [{**v, "unfiled": 2}]}) is False)
check("... not when the copy is another puzzle's number", reason.due({**row, "verdicts": [{**v, "number": 1}]}) is False)
check("... not when the light counts differ", reason.due({**row, "verdicts": [{**v, "lights": 13}]}) is False)
copies["times-9999"] = puzzle(TEXTS)
check("... not when the copy has no blank", reason.due(row) is False)
copies.clear()
check("... not when there is no copy", reason.due(row) is False)
fa.filed_state = lambda s, n: (True, True)
copies["times-9999"] = old
check("... not when the puzzle is filed", reason.due(row) is False)
fa.filed_state, fa.scan_queue.read_before = real_filed, real_read

# 8. it is registered first (claims a row another registered reason is due for) and ranks ahead. Only the list of
# held pages already whole stands before it (those are measured as a class of their own), and the lopsided grids: ten
# named puzzles that are already filed, so never a page whose unfiled copy this reason would join.
stems = [stem for stem in fix_reasons.registered() if not stem.endswith(("held_fileable", "lopsided_grid"))]
check("registered first in name order, rank 1, on the unfiled-first list", stems[0].endswith("joined_unfiled") and reason.REASON.rank == 1 and reason.REASON.unfiled_first, repr(stems[:2]))

print("FAILED" if fails else "all ok", fails)
sys.exit(1 if fails else 0)
