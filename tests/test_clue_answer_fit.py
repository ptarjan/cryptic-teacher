#!/usr/bin/env python3
# Does the pre-session check refuse a puzzle whose clues belong to a neighbour's answers, and only that?
#
#     python3 tests/test_clue_answer_fit.py
#
# Tiny fixtures in, a reason or None out (tools/clue_answer_fit.py). Real puzzles in
# tests/fixtures/clue_answer_fit_real.json: the first gate (no clue showed its answer's
# letters) parked 1,267 old puzzles whose clues fit; those must pass.
import json
import os
import sys
import tempfile
from pathlib import Path
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _path  # puts tools/ on sys.path
import clue_answer_fit as F
import source_rows
from _check import label_last as check, fails


# (clue, answer) pairs whose clue shows its answer: hidden, anagram, acrostic, shared run.
GOOD = [("Part of a Greek island contains chaos (5)", "ISLAN"),
        ("Dreadful lemon is served up (5)", "MELON"),
        ("Always visit our neighbours (4)", "AVON"),
        ("Contains tolerable stew (4)", "TOLE")]
# The same answers under clues lifted from another puzzle.
OTHER = ["Ship caught twice during a fuel change (7)", "Sign of religious ban on football grounds (8)",
         "Errors made when I rush into writing (9)", "Passionate speech makes one go into business (6)",
         "Being a playwright without love he wastes away (5)", "Somewhere to sleep with a politician (7)"]


def puzzle(pairs, pid="t-1", annotated=False):
    entries = []
    for i, (text, answer) in enumerate(pairs):
        e = {"number": i + 1, "direction": "down", "clue": {"text": text}, "solution": answer}
        if annotated and i == 0:
            e["annotation"] = {"x": 1}
        entries.append(e)
    return {"id": pid, "entries": entries}


answers = ["STALEST", "SPENCER", "ADMISSION", "EASEL", "THEIST", "NUDISTS", "NICKNAME", "DISCHARGE"]
n = F.MIN_CLUES
nobody = lambda off: None
# The series holds the puzzle the clues came from (t-3): GOOD's clues over their own answers. t-1 has
# those clues over another grid's answers.
home = puzzle([GOOD[i % len(GOOD)] for i in range(n)], "t-3")
mixed_pairs = [(GOOD[i % len(GOOD)][0], answers[i % len(answers)]) for i in range(n)]
mixed = puzzle(mixed_pairs)
at_two = lambda off: home if off == 2 else None
got = F.misfiled(mixed, at_two)
check(got is not None and "t-3" in got, True, "clues that show a neighbour's answers and not their own are refused, naming it")
check(F.misfiled(mixed, lambda off: home if off == F.NEIGHBOUR_SPAN + 1 else None), None, "a neighbour too far away is not looked at")
read_home = puzzle([GOOD[i % len(GOOD)] for i in range(n)], "t-3", annotated=True)
check(F.misfiled(mixed, lambda off: read_home if off == 2 else None), None,
      "an annotated neighbour has its own clues, so its hits are chance (independent-3850)")
check(F.misfiled(mixed, nobody), None, "no neighbour held, no evidence")
other_clues = puzzle([(OTHER[i % len(OTHER)], answers[i % len(answers)]) for i in range(n)])
check(F.misfiled(other_clues, nobody), None, "low own hits alone refuse nothing: an old puzzle shows few letters")
check(F.misfiled(other_clues, at_two), None, "a neighbour the clues do not show either is no evidence")
check(F.misfiled(puzzle(mixed_pairs, annotated=True), at_two), None, "an annotated puzzle is let through")
check(F.misfiled(puzzle(mixed_pairs[:n - 1]), at_two), None, "too few clues say nothing")
check(F.shows_answer(*GOOD[1]), True, "anagram shows")
check(F.shows_answer(*GOOD[0]), True, "hidden shows")
check(F.shows_answer(*GOOD[2]), True, "acrostic shows")
check(F.misfiled(puzzle([GOOD[i % len(GOOD)] for i in range(n)]), at_two), None, "clues that show their answers pass")
check(F.shows_answer("Cat (3)", "CAT"), None, "a three-letter answer says nothing")
check(F.misfiled({"id": "t-2", "entries": [{"clue": {"text": "x"}}]}, nobody), None, "no answers, nothing to compare")

# Answers under word counts they cannot bear (ftcryptic-3585: DOVETAIL under "3,5"): another puzzle's grid.
words = frozenset({"DOVE", "TAIL", "DOVETAIL", "IN", "VALID", "INVALIDATE", "ATE", "BLACK", "TIE", "BLACKTIE",
                   "ALIEN", "ATION", "ALIENATION", "ADULT", "ERATE", "ADULTERATE"})
bad = [("3,5", "DOVETAIL"), ("4,6", "INVALIDATE"), ("4,4,2", "ALIENATION"), ("4,6", "ADULTERATE")]
check(F.phrase_misfit(bad, words), (4, 4), "single words under phrase counts are counted")
check(F.answers_misfit(bad, words) is not None, True, "three such lights refuse the grid")
check(F.answers_misfit(bad[:2], words), None, "two of two say too little")
check(F.answers_misfit(bad[:2] + [("5,3", "BLACKTIE")], words) is not None, True, "two of three refuse it")
check(F.answers_misfit([("4,4", "DOVETAIL"), ("5,3", "BLACKTIE"), ("5,3", "BLACKTIE")], words), None,
      "answers that cut into words, and one that does not, pass")
check(F.answers_misfit([("8", "DOVETAIL"), ("9", "ZZZZZZZZZ")], words), None, "single-word counts are not tested")
with_enums = puzzle([("Put by party to a team (3,5)", "DOVETAIL"), ("Early birds we hear (4,6)", "INVALIDATE"),
                     ("Lot (4,6)", "ADULTERATE")])
for e, c in zip(with_enums["entries"], ("3,5", "4,6", "4,6")):
    e["clue"]["enumeration"] = c
check(F.puzzle_misfit(with_enums, words) is not None, True, "a puzzle file is judged by its clues' counts")
with_enums["entries"][0]["annotation"] = {"x": 1}
check(F.puzzle_misfit(with_enums, words), None, "an annotated puzzle is let through")

# Real puzzles. The false positives are annotate records the first gate parked ("only 0 of 30 clues show
# their answer's letters"); read by hand, their clues fit their answers. The true positive is
# telegraph-27015's real clues over telegraph-27017's real answers (the Gale slip, built by hand).
real = json.loads((Path(__file__).parent / "fixtures" / "clue_answer_fit_real.json").read_text())


def as_puzzle(pid, rows):
    return {"id": pid, "entries": [{"number": num, "direction": d, "clue": {"text": t}, "solution": a}
                                   for num, d, t, a in rows]}


for pid, held in real["falsePositives"].items():
    src, num = pid.rsplit("-", 1)
    own = as_puzzle(pid, held["own"])
    shown, counted = F.hit_count(F.clue_texts(own), F.clue_texts(own))
    check(counted >= F.MIN_CLUES and shown <= F.MAX_HITS, True, f"{pid} is one the first gate refused")

    def near(off, held=held, src=src, num=num):
        return as_puzzle(f"{src}-{int(num) + off}", held[f"{off:+d}"]) if f"{off:+d}" in held else None
    check(F.misfiled(own, near), None, f"{pid}: clues that fit are not refused")
tp = real["truePositive"]
got = F.misfiled(as_puzzle(tp["id"], tp["mixed"]),
                 lambda off: as_puzzle(tp["cluesFrom"], tp["home"]) if off == -2 else None)
check(got is not None and tp["cluesFrom"] in got, True, "real clues over another puzzle's grid are refused, naming the puzzle")

with tempfile.TemporaryDirectory() as d:
    f = os.path.join(d, "ok.txt")
    Path(f).write_text("# header\nfoo-1  # fits\n\nfoo-2\n")
    check(F.reviewed_ok(f), {"foo-1", "foo-2"}, "allowlist parses ids, drops comments")
    check(F.reviewed_ok(os.path.join(d, "none.txt")), set(), "a missing allowlist is empty")
    # main() passes an allowlisted id even though its clues are refused; it finds the neighbour by id.
    import puzzle_paths
    for series in ("foo", "bar"):
        Path(os.path.join(d, f"{series}-1.json")).write_text(json.dumps(dict(mixed, id=f"{series}-1")))
        Path(os.path.join(d, f"{series}-3.json")).write_text(json.dumps(dict(home, id=f"{series}-3")))
    puzzle_paths.find = lambda pid: os.path.join(d, pid + ".json") if os.path.exists(os.path.join(d, pid + ".json")) else None
    F.OK_FILE = f
    check(F.main(["check", "foo-1"]), 0, "an allowlisted puzzle passes check")
    check(F.main(["check", "bar-1"]), 1, "a non-listed puzzle whose clues are its neighbour's fails check")
    check(F.main(["check", "bar-9"]), 0, "an unheld id is not judged")
check({"sundaytimes-2167", "sundaytimes-3435"} <= F.reviewed_ok(os.path.join("tools", "data", "clue_answer_fit_ok.txt")),
      True, "the seeded ids are listed")

# One guard for every route: a pinned wrong grid, a neighbour's whole grid, and the write gate.
def lit(pid, rows):
    return {"id": pid, "entries": [{"number": i + 1, "direction": "across", "solution": a,
                                    "clue": {"text": t, "enumeration": str(len(a)) if a is not None else
                                             t.rsplit("(", 1)[1].rstrip(")")}} for i, (t, a) in enumerate(rows)]}


grid = [(f"clue number {i} about nothing", w) for i, w in enumerate(
    ["OCEANS", "CANTO", "ANECDOTES", "SOCIAL", "IBSENITE", "SOLDIERS", "NYREN", "TRANSACTS", "UNMERCIFUL", "READ",
     "CORDWAIN", "IONISE"])]
pin = {"t-9": {"reason": "pinned", "answers": {f"{i + 1}-across": a for i, (_, a) in enumerate(grid)}}}
check(F.pinned_misfit(lit("t-9", grid), pin), "pinned", "a pinned grid's answers are refused")
check(F.pinned_misfit(lit("t-8", grid), pin), None, "another id is not pinned")
check(F.pinned_misfit(lit("t-9", [(t, "ZZZZ" + a) for t, a in grid]), pin), None, "other answers under a pinned id pass")
check(F.pinned_misfit(lit("t-9", [(f"{t} ({len(a)})", None) for t, a in grid]), pin), None, "a blanked puzzle passes")
lent = lit("t-1", [(f"other words entirely {i} here", a) for i, (_, a) in enumerate(grid)])
home = lit("t-11", grid)
check(F.borrowed_grid(lent, lambda off: home if off == 10 else None), "t-11", "a neighbour's whole grid under other clues is refused")
check(F.borrowed_grid(lit("t-1", grid), lambda off: home if off == 10 else None), None, "the same clues twice are one puzzle read twice")
check(F.borrowed_grid(lent, lambda off: None), None, "no neighbour, no finding")
import puzzle_integrity as PI
orig = F.pins
F.pins = lambda path=None: pin
try:
    flags = []
    PI.check_new_misfit(None, lit("t-9", grid), flags)
    check([f[0] for f in flags], ["FIT"], "the write gate refuses a pinned grid")
    flags = []
    PI.check_new_misfit(lit("t-9", grid), lit("t-9", grid), flags)
    check(flags, [], "a write that leaves the answers as held is not asked")
finally:
    F.pins = orig

# A count the paper printed wrong (source_rows.PRINTED_COUNT_WRONG): the light is read by its row's count.
miscounted = puzzle([(f"Clue ({n})", a) for n, a in bad[:3]], pid="t-miscounted")
for e, (n, _) in zip(miscounted["entries"], bad):
    e["clue"]["enumeration"] = n
check(F.puzzle_misfit(miscounted, words) is not None, True, "printed counts with no row refuse the grid")
rows = {("t-miscounted", "1-down"): ("3,5", "8", "evidence"), ("t-miscounted", "2-down"): ("4,6", "10", "evidence")}
source_rows.PRINTED_COUNT_WRONG.update(rows)
try:
    check(F.puzzle_misfit(miscounted, words), None, "lights with evidence rows are read by the rows' counts")
    check(F.puzzle_misfit({**miscounted, "id": "t-other"}, words) is not None, True, "a row is its own puzzle's alone")
finally:
    for key in rows:
        del source_rows.PRINTED_COUNT_WRONG[key]
check(F.puzzle_misfit(miscounted, words) is not None, True, "the same puzzle without its rows is still refused")

sys.exit(1 if fails else 0)
