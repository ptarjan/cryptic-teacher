#!/usr/bin/env python3
"""Full squares whose two answers share its letters by a rule of the preamble (tools/paired_squares.py: Listeners 2112, 2208, 2242, 2320, 2353)."""
import copy
import sys

import _path  # puts tools/ on sys.path
import apply_solution
import disputed_square
import full_squares
import hand_answers
import paired_squares
import preamble_grants
import puzzle_integrity
import source_rows
from _check import got_want_below as same, fails

TRIANGLES = "Lights are entered on the principle that letters clued once belong to the upper triangle of each square and those clued twice to the lower."
FLEXIBLE = ("All lights contain at least one instance where two consecutive letters must occupy the same square. Where these check with similar "
            "\u2018pairs\u2019 in other lights their order is flexible.")
HALVED = ("Each answer is to be entered in half as many squares as the word contains letters, e.g. nisi as NI/SO, cake as C/K A/E. Four of the squares "
          "contain two letters each, and these eight letters are the block-letters in the above examples. Where a square with two letters is "
          "cross-checked, the two letters may be used (and entered in the diagram) in either order.")


def light(number, direction, x, y, count):
    return {"number": number, "direction": direction, "position": {"x": x, "y": y}, "length": 2,
            "clue": {"text": "Some words", "enumeration": str(count)}}


def page(says, count=3):
    return {"id": "listener-99999", "preamble": says, "preambleGrants": [{"grants": ["fullSquares"], "words": "each square"}], "fullSquares": [],
            "dimensions": {"cols": 2, "rows": 2},
            "entries": [light(1, "across", 0, 0, count), light(3, "across", 0, 1, count), light(1, "down", 0, 0, count), light(2, "down", 1, 0, count)]}


def laid(*answers):
    return dict(zip(("1-across", "3-across", "1-down", "2-down"), (a.split("/") for a in answers)))


def squares(*holds):
    return [{"x": x, "y": y, "holds": h} for x, y, h in holds]


ONCE, PAIRS = laid("AB/C", "D/EF", "A/DH", "CG/E"), laid("AB/C", "D/FE", "BA/D", "C/EF")
same("letters clued once and twice", full_squares.worked_out(page(TRIANGLES), ONCE, set(ONCE)),
     (squares((0, 0, "AB"), (1, 0, "CG"), (0, 1, "DH"), (1, 1, "EF")), None))
same("pairs in either order", full_squares.worked_out(page(FLEXIBLE), PAIRS, set(PAIRS)), (squares((0, 0, "AB"), (1, 1, "FE")), None))
same("the same fills are refused where the page states no rule", [bool(full_squares.worked_out(page("Fill it."), a, set(a))[1]) for a in (ONCE, PAIRS)],
     [True, True])
same("and under the other's rule", [bool(paired_squares.unproved(page(FLEXIBLE), ONCE)), bool(paired_squares.unproved(page(TRIANGLES), PAIRS))],
     [True, True])
same("a letter that the other answer lacks", paired_squares.unproved(page(TRIANGLES), {**ONCE, "2-down": ["CG", "K"]}),
     "cell (1, 1) takes EF and K, which the preamble's rule does not allow")
same("an answer of another length", paired_squares.unproved(page(TRIANGLES), {**ONCE, "2-down": ["CG", "EK"]}),
     "2-down has 4 letters, and its clue counts 3")
same("a cut that the crossings do not settle", paired_squares.unproved(page(FLEXIBLE), laid("AA/A", "A/AA", "AA/A", "A/AA")),
     "the crossings let 1-across, 1-down, 2-down, 3-across be cut in more ways than one")
same("a light with no pair", paired_squares.unproved(page(FLEXIBLE, 2), laid("A/C", "D/E", "A/D", "C/E")),
     "1-across has no two letters in a square, and the preamble gives every light a pair")

# CROSSED: either order where two lights cross, a light need have no pair, and a count over the squares is the answer's.
CROSSED = ("Two consecutive letters in a light may be entered into one square, e.g. DO/U/B/LE. Where lights intersect in a double-letter square, "
           "either order of the letters may be used.")


def crossed(says=CROSSED, **counts):
    """A page whose lights of two squares count 3 letters, granted by its counts, but for `counts` ({entry id with _: count})."""
    p = page(says)
    for e in p["entries"]:
        e["clue"]["enumeration"] = str(counts.get(f"{e['direction']}_{e['number']}", 3))
    p["preambleGrants"] = [{"grants": ["fullSquares"], "why": preamble_grants.BY_COUNTS, "lights": {
        f"{e['number']}-{e['direction']}": int(e["clue"]["enumeration"]) for e in p["entries"] if e["clue"]["enumeration"] != "2"}}]
    return p


def over(p, eid="1-across"):
    return paired_squares.counts_over(p, next(e for e in p["entries"] if f"{e['number']}-{e['direction']}" == eid))


same("a light with no pair is allowed where no rule gives each one", paired_squares.unproved(crossed(across_3=2, down_2=2), laid("AB/C", "D/E", "BA/D", "C/E")), None)
same("other letters in the pair are not", paired_squares.unproved(crossed(across_3=2, down_2=2), laid("AB/C", "D/E", "AK/D", "C/E")),
     "cell (0, 0) takes AB and AK, which the preamble's rule does not allow")
same("nor an answer its count does not fit", paired_squares.unproved(crossed(across_3=2, down_2=2, across_1=4), laid("AB/C", "D/E", "BA/D", "C/E")),
     "1-across has 3 letters, and its clue counts 4")

same("a granted count, over the squares and up to twice them", [over(crossed(across_1=n)) for n in (2, 3, 4, 5)], [False, True, True, False])
ungranted, other = crossed(), crossed()
ungranted["preambleGrants"][0]["lights"].pop("1-across")
other["preambleGrants"][0]["lights"]["1-across"] = 4
same("not one the page's counts do not grant, nor another number, nor a page with no rule", [over(ungranted), over(other), over(crossed("Fill it."))], [False] * 3)
same("count_fault takes the granted count", hand_answers.count_fault(crossed()), None)
same("and stops at the others", [bool(hand_answers.count_fault(p)) for p in (ungranted, other, crossed("Fill it."), crossed(across_1=5))], [True] * 4)

# The count an answer is held to: in words, or what the paper's slip should have been.
worded = crossed()["entries"][0]
worded["clue"] = {"text": "Painter of two French towns (15, hyphen)"}
same("a count in words", paired_squares.letters(page(CROSSED), worded), 15)
source_rows.PRINTED_COUNT_WRONG["listener-99999", "1-across"] = ("4", "3", "a slip for this test")
slip, right = crossed(across_1=4, across_3=2, down_2=2), laid("AB/C", "D/E", "BA/D", "C/E")
for e in slip["entries"]:
    got = right[f"{e['number']}-{e['direction']}"]
    e.update({"solution": "".join(got), "split": "/".join(got)} if len("".join(got)) > 2 else {"solution": "".join(got)})
same("a slip on record is held to the count meant", [paired_squares.letters(slip, slip["entries"][0]), paired_squares.unproved(slip, right)], [3, None])
same("by the grant too", preamble_grants.counted_problems(slip, slip["preambleGrants"][0]), [])
slip["entries"][0]["solution"] = "ABCC"
same("and to no other", preamble_grants.counted_problems(slip, slip["preambleGrants"][0]),
     ["preambleGrants: fullSquares by the page's counts: 1-across is solved with other than the 4 letters it counts"])

# puzzle_integrity takes that slip's row only for a granted light whose letters, the count meant, lie over just its squares.
def flagged(solved, split, granted=True):
    """The findings on the slip's row where 1-across is filed as `solved`, cut as `split`."""
    p, flags = copy.deepcopy(slip), []
    p["entries"][0].update({"solution": solved, **({"split": split} if split else {})})
    if not split:
        p["entries"][0].pop("split", None)
    if not granted:
        p["preambleGrants"][0]["lights"].pop("1-across")
    puzzle_integrity.check_printed_counts(p, flags)
    return [why for _, _, why in flags]


REFUSED = ["1-across: PRINTED_COUNT_WRONG's intended (3) adds up to neither the light nor its group"]
same("a slip over full squares", flagged("ABC", "AB/C"), [])
same("not with no grant, letters other than the count meant, no cut, or a cut over other than its squares",
     [flagged("ABC", "AB/C", granted=False), flagged("ABCC", "AB/CC"), flagged("ABC", None), flagged("ABC", "A/B/C")], [REFUSED] * 4)
del source_rows.PRINTED_COUNT_WRONG["listener-99999", "1-across"]

# The print shows a pair one way round, and a light may read it the other.
PRINT = {(0, 0): "AB", (1, 0): "C", (0, 1): "D", (1, 1): "E"}
same("a pair read the other way", paired_squares.own_order(crossed(), PRINT, {"1-down": "BAD"}), ({"1-down": ["BA", "D"]}, None))
same("other letters, a letter more, letters out of their square, or a page with no such rule", [paired_squares.own_order(p, PRINT, {"1-down": word})[0] for p, word in (
    (crossed(), "AKD"), (crossed(), "BADE"), (crossed(), "DAB"), (crossed("Fill it."), "BAD"), (page(TRIANGLES), "BAD"))], [None] * 5)
same("a pair no light reads as printed", paired_squares.own_order(crossed(), PRINT, {"1-down": "BAD", "1-across": "BAC"}),
     (None, "no light reads cell (0, 0) as the print has it, AB"))

# An answer named as worked out is a reading of its squares, a pair in one of them.
same("the squares an answer vouches for", hand_answers.vouched(crossed(), {"1-across": ["AB", "C"]}, {"1-across": {"from": "ABC", "steps": []}}), {(0, 0): "AB", (1, 0): "C"})
same("none where the print has others", hand_answers.vouched(crossed(), {"1-across": ["AB", "C"]}, {"1-across": {"from": "ABD", "steps": []}}), {})

# A disputed square may be read the other way round by a light that does not settle it, where the page lets it.
CLUE = {"text": "Gypsy beast eats kind of grain", "enumeration": "7"}
GYPSY = {"definitions": [{"text": "Gypsy", "at": 0}], "wordplay": {
    "op": "container", "indicators": [{"text": "eats", "at": 12, "note": "eats shows that one piece takes another in"}],
    "parts": [{"words": "beast", "at": 6, "gives": "ZO", "note": "a zo is a cross between a yak and a cow"},
              {"op": "anagram", "indicators": [{"text": "kind of", "at": 17, "note": "kind of says the letters are loosely arranged"}], "parts": [{"words": "grain", "at": 25}]}]}}


def disputed(says=CROSSED, down="IZ/A/R/D", letter="ZI"):
    lights = [{**light(1, way, 0, 0, 7), "length": 4, "solution": split.replace("/", ""), "split": split} for way, split in (("across", "ZI/NG/A/RO"), ("down", down))]
    lights[0]["clue"] = CLUE
    return disputed_square.fault({**page(says), "entries": lights}, {
        "x": 0, "y": 0, "letter": letter, "light": "1-across", "readings": [{"by": "a", "letter": letter}, {"by": "b", "letter": "LI"}], "annotation": GYPSY},
        apply_solution.hint_proves)


same("the other order in a crossing light", disputed(), None)
same("not other letters, nor on a page with no such rule, nor for the light that settles it",
     [disputed(down="IL/A/R/D"), disputed("Fill it."), disputed(letter="IZ")],
     ["1-down does not have ZI in the square", "1-down does not have ZI in the square", "1-across does not have IZ in the square"])

# A word hidden in a clue that the crossings turn away is no rival of the answer.
HELD = {(0, 0): {"1-across": "AB", "1-down": "A"}}
same("the rule turns a word away", [paired_squares.turns_away(p, "1-down", {(0, 0): a}, HELD) for p, a in
                                   ((page(TRIANGLES), "C"), (page(TRIANGLES), "B"), (page("Fill it."), "C"))], [True, False, False])

# A page that halves its answers and prints more of its squares.
CELLS = [(0, 0), (1, 0), (0, 1), (1, 1)]


def halved(*holds):
    return paired_squares.halved_unproved(page(HALVED), {c: {"1-across": h} for c, h in zip(CELLS, holds)}, CELLS[:len(holds)])


same("what the preamble says", (paired_squares.count(page(HALVED)), full_squares.counted(page(HALVED)), full_squares.either_order(page(HALVED)),
                                full_squares.either_order(page(TRIANGLES)), paired_squares.turned(page("Five of the answers are reversed (R)."))),
     (4, {4}, True, False, 5))
same("its squares and their letters", halved("NS", "IO", "CK", "AE"), None)
same("another letter", halved("NS", "IO", "CK", "AT"), "the full squares hold T that the preamble's examples do not, and lack E")
same("too few squares", halved("NS", "IO", "CK"), "the fill makes 3, and the preamble says 4")

# The filed puzzle is held to the same.
filed = copy.deepcopy(page(TRIANGLES))
filed["fullSquares"] = full_squares.worked_out(page(TRIANGLES), ONCE, set(ONCE))[0]
for e in filed["entries"]:
    got = ONCE[f"{e['number']}-{e['direction']}"]
    e.update({"solution": "".join(got), "split": "/".join(got)})
same("a filed page that agrees", full_squares.problems(filed), [])
filed["entries"][3].update({"solution": "CGK", "split": "CG/K"})
same("one wrong letter", any("does not allow" in why for why in full_squares.problems(filed)), True)
sys.exit(1 if fails else 0)
