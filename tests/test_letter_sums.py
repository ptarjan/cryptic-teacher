#!/usr/bin/env python3
"""Clues that are sums (`sums`, tools/letter_sums.py): the arithmetic, the search, and what a hint's `sum` has to prove."""
import copy

import _path  # puts tools/ on sys.path
import clue_peek
import letter_sums as sums
import validate_annotations
import wordplay
from _check import want_got_args as check, fails


def light(n, way, x, y, answer, clue):
    return {"number": n, "direction": way, "position": {"x": x, "y": y}, "length": len(answer), "clue": {"text": clue}, "solution": answer}


WORDS = "A=1, B=2. . . Y=25, Z=0, and the lights are numbers in the scale of xxvi"
PIKE2 = sums.spelt(2 * sums.value("PIKE"), 5)
LETTERS = {"id": "listener-240", "dimensions": {"cols": 5, "rows": 2}, "preamble": f"NOTE.\u2014{WORDS}.", "sums": {"in": "letters", "words": WORDS},
           "solutions": {"origin": "model"}, "entries": [
               light(1, "across", 0, 0, PIKE2, "Twice a weapon."), light(2, "across", 0, 1, "CAT", "A third of 1 Across plus HMM.")]}
PRODUCT = "The clues give the product of the entries in each row and column"
SQUARES = {"id": "listener-4023", "dimensions": {"cols": 5, "rows": 1}, "preamble": PRODUCT + ".", "digits": True, "sums": {"in": "squares", "words": PRODUCT},
           "solutions": {"origin": "model"}, "entries": [light(1, "across", 0, 0, "BB922", "4356"), light(2, "across", 0, 1, "55007", "0")]}

VALUED = "Each clue is the product of the numerical value of its letters, when A=1, B=2 . . . Z=26"
PRODUCTS = {"id": "listener-861", "dimensions": {"cols": 7, "rows": 2}, "preamble": VALUED + ".", "sums": {"in": "product", "words": VALUED},
            "solutions": {"origin": "model"}, "entries": [light(1, "across", 0, 0, "HEPATIC", "345,600"), light(2, "across", 0, 1, "ZOO", "5,850")]}
TOTALLED = "The numbers at the end of the horizontal and vertical rows are the numerical totals of the letters in each word (A 1, B 2 . . . Z 26)"
TOTALS = {"id": "listener-1207", "dimensions": {"cols": 4, "rows": 2}, "preamble": TOTALLED + ".", "sums": {"in": "total", "words": TOTALLED},
          "solutions": {"origin": "model"}, "entries": [light(1, "across", 0, 0, "CAT", "24"), light(2, "across", 0, 1, "ZOO", "56")]}

SUMMED = "lights have been clued by summation (where A=1, B=2, . . . Z=26)"
LOOSE = {"id": "listener-1317", "dimensions": {"cols": 3, "rows": 2}, "looseClues": True, "entries": [], "sums": {"in": "total", "words": SUMMED},
         "preamble": f"The {SUMMED}; to assist the solver, the lights have been clued in alphabetical order.",
         "offGrid": [{"clue": {"text": "24"}, "solution": "CAT"}, {"clue": {"text": "56"}, "solution": "ZOO"}]}

PLACED = "Each letter in a word is given a number representing its relative position in the alphabet"
ORDER = {"id": "listener-660", "dimensions": {"cols": 8, "rows": 2}, "preamble": f"Note : {PLACED}, e.g. NAPOLEON.", "sums": {"in": "order", "words": PLACED},
         "solutions": {"origin": "published"}, "entries": [light(1, "across", 0, 0, "NAPOLEON", "4-1-8-6-3-2-7-5"), light(2, "across", 0, 1, "ELEVEN", "1-4-2-6-3-5")]}
ENCODED = "numbers, all in base 16, have been encoded, each letter always representing the same hexadecimal digit"
CODE = {"id": "listener-2878", "dimensions": {"cols": 5, "rows": 3}, "preamble": f"The clues are sums where the {ENCODED}.",
        "sums": {"in": "code", "words": ENCODED, "key": "SOLVERMATCHDBUNK"}, "solutions": {"origin": "published"}, "entries": [
            light(1, "across", 0, 0, "HANKH", "KEA + CODED + MUSE + NAME"), light(2, "across", 0, 1, "AV", "(ABACK + VERNAL + ROSES)/COLD"),
            light(3, "across", 0, 2, "ENA", "O + ROSE \u2014 EBON")]}

# The arithmetic.
check("words are numbers", (1, 26, 0, 27), tuple(map(sums.value, ("A", "AZ", "Z", "AA"))))
check("and back, as long as the light", ("ZAZ", "AZ", None, None), (sums.spelt(26, 3), sums.spelt(26, 2), sums.spelt(26, 1), sums.spelt(-1, 3)))
for text, want in (("2 + 3 * 4", 14), ("(2 + 3) * 4", 20), ("2 ^ 3 ^ 2", 512), ("10 - 3 - 2", 5), ("7 / 2 * 2", 7), ("5! / 3!", 20), ("root(10, 2 ^ 10)", 2),
                   ("root(2, 12345678987654321)", 111111111), ("rev(AB) - BA", 0), ("AQDSP / 1", sums.value("AQDSP"))):
    check(text, want, sums.work(sums.parse(text), {}))
for text in ("2 +", "(2", "2 2", "root(2, 3)", "4 / 0", "101!", "two", "rev(2)", "5D"):
    try:
        got = sums.work(sums.parse(text), {})
    except sums.SumError:
        got = "refused"
    check(f"{text} is no sum", "refused", got)
check("the numbers a clue names", {1, 6, 26, 20, 521, 10, 2}, sums.said_numbers("One-sixth, twenty-six, 521, the tenth root, twice"))

# The search, against every number tried in turn.
LEXICON = {"AB", "CD", "PIKE", "ZOO", "QUA", "EEL"}
for text, length in (("? = 2 * @", 5), ("@ = ? - 5 * n ^ 4", 3), ("? = @ / 5", 2), ("? = 600 - @", 2), ("5 * (? + 14) = CAT", 3), ("rev(?) = @ + 1", 3)):
    tree = sums.parse(text)
    slow = {(sums.spelt(k, length), w, n) for k in range(26 ** min(length, 3)) for w in (LEXICON if "@" in text else [None])
            for n in (range(1, 9) if "n" in text else [None]) if sums.true(tree, {"?": sums.spelt(k, length), "@": w}, n)}
    fast = {row for row in sums.solve(text, length, lexicon=LEXICON) if row[2] is None or row[2] < 9}
    check(f"the search of {text}", True, slow <= fast and all(sums.true(tree, {"?": a, "@": w}, n) for a, w, n in fast))
check("a pattern narrows it", {"PIKE"}, {w for _, w, _ in sums.solve("? = 2 * @", 5, pattern=PIKE2[:2] + "...", lexicon=LEXICON)})

# Totals that name no light: each answer comes to its clue, and the answers stand as the preamble says.
check("totals of no light", [], sums.page_faults(LOOSE))
check("an unsolved one", [], sums.page_faults({**LOOSE, "offGrid": [{"clue": {"text": "24"}}]}))
check("one that does not come to its clue", ["sums: the letters of CAB come to 6, and its clue is 24"],
      sums.page_faults({**LOOSE, "offGrid": [{"clue": {"text": "24"}, "solution": "CAB"}]}))
check("two out of order", ["sums: CAT stands after ZOO, and the clues are in the order of the alphabet"], sums.page_faults({**LOOSE, "offGrid": LOOSE["offGrid"][::-1]}))

# What a hint has to prove.
def said(puzzle, k, reading, note="a PIKE is a long spear"):
    e = puzzle["entries"][k]
    return " / ".join(sums.faults(puzzle, e, {"op": "sum", "reading": reading, "parts": [{"words": e["clue"]["text"], "note": note}]}))


check("a true sum", "", said(LETTERS, 0, "? = 2 * PIKE"))
for what, k, reading, note, needle in (
        ("one that is not true", 0, "? = 3 * PIKE", None, "not true"), ("a word nobody is told of", 0, "? = 2 * PIKE", "a weapon", "PIKE is not printed"),
        ("a number the clue lacks", 0, "? + 7 = 2 * PIKE + 7", None, "7 is no number"), ("one that any answer meets", 0, "? * 0 = 0", None, "another answer"),
        ("one without the answer", 0, "2 = 2", None, "no ?"), ("a light it does not name", 0, "? = 2A - 2A + 2 * PIKE", None, "no light the clue names"),
        ("a letter of the search", 0, "? = 2 * @", None, "for the search"), ("no equation", 0, "2 * PIKE", None, "with = in it")):
    got = said(LETTERS, k, reading, *([note] if note else []))
    check(f"refused: {what}", True, needle in got or got)
check("a puzzle that declares no sums", True, "only for a puzzle" in said(
    {k: v for k, v in LETTERS.items() if k != "sums"}, 0, "? = 2 * PIKE"))
check("the squares multiplied, all figures or not", ("", ""), (said(SQUARES, 0, "11 * 11 * 9 * 2 * 2 = 4356"), said(SQUARES, 1, "5 * 5 * 0 * 0 * 7 = 0")))
check("in another order", True, "in order" in said(SQUARES, 0, "11 * 9 * 11 * 2 * 2 = 4356"))
check("a clue that is not their product", True, "right side" in said(SQUARES, 0, "11 * 11 * 9 * 2 * 2 = 4357"))
check("a product is no cryptic definition", 1, len(sums.faults(SQUARES, SQUARES["entries"][0], {"op": "cryptic", "parts": [{"words": "4356"}]})))

check("the letters' values multiplied, Z 26", ("", ""), (said(PRODUCTS, 0, "8 * 5 * 16 * 1 * 20 * 9 * 3 = 345600"), said(PRODUCTS, 1, "26 * 15 * 15 = 5850")))
check("the reading made from clue and answer", "26 * 15 * 15 = 5850", sums.product_reading("5,850", "ZOO"))
check("letters in another order", True, "in order" in said(PRODUCTS, 0, "5 * 8 * 16 * 1 * 20 * 9 * 3 = 345600"))
check("a number the letters do not make", True, "right side" in said(PRODUCTS, 0, "8 * 5 * 16 * 1 * 20 * 9 * 3 = 345601"))
check("an answer the clue is not the product of", True, "multiply to 5850" in said(
    {**PRODUCTS, "entries": [light(1, "across", 0, 0, "ZOO", "5,851")]}, 0, "26 * 15 * 15 = 5851"))
check("the letters' values added, Z 26", ("", ""), (said(TOTALS, 0, "3 + 1 + 20 = 24"), said(TOTALS, 1, "26 + 15 + 15 = 56")))
check("a total out of order, multiplied, or of another word", [True] * 3, [want in said(TOTALS, 0, text) for want, text in (
    ("in order", "1 + 3 + 20 = 24"), ("in order", "3 * 1 * 20 = 60"), ("right side", "3 + 1 + 20 = 25"))])
check("a total is no form where the preamble gives products", 1, len(sums.page_faults({**PRODUCTS, "sums": {"in": "total", "words": VALUED}})))
check("nor is a product a cryptic definition", 1, len(sums.faults(PRODUCTS, PRODUCTS["entries"][0], {"op": "cryptic", "parts": [{"words": "345,600"}]})))
check("the clue with its commas is what the wordplay is written over", 'sum([345,600], "8 * 5 * 16 * 1 * 20 * 9 * 3 = 345600")',
      wordplay.render(wordplay.parse('sum([345,600], "8 * 5 * 16 * 1 * 20 * 9 * 3 = 345600")', "345,600")))

# The two kinds whose answers are proved with no hint.
check("places of letters, equal ones from left to right", [1, 4, 2, 6, 3, 5], sums.places("ELEVEN"))


def with_answer(puzzle, k, answer, **more):
    return {**puzzle, **more, "entries": [{**e, "solution": answer} if i == k else e for i, e in enumerate(puzzle["entries"])]}


for name, puzzle, wrong, needle in (("order", ORDER, "NAPOLENO", "go 4-1-8-6-3-2-5-7"), ("code", CODE, "HANKS", "comes to A7EFA in base 16")):
    check(f"{name}: a wrong answer is a fault of the page", True, any(needle in why for why in sums.page_faults(with_answer(puzzle, 0, wrong))))
    check(f"{name}: a hint is the clue and the answer", "", said(puzzle, 0, sums.clue_reading(puzzle, puzzle["entries"][0]["clue"]["text"], puzzle["entries"][0]["solution"])))
    check(f"{name}: and nothing else", True, "the clue and the answer" in said(puzzle, 0, "1 = 1"))
    check(f"{name}: no cryptic definition", 1, len(sums.faults(puzzle, puzzle["entries"][0], {"op": "cryptic", "parts": [{"words": "x"}]})))
POSITIONS = ("Each word is clued by a number, which is the sum of the positional numbers of its letters in the alphabet "
             "(A = 1, . . . , Z = 26: ABBA would be 6, and YUNX 84)")
LISTED = {"id": "listener-1119", "dimensions": {"cols": 4, "rows": 1}, "preamble": POSITIONS + ".", "sums": {"in": "total", "words": POSITIONS},
          "solutions": {"origin": "published"}, "entries": [light(1, "across", 0, 0, "UPON", "66.")]}
check("totals printed as a list of clues are the same form", [], sums.page_faults(LISTED))
check("with the full stop each ends in", "", said(LISTED, 0, "21 + 16 + 15 + 14 = 66"))
check("and are held as tightly", [True] * 3, [want in said(p, 0, text) for p, want, text in (
    (LISTED, "right side", "21 + 16 + 15 + 14 = 67"), (LISTED, "in order", "16 + 21 + 15 + 14 = 66"),
    (with_answer(LISTED, 0, "UPAN"), "add to 52", "21 + 16 + 1 + 14 = 66"))])
FOR_EACH = ("the number for each word being the sum of the positional numbers of its letters in the alphabet "
            "(A=1, . . ., Z=26: the clue to ABBA would be 6, and to YUNX 84")
check("and so worded, of the words clued by numbers alone", [], sums.page_faults({**LISTED, "preamble": FOR_EACH + ".).", "sums": {"in": "total", "words": FOR_EACH}}))
placed = with_answer(LISTED, 0, "UPON")
placed["entries"][0]["clue"]["text"] = "=1-25=66;"
check("a total printed after the squares of its word", "", said(placed, 0, "21 + 16 + 15 + 14 = 66"))
placed["entries"][0]["clue"]["text"] = "= 1-25 = 66;"
check("and so printed with spaces", "", said(placed, 0, "21 + 16 + 15 + 14 = 66"))
check("a number that is not said to be such a sum is none", 1, len(sums.page_faults({**LISTED, "sums": {"in": "total", "words": "Each word is clued by a number"}})))
check("a long dash is a minus", "O + ROSE - EBON = ENA", sums.clue_reading(CODE, CODE["entries"][2]["clue"]["text"], "ENA"))
for what, more in (("a code with no key", {}), ("a key with a letter twice", {"key": "SOLVERMATCHDBUNS"})):
    check(f"refused: {what}", 1, len(sums.page_faults({**CODE, "sums": {"in": "code", "words": ENCODED, **more}})))
check("an unsolved one needs no key yet", [], sums.page_faults({**CODE, "sums": {"in": "code", "words": ENCODED}, "entries": [
    {k: v for k, v in e.items() if k != "solution"} for e in CODE["entries"]]}))
check("a letter with no digit", True, "stands for no digit" in " ".join(sums.page_faults(with_answer(CODE, 0, "ZANKH"))))
check("a key on another kind", 1, len(sums.page_faults({**LETTERS, "sums": {**LETTERS["sums"], "key": "SOLVERMATCHDBUNK"}})))

# The form: written, stored, tried and read back.
tree = wordplay.parse('sum([Twice a weapon.], "? = 2 * PIKE")', "Twice a weapon.")
check("written as it was read", 'sum([Twice a weapon.], "? = 2 * PIKE")', wordplay.render(tree))
check("--try takes figures", True, "ok, the letters come out" in clue_peek.try_wp(SQUARES, "2-across", 'sum([0], "5 * 5 * 0 * 0 * 7 = 0")'))
check("--try on a numerical says that it takes no hints", True, "takes no hints" in clue_peek.try_wp(
    {**{k: v for k, v in SQUARES.items() if k != "sums"}, "numeric": True}, "2-across", "cd([0])"))
check("--try proves it", True, "not true" in clue_peek.try_wp(LETTERS, "1-across", 'sum([Twice a weapon.], "? = 3 * PIKE")'))
try:
    wordplay.evaluate(wordplay.parse('ana<Twice>(sum([a], "2 = 2"))', "Twice a weapon."), PIKE2)
    got = "taken"
except wordplay.WordplayError as err:
    got = str(err)
check("a sum is the whole of a wordplay", True, "whole wordplay" in got or got)
hinted = copy.deepcopy(LETTERS)
hinted["entries"][0]["annotation"] = {"wordplay": {"op": "sum", "reading": "? = 3 * PIKE", "parts": [{"words": "Twice a weapon.", "at": 0, "note": "PIKE"}]}}
check("the validator works it out", True, any("not true" in why for why in validate_annotations.tree_view(hinted)[1]))

# The puzzle's own flag.
check("sound flags", [[]] * 6, [sums.page_faults(p) for p in (LETTERS, SQUARES, PRODUCTS, TOTALS, ORDER, CODE)])
for what, more in (("words the preamble lacks", {"sums": {"in": "letters", "words": "A=1, Z=0, scale of 26"}}), ("another kind", {"sums": {"in": "roman", "words": WORDS}}),
                   ("words that say no sum", {"sums": {"in": "squares", "words": WORDS}}), ("a numerical", {"numeric": True})):
    check(f"refused: {what}", 1, len(sums.page_faults({**LETTERS, **more})))

# Totals printed in letters, and a multiplication in the same ones that proves what each stands for (Listener 1236).
CODING = "the resulting number represents the sum of the positional numbers of its letters (A = 1, B = 2 - - - Z = 26)"
SUM = "Below is a problem in multiplication (the letters represent numbers). A B C D / E F C / E E D C C / G F F F F / H K E E E / B G A A E E C"
IN_CODE = (("= KF = 1D", "TRUST"), ("= AE = 2D", "RULER"), ("= GB = 3D", "ULNAE"), ("= CE = 4D", "SEATS"), ("= FD = 5D", "TRESS"), ("= CD", "EULER"))


def in_code(lines=IN_CODE, key="?DHBEGCAFK", preamble=f"When a light has been evaluated {CODING}. {SUM} _Note_ one stands for a number."):
    return {"id": "listener-1236", "dimensions": {"cols": 5, "rows": 5}, "preamble": preamble, "looseClues": True, "entries": [],
            "sums": {"in": "total", "words": CODING, **({"key": key} if key else {})},
            "offGrid": [{"clue": {"text": clue}, **({"solution": answer} if answer else {})} for clue, answer in lines]}


check("the key is worked out", ("?DHBEGCAFK", None), sums.found_key(in_code(key=None)))
check("totals and multiplication true by it", [], sums.page_faults(in_code()))
check("unsolved, with no key", [], sums.page_faults(in_code([(clue, "") for clue, _ in IN_CODE], key=None)))
check("a key before the answers", ["sums: `key` is for the solver to find, and the page has no answers yet"],
      sums.page_faults(in_code([(clue, "") for clue, _ in IN_CODE])))
check("two figures changed about", True, "sums: the letters of TRUST come to 98, and its clue KF is 89 by `key`" in sums.page_faults(in_code(key="?DHBEGCAKF")))
check("a letter in no clue changed about", ["sums: the page's multiplication is not true by `key`"], sums.page_faults(in_code(key="HD?BEGCAFK")))
for what, key in (("one letter twice", "KDHBEGCAFK"), ("none", None), ("nine", "DHBEGCAFK")):
    check(f"a key that is no code: {what}", True, "ten letters, all different" in sums.page_faults(in_code(key=key))[0])
check("a letter left out", ["sums: `key` has no figure for H"], sums.page_faults(in_code(key="?D?BEGCAFK")))
OTHER = (("= KF = 1D", "TRUSS"), *IN_CODE[1:])
check("an answer of another total", True, "sums: the letters of TRUSS come to 97, and its clue KF is 98 by `key`" in sums.page_faults(in_code(OTHER)))
check("a letter of two figures", (None, True), (sums.found_key(in_code(OTHER))[0], "in one total and" in sums.found_key(in_code(OTHER))[1]))
check("a page with no multiplication in letters has no such key", True, "sums: `key` is the code of a puzzle in code" in
      sums.page_faults(in_code(preamble=f"When a light has been evaluated {CODING}.")))
check("totals in figures take none", ["sums: `key` is the code of a puzzle in code"], sums.page_faults({**LOOSE, "sums": {**LOOSE["sums"], "key": "?DHBEGCAFK"}}))

if fails:
    raise SystemExit(len(fails))
print("all sums checked")
