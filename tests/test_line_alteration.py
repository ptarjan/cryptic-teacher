#!/usr/bin/env python3
# A clue line of an `openGrid` whose preamble alters answers before entry (Listener 3341, WHIRLIGIG entered as WIRLIGIG): the
# line's `solution` is what goes in, its `alteration` keeps the answer the clue counts. The grid is made up.
#
#     python3 tests/test_line_alteration.py
import _path  # puts tools/ on sys.path
import copy
import json
import os
import subprocess
import sys

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import apply_solution
import groups
import open_grid
import puzzle_integrity
import puzzle_schema
import puzzle_tags
import source_rows
from _check import got_want_below as same, fails

SAYS = "Each letter H is barred and does not occupy cells. Some answers are entered as one-word anagrams."
real = source_rows.counts_altered
source_rows.counts_altered = lambda pid, preamble, *a: {"across": {"fewer"}, "down": {"fewer"}, "changed": None, "most": None} \
    if preamble == SAYS else None


#  S E D     1 SHED goes in as SED, across; 2 CHIN, first INCH, as INC, down from the I; 3 ACE as it is
#  A C E
#  I N C
def page(**top):
    names = [["1", "", ""], ["3", "", ""], ["2", "", ""]]
    lines = [("1", "Outhouse", "4", ), ("2", "Part of face", "4"), ("3", "Card", "3")]
    return {"id": "x-1", "preamble": SAYS, "dimensions": {"cols": 3, "rows": 3}, "lightPaths": "line", "openGrid": {"way": "cardinal"},
            "looseClues": True, "squareLabels": names, "entries": open_grid.row_entries(["..."] * 3),
            "offGrid": [{"label": n, "clue": {"text": t, "enumeration": c}} for n, t, c in lines], **top}


ROWS = {"1-across": "SED", "2-across": "ACE", "3-across": "INC"}
LINES = {"1-offgrid": {"answer": "SED", "from": "SHED"}, "2-offgrid": {"answer": "INC", "from": "CHIN", "via": ["INCH"]},
         "3-offgrid": {"answer": "ACE"}}


def solve(lines, puzzle=None):
    """(the alterations a fill makes, its refusals of the lines)"""
    p = puzzle or page()
    raw = {**{k: {"answer": v} for k, v in ROWS.items()}, **lines}
    fill = {k: v["answer"] for k, v in raw.items()}
    froms = {k: v["from"] for k, v in raw.items() if "from" in v}
    made, why = apply_solution.fill_alterations(p, raw, fill, froms)
    return made, why + apply_solution.check_off_grid(p, fill, froms)


made, why = solve(LINES)
same("the lines are taken", why, [])
same("each keeps the answer its clue gives, a step for each change", made, {
    "1-offgrid": {"from": "SHED", "steps": [{"op": "deletion"}]},
    "2-offgrid": {"from": "CHIN", "steps": [{"op": "anagram", "gives": "INCH"}, {"op": "deletion"}]}})
for name, line, says in (
        ("a line shorter than its count says no more", {"answer": "SED"}, "its clue counts 4: give the answer the clue counts as `from`"),
        ("the answer it is altered from is not the count's", {"answer": "SED", "from": "SHEDS"}, "SHEDS, the answer SED is altered from, is 5 letters"),
        ("no alteration turns one into the other", {"answer": "SED", "from": "OAKS"}, "no alteration turns OAKS into SED")):
    same(f"refused: {name}", any(says in w for w in solve({**LINES, "1-offgrid": line})[1]), True)
plain = page(preamble="Answers run in any of four directions.")
same("a page that alters nothing counts its lines as ever", "1-offgrid: 'SED' is 3 letters, its clue counts 4" in
     solve({**LINES, "1-offgrid": {"answer": "SED"}}, plain)[1], True)

filed = page()
for e in filed["entries"]:
    e["solution"] = ROWS[groups.entry_id(e)]
for cid, item in groups.off_grid(filed):
    item.update(solution=LINES[cid]["answer"], **({"alteration": made[cid]} if cid in made else {}))


def flags(puzzle):
    out = []
    puzzle_integrity.check_puzzle_text(puzzle, out)
    puzzle_integrity.check_alterations(puzzle, out)
    return [w for _, _, w in out] + puzzle_integrity.loose_faults(puzzle)


def changed(k, **keys):
    p = copy.deepcopy(filed)
    p["offGrid"][k].update(keys)
    return p


same("the filed puzzle passes", flags(filed), [])
same("the schema takes the key on a line", [w for w in puzzle_schema.validate(puzzle_schema.order(copy.deepcopy(filed))) if "offGrid" in w], [])
same("a step that does not lead to the solution is flagged", ["does not turn" in w for w in flags(
    changed(0, alteration={"from": "SHAD", "steps": [{"op": "deletion"}]}))], [True])
bare = copy.deepcopy(filed)
del bare["offGrid"][0]["alteration"]
same("a line shorter than its count and nothing said is flagged", ["give the answer" in w for w in flags(bare)], [True])
other = {**copy.deepcopy(filed)}
del other["openGrid"]
same("a line of any other puzzle has none: its light does", any("on an openGrid only" in w for w in puzzle_integrity.loose_faults(other)), True)
same("a hint reads the line at the length that goes in", (groups.as_entry(filed, "1-offgrid")["length"], groups.as_entry(page(), "1-offgrid")["length"]), (3, 4))
source_rows.counts_altered = real
same("Listener 3341's preamble has its row", source_rows.counts_altered(
    "listener-3341", "Note THAT specific letters (never consecutive) should be barred, and do not occupy cells") is not None, True)
same("the puzzle is tagged as altered, and not before it is", ["altered" in puzzle_tags.tags(p) for p in (filed, page())], [True, False])

APP = """
import { S } from "./web/app/state.js";
import { annOf, offGridEntries } from "./web/app/entry.js";
S.P = %s; S.P.offGrid[0].annotation = { answer: "SHED" };
const [one, , three] = offGridEntries(S.P); S.byId = { "1-offgrid": one }; S.leaderOf = {}; S.holders = new Map();
console.log(JSON.stringify([one.alteration.from, one.length, annOf(one).entered, three.alteration || null]));
""" % json.dumps(filed)
app = json.loads(subprocess.run(["node", "--input-type=module", "-e", APP], capture_output=True, check=True, text=True).stdout)
same("the page has both words, and an unaltered line none", app, ["SHED", 3, "SED", None])

print("FAILED" if fails else "all ok")
sys.exit(1 if fails else 0)
