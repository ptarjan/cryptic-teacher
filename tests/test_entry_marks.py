#!/usr/bin/env python3
"""A page that marks at each clue how its answer goes in: stars for letters left off its end, "rev." or a B or U after the light's
number for one entered backwards (Listeners 314 and 374). The clues are made up."""
import _path  # puts tools/ on sys.path
import apply_solution
import entry_marks
import solve_packet
from _check import want_got_args as check, fails

LEGEND = "A hyphen between numerals indicates a composite word. *Last letter omitted."


def light(eid, text, length, **top):
    n, way = eid.split("-")
    return {"number": int(n), "direction": way, "position": {"x": 0, "y": int(n)}, "length": length, "clue": {"text": text}, **top}


P = {"id": "made-1", "preamble": LEGEND, "entries": [
    light("1-across", "* Garden tool.", 4), light("2-across", "(2B) Small child.", 3), light("3-across", "** rev. Not dry land.", 3),
    light("4-across", "(4-5B*, 6U) Two animals.", 3), light("5-across", "See 4.", 3), light("6-down", "See 4.", 3),
    light("7-down", "(7U) Rider (middle letter missing).", 4), light("8-down", "(8, 9) rev. A plain one.", 3),
    light("9-down", "Unmarked (3 words).", 3), light("10-across", "* Linked.", 3, group=["10-across", "11-across"])]}

check("the marks, a clue's own and those at the clue it goes on from", {
    "1-across": (1, False, False), "2-across": (0, False, True), "3-across": (2, False, True), "5-across": (1, False, True),
    "6-down": (0, False, True), "7-down": (0, True, True), "10-across": (1, False, False)}, entry_marks.of(P))
check("a preamble that explains no star has no marks", {}, entry_marks.of({**P, "preamble": "* An asterisk marks a proper name."}))
check("stars as the preamble counts them", {1: 1, 2: 2, 3: 3}, entry_marks.legend(
    {"preamble": "* Last letter omitted ** Last two letters omitted *** Last three letters omitted."}))


def made(eid, answer, word):
    out, why = apply_solution.fill_alterations(P, {}, {eid: word}, {eid: answer} if answer else {})
    return why or [(s["op"], s.get("gives")) for s in out[eid]["steps"]]


def refused(name, got, says):
    check(f"refused: {name}", True, any(says in str(why) for why in got) or got)


check("one mark is one step", ([("deletion", None)], [("reversal", None)]), (made("1-across", "SPADE", "SPAD"), made("2-across", "KID", "DIK")))
check("cut, then turned, with no word between given", [("deletion", "MAR"), ("reversal", None)], made("3-across", "MARSH", "RAM"))
check("so at a light another clue marks", [("deletion", "GOA"), ("reversal", None)], made("5-across", "GOAT", "AOG"))
check("its middle letter out, then turned", [("deletion", "JOEY"), ("reversal", None)], made("7-down", "JOKEY", "YEOJ"))
refused("cut by another number of letters than its stars", made("3-across", "MARE", "RAM"), "by the marks the page prints for it, MARE goes in as AM, not RAM")
refused("a letter from elsewhere left out", made("7-down", "JOKEY", "YEKO"), "goes in as YEOJ")
refused("entered forwards where the page turns it", made("2-across", "KIDS", "KID"), "goes in as SDIK")
refused("a marked answer given as if it went in whole", made("1-across", None, "SPAD"), "the page marks its answer as altered")
check("a linked light's mark may be of the whole answer", [], apply_solution.fill_alterations(P, {}, {"10-across": "CAT"}, {})[1])
refused("two steps no mark says", made("8-down", "GOAT", "AOG"), "no alteration turns")

check("a definition before a note of the missing letter is at the end", True, apply_solution._at_an_end(
    "(7u) rider (middle letter missing).", "rider", [5], "JOKEY"))
told = " ".join(solve_packet.preamble_lines(P))
check("the solver is told each", (True, True), ("3-across less its last 2 letters and backwards" in told, "8-down" not in told))

if fails:
    raise SystemExit(len(fails))
print("all entry-mark checks passed")
