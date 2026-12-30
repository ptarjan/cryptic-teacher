#!/usr/bin/env python3
# A preamble's grant that names a list ("Six across entries ... wordplay only", Listener 4243) reaches the clue lines of that
# list on a page that leaves its lights open, those and no more.
#
#     python3 tests/test_line_grants.py
import _path  # puts tools/ on sys.path
import groups
import preamble_grants as G
import read_preamble
from _check import got_want_below_repr as same, fails

SAYS = "Two across entries have clues consisting of wordplay only. In down clues a letter is omitted."
SIX = {"grants": ["noDefinition"], "clues": ["across"], "count": 2, "words": "Two across entries have clues consisting of wordplay only"}
DOWN = {"grants": ["letterStep"], "clues": ["down"], "words": "In down clues a letter is omitted"}


def page(undefined=(), grants=(SIX, DOWN), **more):
    lines = [{"clue": {"text": f"Words of clue {k}", "enumeration": "3"}, "solution": "CAT",
              **({"annotation": {"definedByPreamble": True}} if k in undefined else {})} for k in range(1, 6)]
    lines[0]["heading"], lines[3]["heading"] = "Across", "Down"
    return {"id": "t-1", "preamble": SAYS, "preambleGrants": list(grants), "openGrid": True, "looseClues": True,
            "dimensions": {"cols": 3, "rows": 1}, "offGrid": lines,
            "entries": [{"number": 1, "direction": "across", "length": 3, "position": {"x": 0, "y": 0}, "clue": {"lines": []}}], **more}


LINES = [f"{k}-offgrid" for k in range(1, 6)]
same("a list's grant reaches its lines", [G.allows(page(), "noDefinition", i) for i in LINES], [True, True, True, False, False])
same("and the other list's reaches its own", [G.allows(page(), "letterStep", i) for i in LINES], [False, False, False, True, True])
same("the light a check puts a line on is granted what the line is",
     [[G.allows(groups.alone(page(), i), kind, f"{k}-across") for kind in ("noDefinition", "letterStep")] for k, i in enumerate(LINES, 1)],
     [[True, False]] * 3 + [[False, True]] * 2)
same("an answer of a line of several is the line's", G.allows(page(), "noDefinition", "2-offgrid/2"), True)
same("as many lines as the preamble counts pass", G.over_count(page(undefined=(1, 3))), [])
same("one more is refused", len(G.over_count(page(undefined=(1, 2, 3)))), 1)
same("a line may be named by its own id", [G.allows(page(grants=[{**SIX, "clues": ["2-offgrid"]}]), "noDefinition", i) for i in LINES],
     [False, True, False, False, False])
same("which is a clue of the puzzle", (G.problems(page(grants=[{**SIX, "clues": ["2-offgrid"]}])),
                                       len(G.problems(page(grants=[{**SIX, "clues": ["9-offgrid"]}])))), ([], 1))

# Where lights name their lines, a line is what its light is, whatever its place in the list.
loose = page(grants=[{**SIX, "clues": ["2-down"]}])
del loose["openGrid"]
loose["entries"] = [{"number": 2, "direction": "down", "length": 3, "position": {"x": 0, "y": 0}, "clue": {"lines": [3]}}]
same("a grant that names a light reaches the line it answers", [G.allows(loose, "noDefinition", i) for i in LINES],
     [False, False, True, False, False])
loose["preambleGrants"] = [{**SIX, "clues": ["2-across"]}]
same("and never the line whose place has the light's number", G.allows(loose, "noDefinition", "2-offgrid"), False)

shown = read_preamble.clue_list(page())
same("the reader is shown the lines under their titles, and no light with no words",
     [line for line in shown.split("\n") if not line.startswith(("2-", "5-"))],
     ["[Across]", "1-offgrid: Words of clue 1 (3) = CAT", "3-offgrid: Words of clue 3 (3) = CAT", "[Down]",
      "4-offgrid: Words of clue 4 (3) = CAT"])

# "Ten clues have no definitions" (Listener 3298), which a reader passed over.
for said, want in (("Lights are across or down. Ten clues have no definitions. Their answers include", [{"grants": ["noDefinition"], "count": 10, "words": "Ten clues have no definitions"}]),
                   ("Seven down clues lack a definition of their answers.", [{"grants": ["noDefinition"], "clues": ["down"], "count": 7, "words": "Seven down clues lack a definition"}]),
                   ("Ten clues have no definitions of more than two words.", []),
                   ("Ten clues have misprinted definitions.", []), ("Definitions are normal.", [])):
    same(f"code reads {said!r}", G.with_squares_read({"preamble": said}, []), want)
own = [{"grants": ["noDefinition"], "clues": ["1-across"], "words": "Ten clues have no definitions"}]
same("a reader's own grant stands", G.with_squares_read({"preamble": "Ten clues have no definitions."}, own), own)

raise SystemExit(1 if fails else 0)
