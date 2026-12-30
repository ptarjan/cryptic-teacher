#!/usr/bin/env python3
"""An open grid whose unused squares the solver blacks out, and whose preamble counts the clues with no definition and the
answers translated before entry (Listener 4278). The grid is made up."""
import _path  # puts tools/ on sys.path
import apply_solution
import open_grid
import preamble_grants
import puzzle_integrity
from _check import want_got_args as check, fails

SAID = ("Bars and numbers need not be shown but unused cells must be blacked out. Two clues comprise wordplay only; these must be "
        "translated into the subject's language before entry.")
GRANTS = [{"grants": ["noDefinition"], "count": 2, "words": "Two clues comprise wordplay only"},
          {"grants": ["replacedWord"], "count": 2, "words": "these must be translated into the subject's language before entry"}]


#  # C A T
#  H O G #
#  # W E B
def page(rows=((None, "C", "A", "T"), ("H", "O", "G", None), (None, "W", "E", "B")), lines=("CAT", "HOG", "WEB", "COW", "AGE"), **top):
    entries = open_grid.row_entries(["...."] * 3)
    for e, row in zip(entries, rows):
        e.update(solution="".join(ch or "" for ch in row), split="/".join(ch or "" for ch in row))
    return {"id": "x-1", "preamble": SAID, "preambleGrants": GRANTS, "blocksToAdd": True, "dimensions": {"cols": 4, "rows": 3},
            "lightPaths": "line", "openGrid": {"way": "either"}, "looseClues": True, "squareLabels": [[""] * 4] * 3, "entries": entries,
            "fullSquares": [{"x": x, "y": y, "empty": True} for y, row in enumerate(rows) for x, ch in enumerate(row) if not ch],
            "offGrid": [{"clue": {"text": f"Clue to {word}", "enumeration": str(len(word))}, "solution": word} for word in lines], **top}


STRAY = (("X", "C", "A", "T"), ("H", "O", "G", None), (None, "W", "E", "B"))
SAYS = "openGrid: the page has every unused square blacked out, and no line reads through"
check("every letter is in some answer", [], open_grid.faults(page()))
check("refused: a letter in an unused square", [f"{SAYS} [(0, 0)]"], open_grid.faults(page(STRAY)))
check("refused: an answer that others hide in part", [f"{SAYS} [(0, 1)]"], open_grid.faults(page(lines=("CAT", "WEB", "COW", "AGE"))))
check("only where the preamble speaks of unused squares", [], open_grid.faults(page(STRAY, preamble="Black out nine squares.")))
check("a bar the page prints is no letter", [(0, 0)], open_grid.unread_letters(
    page(STRAY, bars=["r...", "....", "...."]), {(0, 0): "X", (1, 0): "C", (2, 0): "A", (3, 0): "T"}, [({"solution": "CAT"}, None)]))

LINES = [f"{k}-offgrid" for k in range(1, 6)]


def undefined(*bare, **top):
    """What the fill's definitions are refused for, with none given for the lines `bare`."""
    p = page(**top)
    p["entries"] = []       # its rows have no clue: they are asked for none
    return apply_solution.check_definitions(p, {cid: "Clue" for cid in LINES if cid not in bare})


check("as many lines without a definition as the preamble counts", [], undefined("1-offgrid", "3-offgrid"))
check("refused: one more", True, "1 more than it allows" in "".join(undefined("1-offgrid", "3-offgrid", "4-offgrid")))
check("a preamble that counts none asks for none here", [], undefined(*LINES, preambleGrants=[]))


def translated(many):
    """The problems of `many` lines altered before entry, on a page whose row lets two be."""
    p = page()
    for item in p["offGrid"][:many]:
        item["alteration"] = {"from": "CHIEN", "steps": [{"op": "replacement"}]}
    row, was = {"changed": None, "most": 2}, puzzle_integrity.counts_altered
    puzzle_integrity.counts_altered = lambda pid, said: row
    try:
        puzzle_integrity.check_alterations(p, flags := [])
    finally:
        puzzle_integrity.counts_altered = was
    return [why for _, _, why in flags], preamble_grants.over_count(p)


check("two lines are other words than their answers", ([], []), translated(2))
altered, over = translated(3)
check("refused: a third", ["3 lines are altered before entry, more than the 2 the page changes"], altered)
check("and the grant is overdrawn", 1, len(over))

if fails:
    raise SystemExit(len(fails))
print("all unused-square checks passed")
