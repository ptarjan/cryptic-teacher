#!/usr/bin/env python3
# A puzzle answered in another alphabet (`alphabet`: Listener 508 is solved in Greek): the checks and the app take the
# same letters, and a puzzle without the key is read as before.
#
#     python3 tests/test_alphabet.py
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
import _path  # puts tools/ on sys.path
os.chdir(REPO)
import annotate_check
import annotation
import apply_solution
import az_letters
import find_answer_leaks
import hand_answers
import puzzle_integrity
import puzzle_schema
import reopen_answers
import source_rows
import validate_annotations
import wordplay
from _check import got_want_below as same, fails

GREEK = {"id": "x", "alphabet": "greek"}
CAPITALS = "ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ"

same("the capitals and nothing else", "".join(c for c in map(chr, range(0x3000)) if source_rows.is_grid_answer(c, GREEK)),
     CAPITALS)
same("a plain puzzle holds none", [source_rows.is_grid_answer(w, {}) for w in ("ΝΑΙ", "YES")], [False, True])
same("an answer is held in capitals, without accents", apply_solution.as_held(GREEK, "Καππαδόκην ᾄδεις"), "ΚΑΠΠΑΔΟΚΗΝΑΔΕΙΣ")
same("a plain puzzle's as before", apply_solution.as_held({}, "Popular front"), "POPULARFRONT")
same("the schema knows the same alphabets", puzzle_schema.SCHEMA["properties"]["alphabet"]["anyOf"][0]["enum"],
     sorted(source_rows.ALPHABETS))


def flags(**keys):
    out = []
    puzzle_integrity.check_alphabet({"id": "x", **keys}, out)
    return len(out)


same("a sound key, and none", (flags(alphabet="greek"), flags()), (0, 0))
same("an unknown alphabet", flags(alphabet="klingon"), 1)
for key in ("numeric", "digits", "symbols", "lettersAsNumbers"):
    same(f"never beside {key}", flags(alphabet="greek", **{key: True}), 1)



def unclued(solution, **keys):
    """What the schema and the checks say of an unclued light of three squares down column 2 that holds `solution`."""
    puzzle = {"id": "x", "dimensions": {"cols": 3, "rows": 3}, "entries": [], **keys,
              "unclued": [{"cells": [{"x": 1, "y": y} for y in range(3)], "solution": solution}]}
    out = []
    puzzle_integrity.check_extra_cells(puzzle, out)
    return (sum("unclued[0].solution" in e for e in puzzle_schema.validate(puzzle)),
            sum("letters" in f[2] for f in out))


# A light with no number and no clue holds Greek capitals as an entry does (Listener 10).
same("a Greek unclued light", unclued("ΥΜΜ", alphabet="greek"), (0, 0))
same("... but no letters of ours", unclued("YMM", alphabet="greek"), (0, 1))
same("... and no Greek in a plain puzzle's", unclued("ΥΜΜ"), (0, 1))
same("a plain unclued light as before", unclued("YMM"), (0, 0))
same("no small letters or accents", unclued("υμμ", alphabet="greek"), (1, 1))

# A printed solution in Greek is filed only where the puzzle says it is answered so.
def printed(rows, **more):
    barred = {"id": "x", "number": 7, "dimensions": {"cols": 3, "rows": 2}, "bars": {}, "entries": [], **more}
    return hand_answers.typed_grid(barred, [{"number": 7, "caption": "Solution of No. 7", "grid": rows}])[0]
same("Greek squares in a puzzle answered in Greek", printed(["ΝΑΙ", "ΟΥΧ"], alphabet="greek"), ["ΝΑΙ", "ΟΥΧ"])
same("... not without the key", printed(["ΝΑΙ", "ΟΥΧ"]), None)
same("... nor ours with it", (printed(["NAI", "OUX"], alphabet="greek"), printed(["NAI", "OUX"])), (None, ["NAI", "OUX"]))

LIGHT = {"number": 1, "direction": "across"}
LADDER = "Each rung has five of its letters in common with the next, e.g., θαμνου, ὀμνυσα, ἀνεμος. ι subscript need nowhere be assumed."
# A Listener titled "Greek" is filed so, before a solve is spent on it.
for title, preamble, answer, want in (
        ("Greek", "*Last letter missing. **Last two letters missing.", None, "greek"), ("A Greek Crossword", "", None, "greek"),
        ("Greek. Sophocles", "", "ΝΙΚΗ", "greek"), ("Latin", "", None, None), ("Greek", "", "NIKH", None),
        ("Greek", "Greek words should be written in Latin characters.", None, None), ("It’s (Nearly) All Greek To Me", "", None, None),
        ("Graeco-Roman", "", None, None), ("Greek Tragedy", "", None, None), (None, "", None, None),
        # The title names the language among other words, and the preamble prints entries in its letters (Listener 664).
        ("Greek Word-Ladder", LADDER, None, "greek"), ("Greek Word-Ladder", LADDER, "ΘΑΜΝΟΥ", "greek"),
        ("Greek Word-Ladder", "Each rung has five of its letters in common with the next.", None, None),
        ("Greek Word-Ladder", "Each rung, like θαμνου, has five letters in common with the next.", None, None),
        ("Greek Word-Ladder", LADDER + " Answers are to be entered in English letters.", None, None),
        ("Greek Word-Ladder", LADDER, "THAMNO", None), ("Word-Ladder", LADDER, None, None)):
    page = {"id": "listener-99999", "title": title, "preamble": preamble, "entries": [{**LIGHT, **({"solution": answer} if answer else {})}]}
    same(f"the alphabet of {title}, {preamble or 'no preamble'}, {answer}", source_rows.alphabet_titled(page), want)
    same(f"  and the check asks for it: {title}, {answer}", (flags(**page), flags(**page, **({"alphabet": want} if want else {}))), (int(bool(want)), 0))
same("a view has the title in its name", source_rows.alphabet_titled({"name": "Listener crossword No 100: Greek"}), "greek")
# Listener 274, titled "Latin": an anagram of 13 Greek letters for 13 squares, which are 14 in ours.
ANAGRAM = "\u03c4\u03b5\u03bc\u03b1\u03c7\u03bf-\u03b2\u03bb\u03b1\u03c3\u03c4\u03bf\u03c5 (anagram)."
for what, clue, length, more, want in (
        ("an anagram of as many Greek letters", ANAGRAM, 13, {}, "greek"), ("one with as many of ours", ANAGRAM, 14, {}, None),
        ("letters that are as many in ours", "\u03bd\u03b9\u03ba\u03b1 (anagram)", 4, {}, None), ("words beside it", f"An agent, {ANAGRAM}", 13, {}, None),
        ("no anagram said", ANAGRAM.partition(" ")[0], 13, {}, None), ("an answer filed in ours", ANAGRAM, 13, {"solution": "ABCDEFGHIJKLM"}, None)):
    page = {"id": "listener-99999", "title": "Latin", "entries": [{**LIGHT, "length": length, "clue": {"text": clue}, **more}]}
    same(f"an alphabet a clue proves: {what}", source_rows.alphabet_clued(page), want)
    same(f"  and the check asks for it: {what}", (flags(**page), flags(**page, **({"alphabet": want} if want else {}))), (int(bool(want)), 0))
# Listener 1672: every clue is a line of Aeschylus, its answer's squares standing in the gap.
LINE, EIGHT = "\u03c0\u03ae\u03b4\u03b7\u03bc\u03b1 16, 38, 53 \u1f10\u03ba \u03bd\u03b5\u1f7c\u03c2", [{**LIGHT, "number": n} for n in range(1, 9)]
for what, lines, more, want in (
        ("every clue is Greek", [LINE] * 8, {}, "greek"), ("one clue has words of ours", [LINE] * 7 + ["A leap, \u03c0\u03ae\u03b4\u03b7\u03bc\u03b1"], {}, None),
        ("one clue is lost", [LINE] * 7 + [""], {}, None), ("too few clues", [LINE] * 7, {}, None),
        ("the answers are in our letters", [LINE] * 8, {"preamble": "Greek words should be written in Latin characters."}, None)):
    page = {"id": "listener-99999", "title": "Dramatic (K)night", **more,
            "entries": [{**e, "clue": {"text": line}} for e, line in zip(EIGHT, lines)]}
    same(f"an alphabet the clues are in: {what}", source_rows.alphabet_clued(page), want)
same("another series is not asked", flags(id="azed-9", title="Greek"), 0)
ran = {**GREEK, "solutions": {"origin": "model", "model": "opus"}, "entries": [{**LIGHT, "solution": "ΝΑΙ"}]}
same("a run's answers come with their alphabet",
     reopen_answers.with_runs_answers({"id": "x", "entries": [dict(LIGHT)]}, ran).get("alphabet"), "greek")

# The app: what each character typed gives, in a Greek puzzle and in a plain one.
APP = """
import { S } from "./web/app/state.js";
import { squareChars, squareKey } from "./web/app/text.js";
const typed = (puzzle, keys) => { S.P = puzzle; return keys.map((k) => (squareKey(k) ? squareChars(k) : "")); };
const every = Array.from({ length: 0x3000 }, (_, i) => String.fromCharCode(i));
const latin = [..."ABCDEFGHIJKLMNOPQRSTUVWXYZ"];
console.log(JSON.stringify({
  every: typed({ alphabet: "greek" }, every), latin: typed({ alphabet: "greek" }, latin),
  odd: typed({ alphabet: "greek" }, ["ά", "ς", "a", "Q", "1", "Tab", "ArrowLeft"]),
  plain: typed({}, ["a", "Z", "α", "É", "1", "Tab"]),
  pasted: (S.P = { alphabet: "greek" }, squareChars("Καππαδόκην")),
}));
"""
app = json.loads(subprocess.run(["node", "--input-type=module", "-e", APP], capture_output=True, check=True,
                                text=True).stdout)
same("the app takes the same letters as the checks", "".join(sorted(set("".join(app["every"])))), CAPITALS)
same("Latin keys reach each of them", "".join(sorted(set("".join(app["latin"])))), CAPITALS)
same("accents, a final sigma, Latin keys and no others", app["odd"], ["Α", "Σ", "Α", "", "", "", ""])
same("a plain puzzle types as before", app["plain"], ["A", "Z", "", "", "", ""])
same("pasted text", app["pasted"], "ΚΑΠΠΑΔΟΚΗΝ")
same("a typed key goes in as its letter", bool(re.search(r"typeLetter\(squareChars\(k\)\)",
                                                         Path("web/app/typing.js").read_text(encoding="utf-8"))), True)

# Hints: a piece's letters are read in the alphabet they are written in, and an English clue's as before.
same("letters of an answer or a piece, by its capitals", [az_letters.letters(t) for t in ("ΠΟΛΙΟΣ", "Ἀπό", "3π", "ω", "Rosé", "")],
     ["ΠΟΛΙΟΣ", "ΑΠΟ", "", "", "ROSE", ""])


def clue(number, direction, text, answer):
    return {"number": number, "direction": direction, "position": {"x": 0, "y": 0}, "length": len(answer),
            "clue": {"text": text}, "solution": answer}


def hint(entry, notes, **said):
    """(the view of the hint `said` on `entry`, the validator's errors that quote a note) in a Greek puzzle."""
    told = {"notes": notes, "explanation": {"surface": "A scene.", "walkthrough": "How it goes.", "definitionFit": "Why it fits."},
            "features": {"joke": "none", "aptDefinition": False}, **said}
    held = {"id": "listener-508", "alphabet": "greek", "dimensions": {"cols": 13, "rows": 12}, "entries": [entry]}
    entry = {**entry, "annotation": annotation.from_model(told, entry, held)}
    held["entries"] = [entry]
    return (annotation.view(entry["annotation"], entry, held),
            [e for e in validate_annotations.validate_puzzle(held)[1] if "names the answer" in e or "wordplay:" in e])


# Three clues of Listener 508: a container, two definitions, an anagram.
WARDEN = clue(3, "down", "Not found in grizzled warden.", "ΠΟΛΙΟΥΧΟΣ")
view, wrong = hint(WARDEN, {"grizzled": "the Greek for grey", "Not": "the Greek for not", "found in": "it stands inside"},
                   **{"def": "warden", "wp": "ins<found in>([grizzled]ΠΟΛΙΟΣ, [Not]ΟΥΧ)"})
same("a container of two Greek words", (view["type"], view["assembly"]["pieces"], wrong), (["container"], ["ΠΟΛΙ", "ΟΥΧ", "ΟΣ"], []))
for wp in ("ins<found in>([grizzled]ΠΟΛΙΟΣ, [Not]ΟΥ)", "ins<found in>([grizzled]POLIOS, [Not]OUX)"):
    try:
        hint(WARDEN, {}, **{"def": "warden", "wp": wp})
        same(f"{wp} does not give the answer", "taken", "refused")
    except wordplay.WordplayError as why:
        same(f"{wp} does not give the answer", "does not give ΠΟΛΙΟΥΧΟΣ" in str(why), True)
MUSHROOM = clue(23, "across", "Passable mushroom.", "ΙΤΟΝ")
two = {"def": ["Passable", "mushroom"]}
view, wrong = hint(MUSHROOM, {"Passable": "that can be gone through", "mushroom": "a Thracian name for one"}, **two)
same("two definitions", (view["type"], view["answer"], wrong), (["double_definition"], "ΙΤΟΝ", []))
wrong = hint(MUSHROOM, {"Passable": "ἰτόν is what can be gone through", "mushroom": "a Thracian name for one"}, **two)[1]
same("a note may not name the answer, small letters and accents or not", len(wrong), 1)
view, wrong = hint(clue(55, "across", "Accumulation of 53 and Hebrew measure.", "ΝΗΣΙΣ"),
                   {"53": "the answer there", "Hebrew measure": "a hin", "of": "made out of these"},
                   **{"def": "Accumulation", "wp": "ana<of>([53]ΣΗΣ + [Hebrew measure]ΙΝ)"})
same("an anagram", (view["assembly"]["anagrams"][0]["fodder"], wrong), ("ΣΗΣΙΝ", []))
same("a word that only holds the answer's letters is no leak", [find_answer_leaks.says(t, "ΙΤΟΝ") for t in ("ἰτόν", "ἵν", "Iton")],
     [True, False, False])
import solve_packet
same("and so is the solver", ["GREEK" in "\n".join(solve_packet.preamble_lines(p)) for p in ({"id": "listener-508", "alphabet": "greek", "entries": []},
                                                                                        {"id": "listener-508", "entries": []})], [True, False])
same("the run is told the alphabet", 'view["alphabet"] = ' in Path(annotate_check.__file__).read_text(encoding="utf-8"), True)

# The app: the same rule for a hint's pieces, and the wheel's keys.
HINT = """
import { S } from "./web/app/state.js";
import { letterOf, ownLetters } from "./web/app/text.js";
import { blockLetters, letterCount, wholeWord } from "./web/app/blocks.js";
import { wpLetters } from "./web/app/walkthrough.js";
const out = { own: ["ΠΟΛΙΟΣ", "Ἀπό", "3π", "Rosé"].map(ownLetters), whole: wholeWord("ΠΟΛΙΟΣ"), steps: wpLetters("ΟΥΧ"),
  counts: ["ΠΟΛΙΟΣ", "MAÑANA", "3π"].map(letterCount), plain: [wholeWord("Goat's"), wpLetters("Rosé")],
  hidden: blockLetters({ type: ["hidden"], answer: "ΙΤΟΝ" }, { gives: "ΙΤΟΝ", clueFragment: "x" }),
  part: blockLetters({ type: ["container"], answer: "ΙΤΟΝ" }, { gives: "ΙΤ", clueFragment: "x" }) };
S.P = {}; out.keys = ["a", "é", "π"].map(letterOf);
S.P = { alphabet: "greek" }; out.greek = ["a", "π", "1"].map(letterOf);
console.log(JSON.stringify(out));
"""
app = json.loads(subprocess.run(["node", "--input-type=module", "-e", HINT], capture_output=True, check=True, text=True).stdout)
same("the app reads a piece as the checks do", (app["own"], app["whole"], app["steps"], app["counts"]),
     (["ΠΟΛΙΟΣ", "ΑΠΟ", "", ""], "ΠΟΛΙΟΣ", "ΟΥΧ", [6, 6, 0]))
same("... an English one as ever", app["plain"], ["GOATS", "ROSE"])
same("a block that gives the whole answer keeps it back, and a part shows", (app["hidden"], app["part"]), ("", "ΙΤ"))
same("the wheel takes the puzzle's letters", (app["keys"], app["greek"]), (["A", "", ""], ["Α", "Π", ""]))

print("FAILED" if fails else "all ok")
sys.exit(1 if fails else 0)
