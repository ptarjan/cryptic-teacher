#!/usr/bin/env python3
# CUT_POOL: a filed clue that lost words (or cut a word at a window's edge) is found from ANY cached window of a reader, not only
# the one window readings() keeps; a reading that only swaps a word, drops one or adds a stray scrap is no cut clue; an entry that
# kept no enumeration closes on the light's length.
#
#     python3 tests/test_cut_pool.py
import json
import os
import sys
import tempfile

import _path  # puts tools/ on sys.path
import mend_garbled_clues as M

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


def box(x, y, text, w=300):
    return [x, y, x + w, y + 20, text]


def window(rows, right=700):
    return {"box": [0, 0, right, 400], "words": [box(10, 30 * i, t) for i, t in enumerate(rows)]}


def entry(number, text, length, enum="", direction="across"):
    return {"number": number, "direction": direction, "length": length, "clue": {"text": text, "enumeration": enum}}


WIDE = ["1 Obvious fool, he's a sort of", "detective (9)", "2 Boy of the family cheers (5)", "3 Poor tenant gets a lift (4)",
        "4 Gives the key to open (6)"]
NARROW = ["1 Obvious fool, he's a so", "detective (9)", "2 Boy of the family cheers (5)", "3 Poor tenant gets a lift (4)",
          "4 Gives the key to open (6)"]
puzzle = {"id": "t-1", "date": "1999-01-02", "number": 1, "entries": [
    entry(1, "Obvious fool, he's a sort", 9, "9"),          # cut: a window's edge took "of detective"'s head
    entry(2, "Hoy of the family cheers", 5, "5"),           # a word the reading spells otherwise: no cut clue
    entry(3, "Poor tenant gets a lift", 4, ""),             # whole, no enumeration kept: closes on the length
    entry(4, "Gives the key", 6, "6"),                      # lost "to open": an insertion at the end
]}
with tempfile.TemporaryDirectory() as crops:
    os.makedirs(os.path.join(crops, "rapid"))
    for reader in ("ch", "en5"):
        # the first window (the one readings() would keep: the most clues) is the narrow one; the whole line is in another window
        d = window(NARROW)
        d["more"] = [window(WIDE, 900)]
        with open(os.path.join(crops, "rapid", f"1999-01-02_1.{reader}.json"), "w") as f:
            json.dump(d, f)
    pool = M.pooled(puzzle, crops)
    check("the whole clue of the wider window is pooled", any("sort of detective" in t for t in pool["1-across"]["ch"]))
    check("the narrow window's cut clue is pooled too, the whole one first", len(pool["1-across"]["ch"]) == 2 and "of detective" in pool["1-across"]["ch"][0])
    cut = M.cut_clues(puzzle, pool)
    check("a clue whose words a pooled reading goes on past is asked about", "1-across" in cut and "of detective" in cut["1-across"][1])
    check("a clue lost at its end is asked about", "4-across" in cut and cut["4-across"][1].endswith("to open"))
    check("a reading that only spells a word otherwise is not asked", "2-across" not in cut)
    check("a whole clue is not asked, an entry with no enumeration closing on the light's length", "3-across" not in cut
          and "3-across" in pool)
    done, left, rows = M.cut_mend(json.loads(json.dumps(puzzle)), {"1-across": "x", "2-across": "x"}, crops=crops)
    check("only the asked lights with a close-up are mended", list(done) == ["1-across"] and done["1-across"][1].endswith("sort of detective"))
    check("a mended light has its row", len(rows) == 1 and rows[0][0] == "t-1/1-across")

check("a word cut at a window's right edge is a fragment of the whole word", M._fragment([("fi", "fi")], [("finest", "finest?")]))
check("a word that is no head or tail of the other is no fragment", not M._fragment([("hoy", "hoy")], [("boy", "boy")]))
check("a stray letter is no word the clue lost", not M._extra_real("Their addition x up to the mark", "Their addition up to the mark")
      and M._extra_real("Their addition is up to the mark", "Their addition up to the mark"))
check("an insertion or a cut word is a lost word, a swap is not",
      M._lost_words(M.units("Fine cooking, me dish"), M.units("Fine cooking, melted dish"))
      and not M._lost_words(M.units("Backroom boy"), M.units("Backroom hoy")))
sys.exit(bool(fails))
