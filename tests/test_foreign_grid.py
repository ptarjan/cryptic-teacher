#!/usr/bin/env python3
# A scan's puzzle holding another puzzle's solution grid is filed over by a whole fill.
#
#     python3 tests/test_foreign_grid.py
#
# apply_solution.foreign_grid says when the held answers are given up; check_rewrite
# counts a pinned or answerTypo-corrected one as accounted for. The pins go to a
# temp file.
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import apply_solution as S
import blank_wrong_grid as B
import clue_answer_fit
import fetch_puzzle as F
import puzzle_integrity as P

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


LIGHTS = {"1-across": (0, 0, 4), "5-across": (0, 2, 4), "1-down": (0, 0, 3), "2-down": (2, 0, 3)}
#: A fill of the four lights with every crossing agreeing, and another puzzle's answers at the same lights.
FILL = {"1-across": "CART", "5-across": "TEEN", "1-down": "COT", "2-down": "RUE"}
HELD = {"1-across": "BOMB", "5-across": "SILK", "1-down": "PIG", "2-down": "ZAG"}


def puzzle(held=HELD, source="newspaper", solutions=None):
    entries = []
    for eid, (x, y, length) in LIGHTS.items():
        number, direction = eid.split("-")
        entries.append({"number": int(number), "direction": direction, "length": length,
                        "position": {"x": x, "y": y}, "clue": {"text": f"clue {eid}"},
                        **({"solution": held[eid]} if eid in held else {})})
    return {"id": "times-99999", "source": {"retrievedFrom": source},
            "dimensions": {"cols": 5, "rows": 5},
            "solutions": solutions or {"origin": "published"}, "entries": entries}


def raw(fill=FILL, claimed=tuple(HELD)):
    return {eid: {"answer": word, "definition": "x",
                  **({"answerTypo": [word, "the held word answers no part of this clue"]} if eid in claimed else {})}
            for eid, word in fill.items()}


check("a whole fill keeping none of the held answers, claiming each, gives them all up",
      S.foreign_grid(puzzle(), raw()) == HELD)
check("a partial fill does not",
      S.foreign_grid(puzzle(held={**HELD}), raw({k: v for k, v in FILL.items() if k != "2-down"})) == {})
check("a fill that disagrees at a crossing does not",
      S.foreign_grid(puzzle(), raw({**FILL, "2-down": "BUE"})) == {})
check("a source that is not a scan does not", S.foreign_grid(puzzle(source="feed"), raw()) == {})
check("a changed answer the fill does not claim wrong does not",
      S.foreign_grid(puzzle(), raw(claimed=("1-across", "5-across", "1-down"))) == {})
check("fewer than four held answers do not",
      S.foreign_grid(puzzle(held={k: HELD[k] for k in list(HELD)[:3]}), raw()) == {})
check("held answers a slip from the fill's are misreads, not another grid",
      S.foreign_grid(puzzle(held={"1-across": "CARD", "5-across": "TEEM", "1-down": "COI", "2-down": "RUF"}),
                     raw()) == {})
check("one held answer the fill keeps out of four is not nearly none",
      S.foreign_grid(puzzle(held={**HELD, "1-across": "CART"}), raw()) == {})
check("answers a model solved are not the paper's to give up",
      S.foreign_grid(puzzle(solutions={"origin": "model", "model": "m", "printed": HELD}), raw()) == {})
hinted = puzzle()
hinted["entries"][0]["annotation"] = {"definition": "x"}
check("a hint on file for a changed light keeps the held set", S.foreign_grid(hinted, raw()) == {})


def rewrite(new_words, old_words=HELD):
    flags = []
    P.check_rewrite(puzzle(held=old_words), puzzle(held=new_words), flags)
    return [f for f in flags if f[0] == "FILED"]


real_pins, rows = clue_answer_fit.PINS_FILE, dict(F.SOURCE_ANSWER_WRONG)
with tempfile.TemporaryDirectory() as tmp:
    clue_answer_fit.PINS_FILE = Path(tmp) / "wrong_grids.json"
    try:
        check("replacing every held answer is refused", bool(rewrite(FILL)))

        was = B.pin("times-99999", "another puzzle's grid", HELD)
        check("unless they are pinned as a wrong grid's", not rewrite(FILL))
        check("and the pin refuses them coming back",
              bool(clue_answer_fit.pinned_misfit(puzzle())))
        check("a pin accounts for its own words only",
              bool(rewrite(FILL, old_words={"1-across": "DUMB", "5-across": "MILD",
                                            "1-down": "DIM", "2-down": "WAX"})))
        B.unpin("times-99999", was)
        check("unpin takes the row back", clue_answer_fit.pins() == {})

        for eid in ("1-across", "5-across", "1-down"):
            F.SOURCE_ANSWER_WRONG[("times-99999", eid)] = (HELD[eid], FILL[eid], "evidence")
        check("a held answer answerTypo corrected is accounted for", not rewrite(FILL))
        check("but only for the very correction on its row",
              bool(rewrite({"1-across": "WARD", "5-across": "MEAL", "1-down": "WHY", "2-down": "RUE"})))
    finally:
        clue_answer_fit.PINS_FILE = real_pins
        F.SOURCE_ANSWER_WRONG.clear()
        F.SOURCE_ANSWER_WRONG.update(rows)

raise SystemExit(1 if fails else 0)
