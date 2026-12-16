"""trove_solution_ocr.swapped_read (a light blocked by a misread accepted crossing is read once that crossing is read again), enum_clashes,
light_enums and the JOINT_READ reason's due and stale checks, on cached readings' shapes: pure (plain script, no pytest)."""
import importlib.util
import os

import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa

assert _path.__file__
t = fa.trove_solution_ocr
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails = 0


def same(label, want, got):
    global fails
    if want != got:
        fails += 1
        print(f"FAIL {label}: want {want!r}, got {got!r}")


# A 3-letter across 1 (cells (0,0..2)) crossed by two downs, 1-down (cells (0,0),(1,0),(2,0)) and 2-down (cells (0,2),(1,2),(2,2)).
A, D1, D2 = (1, "across"), (1, "down"), (2, "down")
lts = {A: [(0, 0), (0, 1), (0, 2)], D1: [(0, 0), (1, 0), (2, 0)], D2: [(0, 2), (1, 2), (2, 2)]}
numbered = {(0, 0), (0, 2)}


def peak(ch):
    p = t.np.full(26, 0.001)
    p[t.AZ.index(ch)] = 0.975
    return p


# the cell classifier's top letters (the second vote of a cell the recogniser read not surely): C at the shared first cell
PROBS = {(0, 0): peak("C")}


def run(accepted, wholes, sure=None, enums=None, refused=()):
    printeds = [{k: set(v) for k, v in wholes.items()}]
    return t.corroborated_reads(lts, accepted, sure or {}, printeds, PROBS, enums or {}, set(refused))


# the unchanged rule: a light whose letters hold for its crossings is taken
same("corroborated: CAT under crossings C..", {A: "CAT"}, run({D1: "COT"}, {A: {"CAT"}}, sure={(0, 1): "A", (0, 2): "T"}))
# the clash: 1-down was accepted as BOT (misread of COT) though the first cell's sure letter is C; 1-across CAT read whole. With the
# crossing read again (nothing else holds its cells) both words stand
sure = {(0, 0): "C", (0, 1): "A", (0, 2): "T", (1, 0): "O", (2, 0): "T"}
same("swapped: BOT becomes COT, CAT taken", {D1: "COT", A: "CAT"}, run({D1: "BOT"}, {A: {"CAT"}, D1: {"BOT", "COT"}}, sure=sure))
# an accepted word the rule itself returns is never replaced
same("not swapped: the accepted word is the only whole read", {}, run({D1: "BOT"}, {A: {"CAT"}, D1: {"BOT"}}, sure=sure))
# a rival: a second listed whole read fits the crossing's sure cells (its middle cell is open), so it is not read again
PROBS[(1, 0)] = peak("O")
same("not swapped: two words fit the crossing", {},
     run({D1: "BOT"}, {A: {"CAT"}, D1: {"BOT", "COT", "CAT"}}, sure={(0, 0): "C", (0, 1): "A", (0, 2): "T", (2, 0): "T"}))
del PROBS[(1, 0)]
# an unlisted alternative is no alternative
same("not swapped: the alternative is no word", {}, run({D1: "BOT"}, {A: {"CAT"}, D1: {"BOT", "CXT"}}, sure=sure))
# two crossings that would both have to change: nothing changes
sure2 = {**sure, (1, 2): "O", (2, 2): "T"}
same("not swapped: two crossings could be read again", {},
     run({D1: "BOT", D2: "SOT"}, {A: {"CAT"}, D1: {"BOT", "COT"}, D2: {"SOT", "TOT"}}, sure=sure2))

# the length gate: a count whose figures do not add to the light's cells bars it; a spanning clue has no count of its own
same("enum_clashes: 3,3,5,3 on 11 cells", {(1, "across")},
     t.enum_clashes({(1, "across"): [(0, i) for i in range(11)]}, {(1, "across"): "3,3,5,3"}))
same("enum_clashes: 3,4 on 7 cells", set(), t.enum_clashes({(1, "across"): [(0, i) for i in range(7)]}, {(1, "across"): "3,4"}))
same("enum_clashes: no count", set(), t.enum_clashes({(1, "across"): [(0, i) for i in range(7)]}, {(1, "across"): None}))
entries = [{"number": 22, "direction": "down", "group": ["22-down", "23-down", "24-down"], "clue": {"enumeration": "5,5,3,2"}},
           {"number": 1, "direction": "across", "clue": {"enumeration": "4,4"}}, {"number": 2, "direction": "down", "clue": None}]
same("light_enums: a spanning clue's count is no light's", {(22, "down"): None, (1, "across"): "4,4", (2, "down"): None}, t.light_enums(entries))
same("full_read_enums is light_enums", t.light_enums(entries), fa.full_read_enums({"entries": entries}))

# stale checks and the pins
short = {"blocks": 0.98, "fullReads": 32, "accepted": 30}
same("joint_short: sure grid, a whole read left over", True, fa.joint_short(short))
same("joint_short: blocks under SURE_BLOCKS", False, fa.joint_short({**short, "blocks": 0.9}))
same("joint_short: refused", False, fa.joint_short({**short, "refused": "x"}))
same("joint_short: every whole read accepted", False, fa.joint_short({**short, "accepted": 32}))
same("joint_stale: no mark", True, fa.joint_stale({"stats": short}))
same("joint_stale: marked", False, fa.joint_stale({"stats": short, "joint": True}))
same("pins chain to the keys before", ("432a5818529a9b11", "38e723ed4569aa42"),
     (fa._SOLUTION_PINS["f5294915f7ff3922"], fa._SOLVED_PINS["92a92c4ae5fa46c1"]))

spec = importlib.util.spec_from_file_location("joint_read", os.path.join(ROOT, "tools", "reasons", "20261231_2359_joint_read.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
mod.ids = lambda: {"ftcryptic-9087"}
fa.filed_state = lambda series, number: (False,)
fa.specific_fix_reason = lambda row: None
fa.joint_scope = lambda name, number: True
fa.filing_series = lambda paper: "ftcryptic"
row = {"edition": "GaleFT1996UKEnglish/1996-06-06", "inputs": "x", "readAt": "2026-12-01T00:00:00+00:00",
       "verdicts": [{"number": 9087, "id": "ftcryptic-9087", "solutionFrom": "1996-06-07 leaf 20", "solution": dict(short)}]}
same("due: short sure grid, puzzle blank", True, mod.due(row))
fa.joint_scope = lambda name, number: False
same("due: kept reading already marked", False, mod.due(row))
fa.joint_scope = lambda name, number: True
fa.filed_state = lambda series, number: (True,)
same("due: puzzle whole", False, mod.due(row))
fa.filed_state = lambda series, number: (False,)
mod.ids = lambda: {"ftcryptic-1"}
same("due: puzzle not on the replay list", False, mod.due(row))
same("ids: the data file opens with its header", "id", open(os.path.join(ROOT, "tools", "data", "joint_read_ids.tsv")).readline().split("\t")[0])

if fails:
    raise SystemExit(f"{fails} failed")
print("ok")
