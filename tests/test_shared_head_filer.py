#!/usr/bin/env python3
# Do the filers keep a shared head's second clue?
#
#     python3 tests/test_shared_head_filer.py
#
# The FT prints "28 and 7", "28 and 11" and "28, 29 and 23 across" as three clues under head 28. A list that
# repeats a head number used to fail numbering() and match() whole, and lay_loose() sent the second clue to `bad`.
# ftp.split_shared takes the repeats out of the list (kept in `.shared`), ftp.shared_clues lays them on the grid,
# and groups.join_shared files them as the light's alsoLeads. The same in ft_pdf_puzzles (split_shared_leaders).
# Also: file_archive_org_puzzles.merged_read takes no bare "See N" from the VLM pass for a light whose own
# linked answer the readers laid, or at a light whose answer's group is already full (cryptic-21222's 4-across).
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["PYTHONPATH"] = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools")

import copy

import file_archive_org_puzzles as fao
import file_trove_puzzles as ftp
import ft_pdf_puzzles as fpp
import groups
import puzzle_integrity
import validate_annotations

fails = 0


def check(name, got, want):
    global fails
    if got == want:
        print(f"  ok: {name}")
    else:
        fails += 1
        print(f"  FAIL: {name}\n    want {want!r}\n    got  {got!r}")


# 1-across heads two clues (1+2 down, 1+3 down); every light is five cells.
GRID = [".....", ".#.#.", ".....", ".#.#.", "....."]
ACROSS = "1, 2 First head (5,5)\n1, 3 Second head (4,6)\n4 Four across (5)\n5 Five across (5)"
DOWN = "1 One down (5)\n2 See 1\n3 See 1"


def parsed_lists():
    got = {}
    for d, text in (("across", ACROSS), ("down", DOWN)):
        got[d], why = ftp.clues(text)
        check(f"{d} list parses", why, None)
    return got


print("ftp: a repeated head is split off, and the list lays whole")
parsed = parsed_lists()
split = ftp.split_shared(parsed)
check("one clue split off", [(d, c["text"]) for d, c in split.shared], [("across", "Second head")])
check("the list keeps the first", [c["text"] for c in split["across"]], ["First head", "Four across", "Five across"])
check("no repeat leaves the list as it is", ftp.split_shared(split) is split, True)
laid, why = ftp.match(parsed, GRID)
check("match lays the list", why, None)
check("the first head's clue and group", laid["1-across"], ("First head", "5,5", ["1-across", "2-down"]))
check("the tails read See", [laid[k][0] for k in ("2-down", "3-down")], ["See 1", "See 1"])
check("renumber keeps the split clues", [c["text"] for _, c in ftp.renumber(parsed)[0].shared], ["Second head"])
extra = ftp.shared_clues(ftp.renumber(parsed)[0], GRID)
check("the second clue laid on the grid", [(c["lights"], c["clue"]) for c, _ in extra],
      [([(1, "across"), (3, "down")], "Second head (4,6)")])
check("its separators", extra[0][0]["separators"], [{"at": 4, "mark": ","}])

print("groups.join_shared files it as alsoLeads, tails reading See 1")
entries = [{"number": n, "direction": d, "length": 5, "clue": {"text": t}}
           for n, d, t in ((1, "across", "First head (5,5)"), (2, "down", "See 1"), (3, "down", "See 1"))]
entries[0]["clue"] = {"text": "First head", "enumeration": "5,5"}
entries[0]["group"] = ["1-across", "2-down"]
puzzle = {"id": "ftcryptic-1", "entries": entries}
groups.join_shared(puzzle, extra)
item = entries[0]["alsoLeads"][0]
check("item clue", (item["clue"]["text"], item["clue"]["enumeration"]), ("Second head", "4,6"))
check("item group starts on the light", item["group"], ["1-across", "3-down"])
check("3-down stays See 1", entries[2]["clue"]["text"], "See 1")
errors = []
validate_annotations.check_groups(puzzle, errors)
check("the shape passes check_groups", errors, [])
flags = []
puzzle_integrity.check_unheld_pointers(puzzle, flags)
check("no pointer is unheld", flags, [])
lost = copy.deepcopy(puzzle)
del lost["entries"][0]["alsoLeads"]
flags = []
puzzle_integrity.check_unheld_pointers(lost, flags)
check("POINTER_UNHELD: the lost second clue leaves 3-down unheld", [f[0] for f in flags], ["POINTER_UNHELD"])

print("archive lay_loose: the second head no longer lands in `bad`")
laid, bad = fao.lay_loose(parsed_lists(), GRID)
check("first head laid", laid.get("1-across", (None,))[0], "First head")
check("nothing lost to bad for 1", [b for b in bad if "[1]" in b], [])

print("ft_pdf split_shared_leaders: the second clue is a stand-in light plus an item")
pdf = {"grid": GRID, "clues": [
    {"lights": [(1, "across"), (2, "down")], "clue": "First head", "enumeration": "5,5"},
    {"lights": [(1, "across"), (3, "down")], "clue": "Second head", "enumeration": "4,6"}]}
shared = fpp.split_shared_leaders(pdf, {})
check("one split off", [c["clue"] for c, _ in shared], ["Second head"])
check("3-down stood in", [c["lights"] for c in pdf["clues"]], [[(1, "across"), (2, "down")], [(3, "down")]])

print("merged_read: no bare pointer from the VLM pass for 21222's 4-across")


def light(n, d, length, text, **more):
    return {"number": n, "direction": d, "length": length, "solution": "", "clue": {"text": text}, **more}


def read(four, extra_text=None):
    return {"id": "cryptic-21222", "grid": "g", "entries": [
        light(4, "across", 6, four),
        light(19, "down", 7, "Particular part of lost (7,9)", group=["19-down", "14-down"]),
        light(14, "down", 9, "See 19")]}


mine, theirs = read(""), read("See 19")
verdict, got = fao.merged_read({}, mine, {}, theirs, {"4-across"})
check("4-across stays blank", got["entries"][0]["clue"]["text"], "")
check("nothing merged", verdict.get("vlmMerged"), [])
verdict, got = fao.merged_read({}, mine, {}, read("Real clue (6)"), {"4-across"})
check("a real clue is still taken", got["entries"][0]["clue"]["text"], "Real clue (6)")
pointer_for_leader = read("Real clue (6)")
pointer_for_leader["entries"][1]["clue"]["text"] = "See 4"
verdict, got = fao.merged_read({}, read("Real clue (6)"), {}, pointer_for_leader, {"19-down"})
check("a pointer for a leader's own light is refused", got["entries"][1]["clue"]["text"].startswith("Particular"), True)

print("FAIL" if fails else "PASS")
sys.exit(1 if fails else 0)
