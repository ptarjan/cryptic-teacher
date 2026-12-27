#!/usr/bin/env python3
# Do clues the FT printed with no numbers, or with a head misprinted, land on their lights?
#
#     python3 tests/test_ft_pdf_jigsaw.py
#
# Hand-built inputs only: the 5x5 of tests/test_ft_pdf_puzzles.py, its clues as a page's text and a
# write-up's lines. Nothing here reads the network, the PDF cache or the corpus.
import sys

import _path  # puts tools/ on sys.path
import ft_pdf_jigsaw as J
import ft_pdf_puzzles as F
from _check import got_want_expected_brackets as check, fails

# SATIN / OPERA / TENTS across; SHOOT, TWEEN, NEARS down.
GRID = [".....", ".#.#.", ".....", ".#.#.", "....."]
FILLED = ["SATIN", "H#W#E", "OPERA", "O#E#R", "TENTS"]
CLUES = [("Fire a new plant growth", "SHOOT"), ("Between the poles in Venice", "TWEEN"),
         ("Gets closer to the coast", "NEARS"), ("Fabric that is worn at night", "SATIN"),
         ("Show with voices and music", "OPERA"), ("Camping gear for the young", "TENTS")]
PAGE = ("No. 15,523 Set by JULIUS\nJOTTER PAD\nSolve the clues and fit the\nanswers into the grid\n"
        + "\n".join(f"{c} (5)" for c, _ in CLUES) + "\n$ % & (5)\nSolution 15,522")
POST = "".join(f"<p>{c} (5)</p><p>{a} (working)</p>" for c, a in CLUES)


def lights(pdf):
    return {f"{n}{d[0]}": c["clue"] for c in pdf["clues"] for n, d in c["lights"]}


def jigsaw(post=POST, letters=None, **pdf):
    return J.numbered(1, {"text": PAGE, "grid": GRID, "clues": [], "clue_lines": set(), **pdf}, post, letters, F)


got, why = jigsaw(letters=FILLED)
WANT = {"1a": "Fabric that is worn at night (5)", "1d": "Fire a new plant growth (5)",
        "2d": "Between the poles in Venice (5)", "3d": "Gets closer to the coast (5)",
        "4a": "Show with voices and music (5)", "5a": "Camping gear for the young (5)"}
check("each clue goes on the light its answer fills in the printed solution, the page's own words off the first",
      (why, got and lights(got), got and got["jigsaw"]), (None, WANT, True))
TWO_WAYS = "the answers fill the printed grid more than one way"
check("a grid that fills two ways is refused, with no printed solution to say which", jigsaw(), (None, TWO_WAYS))
check("a print that lacks letters says nothing", jigsaw(letters=["SATI#", *FILLED[1:]]), (None, TWO_WAYS))
check("an answer the print does not hold is refused",
      jigsaw(POST.replace("TENTS", "TINTS"), FILLED), (None, "the answers are not the printed solution's lights"))
check("a clue the write-up does not print is refused",
      jigsaw(POST.replace("Camping gear for the young", "Something else"), FILLED)[1],
      "no write-up line prints the clue 'Camping gear for the young (5)'")
check("no write-up: refused", jigsaw(None, FILLED)[0], None)

# No 14,195: ACROSS and DOWN in grid order, no numbers, no counts, a clue broken over two lines.
order = [CLUES[i] for i in (3, 4, 5, 0, 1, 2)]
carte = ("ACROSS\n" + "\n".join(c for c, _ in order[:3]) + "\nDOWN\nFire a new\nplant growth\n"
         + "\n".join(c for c, _ in order[4:]))
carte_post = "".join(f"<p>{a}</p><p>{c}</p>" for c, a in order)
got, why = jigsaw(carte_post, text=carte)
check("a carte blanche's clues go on the lights in number order",
      (why, got and lights(got)), (None, {k: v[:-4] for k, v in WANT.items()}))
check("a clue short: refused", jigsaw(carte_post, text=carte.rsplit("\n", 1)[0]),
      (None, "2 down clues for 3 lights"))

# A double alphabetical's letters are labels on both clues of a pair.
pairs = [f"{chr(65 + i // 2)} {'A' if i == 1 else 'The'} clue ({i % 7 + 3})" for i in range(52)]
check("letters of both clues of a pair", J.lettered(pairs)[:3], ["(A) The clue (3)", "(A) A clue (4)", "(B) The clue (5)"])
check("the second of a pair, unlettered, keeps its A and takes the pair's letter",
      J.lettered([p if i % 2 == 0 else p[2:] for i, p in enumerate(pairs)])[:2], ["(A) The clue (3)", "(A) A clue (4)"])
check("an ordinary list is left alone", J.lettered(["A clue (3)"]), ["A clue (3)"])


# Heads misprinted: a comma lost (No 14,012), a number wrong (No 14,047), no space between clues (No 14,309).
def heads(text):
    return [",".join(f"{n}{d[0]}" for n, d in c["lights"]) for c in F.parse_clues(text)["clues"]]


check("a head short of a comma, the gap's number pointing back",
      heads("ACROSS\n1, 2 3, 4 Fire (5,5,5,5)\n3 See 1\n5 Gear (5)"), ["1a,2a,3a,4a", "3a", "5a"])
check("no stub pointing back: the number is the clue's",
      heads("ACROSS\n1, 2 3, 4 Fire (5,5)\n5 Gear (5)"), ["1a,2a", "5a"])
check("two clues with no space between",
      heads("DOWN\n6 One round (3,6)7  Fear in the men (5)\n8 Gear (5)"), ["6d", "7d", "8d"])
slip = F.parse_clues("ACROSS\n1 Fabric (5)\n4, 3 Show tents (5,5)\n5 See 4\nDOWN\n1 Fire (5)\n2 Child (5)\n"
                     "3 Gets closer (5)")
fixed = F.mended_by_stub(slip)
check("a linked number no stub answers is the light whose stub names the head",
      (fixed["clues"][1]["lights"], F.grid_matches(GRID, fixed["clues"])), ([(4, "across"), (5, "across")], None))
check("a head with nothing wrong is left alone", F.mended_by_stub(fixed), None)

# Answers that share a light (No 13,947: "13, 16", "28, 16" and "4, 16", "16 See 4, 13, 28").
two = {"clues": [{"lights": [(1, "across"), (5, "across")], "clue": "One (5,5)", "enumeration": "5,5"},
                 {"lights": [(4, "across"), (5, "across")], "clue": "Two (5,5)", "enumeration": "5,5"},
                 {"lights": [(5, "across")], "clue": "See 1, 4", "enumeration": None}]}
ends = F.entries_of(two, {(1, "across"): "SATINTENTS", (4, "across"): "OPERATENTS"}, GRID)
check("a light two answers end on is filed once, its stub as printed",
      [(e["number"], e["answer"], e["clue"], e.get("run")) for e in ends],
      [(1, "SATIN", "One (5,5)", ["1-across", "5-across"]), (5, "TENTS", "See 1, 4", None),
       (4, "OPERA", "Two (5,5)", ["4-across", "5-across"])])
check("two answers that disagree on it: none",
      F.entries_of(two, {(1, "across"): "SATINTENTS", (4, "across"): "OPERATINTS"}, GRID), None)

# No 13,947's 3 down reads "See 24" and ends 21 down's answer too.
held = F.stubs_elsewhere({"entries": [
    {"number": 1, "direction": "across", "clue": {"text": "One"}, "group": ["1-across", "5-across"]},
    {"number": 4, "direction": "across", "clue": {"text": "Two"}, "group": ["4-across", "5-across"]},
    {"number": 5, "direction": "across", "clue": {"text": "See 1"}}]})
check("the answer a stub does not name lists the light in selfClued",
      [e.get("selfClued") for e in held["entries"]], [None, ["5-across"], None])

sys.exit(1 if fails else 0)
