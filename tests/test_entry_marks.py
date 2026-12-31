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

# The stars and "rev." in the clues' printed labels, and "missing" for "omitted" (Listeners 161, 100, 80 and 49).
L = {"id": "made-3", "preamble": "There are mixed and reversed words. *Last letter missing. **Last two letters missing.", "entries": [
    light("1-across", "Lit.", 4, label="1.*"), light("2-across", "Wet land.", 3, label="2 rev.**"), light("3-across", "Lit.", 3, label="3* rev. & 4 rev."),
    light("4-across", "See 3.", 3), light("5-down", "Lit.", 3, label="5 & 6* rev."), light("6-across", "See 5.", 3), light("7-down", "Horse.", 6, label="7 *rev."),
    light("8-across", "Lit.", 3, label="8 rev. or otherwise."), light("9-across", "Animal (last letter missing).", 3, label="9. rev."),
    light("10-down", "Lit.", 4, label="10 rev. and 2 letters transposed."), light("11-down", "Lit.", 3, label="11 & 6 Ac.")]}


def labelled(eid, answer, word, *via):
    out, why = apply_solution.fill_alterations(L, {eid: {"via": list(via)}} if via else {}, {eid: word}, {eid: answer})
    return why or [(s["op"], s.get("gives")) for s in out[eid]["steps"]]


check("the marks of the printed labels", {
    "1-across": (1, False, False), "2-across": (2, False, True), "3-across": (1, False, True), "4-across": (0, False, True), "6-across": (1, False, True),
    "7-down": (1, False, True), "9-across": (0, False, True)}, entry_marks.of(L))
check("cut and turned by its label", [("deletion", "MAR"), ("reversal", None)], labelled("2-across", "MARSH", "RAM"))
refused("cut by another number than its label's stars", labelled("2-across", "MARE", "RAM"), "goes in as AM, not RAM")
check("turned by its label, cut as the preamble says", [("deletion", "GOA"), ("reversal", None)], labelled("9-across", "GOAT", "AOG"))
check("a step only the label states", [("reversal", "TAOG"), ("anagram", None)], [(op if op == "reversal" else "anagram", g) for op, g in labelled("10-down", "GOAT", "ATOG", "TAOG")])
check("words the preamble calls mixed, less a letter", [("deletion", "GOA"), ("anagram", None)], labelled("11-down", "GOAT", "OAG", "GOA"))

# A light's own label says it runs from its far end, and the preamble what is taken out first (Listener 2017).
UP = {"id": "made-2", "preamble": "Three consecutive letters are to be deleted from the answers to the Down clues.", "entries": [
    light("1-down", "Useless.", 3, label="1 UP"), light("2-down", "Plain.", 3), light("3-across", "Lit.", 3, label="3B"),
    light("4-down", "Laid.", 3, label="4 UP", cells=[{"x": 0, "y": 6}, {"x": 0, "y": 5}, {"x": 0, "y": 4}]),
    light("5-across", "Not its way.", 3, label="5 UP"), light("6-across", "The square's letter.", 3, label="6B, 7B"),
    light("8-down", "Another's number.", 3, label="1U")], "marked": [{"x": 0, "y": 6, "text": "B"}]}
check("the lights a label turns", ["1-down", "3-across"], [i for e in UP["entries"] if entry_marks.labelled_back(UP, i := f"{e['number']}-{e['direction']}")])


check("an R is read with its key only", (False, True), tuple(entry_marks.labelled_back(
    {"preamble": said, "entries": [light("1-across", "Lit.", 3, label="1.R")]}, "1-across") for said in ("R is rare.", "R=reversed, U=up.")))
def bare_r(across, down, *more):
    lights = [light(f"{n}-{way}", "Lit.", 3, label=f"{n}R") for way, ns in (("across", across), ("down", down)) for n in ns]
    return entry_marks.labelled_back({"preamble": "Remove a name.", "entries": [*lights, *more]}, "1-across")


check("bare R's on lights of both ways mean reversed, and not on few or among other letters (Listener 2264)", (True, False, False),
      (bare_r((1, 4, 7), (2, 3, 5)), bare_r((1, 4, 7), (2, 3)), bare_r((1, 4, 7), (2, 3, 5), light("9-down", "Lit.", 3, label="9M"))))
check("a U among letters that sort the clues is one of them", False, entry_marks.labelled_back(
    {"entries": [light("1-down", "Lit.", 3, label="1U"), light("2-down", "Lit.", 3, label="2M")]}, "1-down"))


def up(eid, answer, word, **top):
    out, why = apply_solution.fill_alterations({**UP, **top}, {}, {eid: word}, {eid: answer})
    return why or [(s["op"], s.get("gives")) for s in out[eid]["steps"]]


check("three letters out, then up the light", [("deletion", "SSY"), ("reversal", None)], up("1-down", "DROSSY", "YSS"))
check("only turned", [("reversal", None)], up("3-across", "TIL", "LIT"))
refused("a light with no such label", up("2-down", "DROSSY", "YSS"), "no alteration turns")
refused("one the file lays that way already", up("4-down", "DROSSY", "YSS"), "no alteration turns")
refused("other letters", up("1-down", "DROSSY", "YES"), "no alteration turns")
refused("a cut the preamble does not state", up("1-down", "DROSSY", "YSS", preamble="All is plain."), "no alteration turns")
check("the solver is told which", True, "from their far end: 1-down, 3-across. " in " ".join(solve_packet.preamble_lines(UP)))

if fails:
    raise SystemExit(len(fails))
print("all entry-mark checks passed")
