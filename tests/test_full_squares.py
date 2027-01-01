#!/usr/bin/env python3
# Squares that take more than one letter (tools/full_squares.py): `fullSquares`, its preamble grant or the paper's
# slip, and an answer cut by `split`. A clash stands only where the puzzle lists the square and somebody other than us
# says so; a puzzle without the key is checked as before.
#
#     python3 tests/test_full_squares.py
import _path  # puts tools/ on sys.path
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import contextlib
import copy
import io
import json
import sys
import tempfile
from pathlib import Path

import apply_solution
import cloud_burn
import full_squares
import hand_answers
import preamble_grants
import puzzle_integrity
import puzzle_paths
import puzzle_schema
import puzzle_tags
import reopen_answers
import second_look
import shims
import validate_committed
from _check import detailed_got as check, fails

PREAMBLE = "Where letters clash, enter both (Across then Down)."
GRANT = {"grants": ["fullSquares"], "words": "Where letters clash, enter both"}
#  C A T      1-down is COB, so it clashes with 4-across AXE in the first square of the second row.
#  A X E
#  B E D
ANSWERS = {"1-across": "CAT", "4-across": "AXE", "5-across": "BED", "1-down": "COB", "2-down": "AXE", "3-down": "TED"}
CLUES = {"1-across": ((0, 0), "Pet found in scatter"), "4-across": ((0, 1), "Chop with a new exercise"),
         "5-across": ((0, 2), "Plot to sleep here"), "1-down": ((0, 0), "Male swan ate corn"),
         "2-down": ((1, 0), "Cut down a tenth edition"), "3-down": ((2, 0), "Boy is one of the Kennedys")}
CLASH = {"x": 0, "y": 1, "holds": "AO"}
SLIP = {**CLASH, "slip": {"words": "The answers at 4 across and 1 down disagree in one square.",
                          "url": "https://blog.example.com/p"}}


def puzzle(answers=ANSWERS, preamble=PREAMBLE, solutions=None, **top):
    entries = []
    for eid, ((x, y), text) in CLUES.items():
        n, d = eid.split("-")
        cut = answers.get(eid)
        entries.append({"number": int(n), "direction": d, "position": {"x": x, "y": y}, "length": 3,
                        "clue": {"text": text, "enumeration": str(len((cut or "xxx").replace("/", "")))},
                        **({"solution": cut.replace("/", "")} if cut else {}),
                        **({"split": cut} if cut and "/" in cut else {})})
    return puzzle_schema.order({
        "id": "listener-1", "number": 1, "date": "2000-01-01", "setter": "Anon",
        **({"preamble": preamble} if preamble else {}), "dimensions": {"cols": 3, "rows": 3},
        "source": {"publisher": "Listener", "retrievedFrom": "newspaper", "acquiredBy": "tools/file_gale_listener.py",
                   "acquiredOn": "2026-01-01", "gridOrigin": "published", "url": "https://example.com/1"},
        "solutions": solutions or {"origin": "published"}, **top, "entries": entries})


def wrong(p):
    """What the whole-puzzle checks and the schema say of `p` (the gate of every write)."""
    flags = []
    puzzle_integrity.check_puzzle(p, puzzle_integrity.newest_today(), flags)
    return " | ".join([what for _, _, what in flags] + puzzle_schema.validate(p))


#: What the checks say of the little grid itself, clash or none: no rule here is about that.
BASE = wrong(puzzle({**ANSWERS, "1-down": "CAB"}))


def news(p):
    return " | ".join(w for w in wrong(p).split(" | ") if w and w not in BASE.split(" | "))


def passes(name, p):
    check(name, not news(p), news(p))


def refused(name, p, says):
    check(name, says in news(p), news(p) or "nothing")


meant = {"preambleGrants": [GRANT]}
agree = {**ANSWERS, "1-down": "CAB"}

# --- as before without the key
got = news(puzzle())
check("a clash without the key fails, in the words it always had",
      got == "cell (0, 1): crossing letters disagree — 1-down=O, 4-across=A", got)
refused("a grant alone lets no clash by", puzzle(**meant), "crossing letters disagree")
refused("a split without the key fails", puzzle({**agree, "5-across": "B/REA/D"}), "has no fullSquares")

# --- the setter meant it
good = puzzle(**meant, fullSquares=[CLASH])
passes("a listed clash the preamble grants passes", good)
refused("a listed clash with no grant fails", puzzle(fullSquares=[CLASH]), "no words of the preamble")
refused("another clash is still refused", puzzle({**ANSWERS, "3-down": "TAD"}, **meant, fullSquares=[CLASH]),
        "cell (2, 1): crossing letters disagree")
refused("a letter the square does not hold fails", puzzle(**meant, fullSquares=[{**CLASH, "holds": "AE"}]), "puts O there")
refused("a letter no light uses fails", puzzle(**meant, fullSquares=[{**CLASH, "holds": "AOE"}]), "no light uses its E")
refused("an idle square fails", puzzle(**meant, fullSquares=[CLASH, {"x": 1, "y": 1, "holds": "XY"}]), "nothing clashes")
refused("a square off every light fails", puzzle(**meant, fullSquares=[CLASH, {"x": 7, "y": 1, "holds": "XY"}]),
        "no light covers it")
refused("a square listed twice fails", puzzle(**meant, fullSquares=[CLASH, {**CLASH, "holds": "OA"}]), "listed twice")
counted = {"preambleGrants": [{**GRANT, "count": 2}]}
refused("a wrong count fails", puzzle(**counted, fullSquares=[CLASH]), "the preamble says 2")
two = [CLASH, {"x": 1, "y": 2, "holds": "REA"}]
cut = {**ANSWERS, "5-across": "B/REA/D"}
passes("the right count passes, a cut answer in it", puzzle(cut, **counted, fullSquares=two))
refused("a cut in a square not listed fails", puzzle(cut, **meant, fullSquares=[CLASH]), "does not list the square")
bad = puzzle(cut, **meant, fullSquares=two)
next(e for e in bad["entries"] if "split" in e)["split"] = "BR/EAD"
refused("a cut into another number of squares fails", bad, "cut into its 3 squares")
half = {k: v for k, v in ANSWERS.items() if k != "1-down"}
passes("a square whose crossing is not answered yet is not judged idle", puzzle(half, **meant, fullSquares=[CLASH]))
for spoilt in ({**GRANT, "clues": ["across"]}, {**GRANT, "grants": ["fullSquares", "noDefinition"]}):
    said = preamble_grants.problems(puzzle(preambleGrants=[spoilt]))
    check("a grant for squares is an item of its own, with no clues", any("item of its own" in w for w in said), said)
passes("a printed letter of a full square is one it holds",
       puzzle(**meant, fullSquares=[CLASH], printed=[{"x": 0, "y": 1, "letter": "O"}]))
refused("... and no other", puzzle(**meant, fullSquares=[CLASH], printed=[{"x": 0, "y": 1, "letter": "E"}]), "printed E")

# --- a square the setter leaves empty, and an unclued light cut the same way
gap = {"x": 1, "y": 1, "empty": True}
jumped = {**agree, "4-across": "A//E", "2-down": "A//E"}
passes("a square both answers jump passes", puzzle(jumped, **meant, fullSquares=[gap]))
refused("... and fails where one of them writes in it", puzzle({**jumped, "2-down": "AXE"}, **meant, fullSquares=[gap]),
        "puts X there")
refused("a jump over a square not listed fails", puzzle(jumped, **meant, fullSquares=[CLASH]), "does not list the square")
ring = {"cells": [{"x": x, "y": 1} for x in range(3)], "solution": "AE", "split": "A//E"}
passes("an unclued light is cut", puzzle(jumped, **meant, fullSquares=[gap], unclued=[ring]))
refused("... into its own number of squares", puzzle(jumped, **meant, fullSquares=[gap], unclued=[{**ring, "split": "A/E"}]),
        "cut into its 3 squares")

# --- [] on a puzzle not solved yet
first = {"1-across": "CAT"}
passes("[] passes on a puzzle not solved", puzzle(first, **meant, fullSquares=[]))
refused("[] with no grant fails", puzzle(first, fullSquares=[]), "no words of the preamble")
refused("[] on a solved puzzle fails", puzzle(agree, **meant, fullSquares=[]), "list the squares")
check("[] outlives a write's prune", puzzle_schema.prune({"fullSquares": []}) == {"fullSquares": []})
check("the browser is told of it", shims.browser_puzzle(puzzle(first, **meant, fullSquares=[])).get("fullSquares") == [])

# --- the paper slipped
passes("a slip between two sourced answers passes", puzzle(preamble=None, fullSquares=[SLIP]))
passes("... its words may name the answers instead", puzzle(preamble=None, fullSquares=[
    {**SLIP, "slip": {**SLIP["slip"], "words": "Azed has AXE crossing cob here, which cannot be"}}]))
for words in ("There is a mistake somewhere in this grid", "4 across is wrong here", "The answers at 14 across and 1 down"):
    refused(f"a slip whose words are {words!r} fails", puzzle(preamble=None, fullSquares=[
        {**SLIP, "slip": {**SLIP["slip"], "words": words}}]), "name neither")
for gone in ("words", "url"):
    said = puzzle_schema.validate(puzzle(preamble=None, fullSquares=[
        {**SLIP, "slip": {k: v for k, v in SLIP["slip"].items() if k != gone}}]))
    check(f"a slip with no {gone} fails", any("fullSquares" in w and gone in w for w in said), said)
model = {"origin": "model", "model": "claude-x", "date": "2026-01-01", "check": "6 entries", "printed": half}
refused("a slip with a model's own answer fails", puzzle(preamble=None, solutions=model, fullSquares=[SLIP]),
        "no source gave the answer at 1-down")
for mark in ({"printed": ANSWERS}, {"graded": {"1-down": "fifteensquared"}}, {"hand": {"1-down": "2026-01-01"}}):
    said = full_squares.problems(puzzle(preamble=None, solutions={**model, **mark}, fullSquares=[SLIP]))
    check(f"... passes once solutions.{next(iter(mark))} vouches for it", not said, said)
refused("a slip with a light left blank fails", puzzle(half, preamble=None, fullSquares=[SLIP]), "both entries answered")
refused("a slip with a cut answer fails", puzzle({**ANSWERS, "4-across": "AA/X/E"}, preamble=None, fullSquares=[SLIP]),
        "one letter each")

# --- the paper's count may be of the squares or of the letters, and no other number
for count, says in ("3", ""), ("5", ""), ("4", "clue says (4) = 4, answer holds 5"):
    counted = puzzle(cut, **meant, fullSquares=two)
    counted["entries"][2]["clue"]["enumeration"] = count
    got = news(counted)
    check(f"BREAD in three squares, counted ({count}): {says or 'passes'}", says in got if says else not got, got)

# --- the fill: a clash refused as before; listed squares and a cut answer go through
told = apply_solution.check_fill(puzzle(first, **meant, fullSquares=[]), ANSWERS)[2]
check("a fill's clash is refused with []", any("disagree" in w for w in told), told)
told = apply_solution.check_fill(puzzle(first, **meant, fullSquares=two), cut)
check("a fill passes on squares listed first, its answer given cut", not told[2] and told[1] == 9, told[2])
told = apply_solution.check_fill(puzzle(first, **meant, fullSquares=two), {**ANSWERS, "5-across": "BREAD"})[2]
check("... uncut, it is told how to cut it", any("DO/U/B/LE" in w for w in told), told)
told = apply_solution.check_fill(puzzle(agree), {**agree, "5-across": "B/REA/D"})[2]
check("... and a cut means nothing on another puzzle", any("5 letters, grid wants 3" in w for w in told), told)
held = apply_solution.with_split(puzzle(**meant, fullSquares=two), puzzle()["entries"][2], "B/REA/D")
check("a cut answer is stored whole beside its split", (held["solution"], held["split"]) == ("BREAD", "B/REA/D"), held)

# --- where one letter of a clash is kept (Listener 4266) no square is full: the answer that loses its letter is altered
kept = {**ANSWERS, "4-across": ANSWERS["1-down"][1] + ANSWERS["4-across"][1:]}
told = apply_solution.check_fill(puzzle(first), kept)[2]
check("the kept letter in both answers leaves no clash", not told, told)
altered = puzzle(kept)
altered["entries"][1]["alteration"] = {"from": ANSWERS["4-across"], "steps": [{"op": "substitution"}]}
flags = []
puzzle_integrity.check_alterations(altered, flags)
check("... and the altered answer stands as a substitution", not flags and not full_squares.problems(altered), flags)

# --- a complete fill files the squares it proves (full_squares.worked_out, apply_solution.main)
DEFS = {"1-across": "Pet", "4-across": "Chop", "5-across": "Plot", "1-down": "Male swan", "2-down": "Cut down", "3-down": "Boy"}
once = {"preambleGrants": [{**GRANT, "count": 1}]}
blank = {"solutions": {"origin": "unsolved"}}


def solve(p, answers=ANSWERS, defs=DEFS):
    """(the puzzle filed or None, what was printed) when the fill `answers` lands on `p`, unwritten."""
    filed, said = [], io.StringIO()
    real = {k: getattr(apply_solution, k) for k in ("resolve_puzzle", "read_puzzle_file", "write_puzzle_file")}
    apply_solution.resolve_puzzle, apply_solution.read_puzzle_file = lambda n: "x", lambda path: copy.deepcopy(p)
    apply_solution.write_puzzle_file = lambda path, new, generator=None: filed.append(new) or path
    try:
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(said):
            to = Path(tmp) / "fill.json"
            to.write_text(json.dumps({eid: {"answer": a, **({"definition": defs[eid]} if eid in defs else {})}
                                      for eid, a in answers.items()}))
            sys.argv = ["apply_solution.py", "1", "--fill", str(to), "--model", "test", "--no-reindex"]
            with contextlib.suppress(SystemExit):
                apply_solution.main()
    finally:
        for k, v in real.items():
            setattr(apply_solution, k, v)
    return (filed or [None])[0], said.getvalue()


unsolved = puzzle({}, **once, **blank, fullSquares=[])
now, said = solve(unsolved)
check("a fill that makes as many clashes as the preamble counts files them", bool(now) and now["fullSquares"] == [CLASH], said)
if now:
    check("... with every answer", {full_squares.entry_id(e): e["solution"] for e in now["entries"]} == ANSWERS, said)
    check("... which the checks of every write pass", not full_squares.problems(now), full_squares.problems(now))
    check("the hint run that follows may keep them", full_squares.filed_by_fill(unsolved, now))
    byhand = {**now, "fullSquares": [{**CLASH, "holds": "OA"}]}
    check("... and no others", not full_squares.filed_by_fill(unsolved, byhand))
    check("no answer of a fill that proves its squares goes back alone", reopen_answers.reopenable(now) == [])
    check("... but one on squares somebody listed may", reopen_answers.reopenable(byhand) != [])
    ran = copy.deepcopy(byhand)
    ran["entries"][0].update(split="x/y", alteration={"from": "word"})
    back = reopen_answers.with_runs_answers(copy.deepcopy(unsolved), ran)
    top = full_squares.entry_id(ran["entries"][0])
    check("a run's answers come with their cuts and the words they alter",
          all(back["entries"][0].get(k) == ran["entries"][0][k] for k in reopen_answers.ANSWER_KEYS))
    check("... and one sent back leaves none of it", not set(reopen_answers.ANSWER_KEYS) & set(
        reopen_answers.reopen(back, [top], force=True)["entries"][0]))
for name, start, answers, defs, says in [
        ("one wrong answer makes a clash too many", unsolved, {**ANSWERS, "3-down": "TAD"}, DEFS, "makes 2, the preamble says 1"),
        ("a clash with no grant is refused as ever", puzzle({}, **blank), ANSWERS, DEFS, "crossing letters disagree"),
        ("one clash and no count proves nothing", puzzle({}, **meant, **blank, fullSquares=[]), ANSWERS, DEFS, "does not say how many"),
        ("... and the refusal says how a person files the square", puzzle({}, **meant, **blank, fullSquares=[]), ANSWERS, DEFS,
         "hand_answers.py --squares FILE --apply"),
        ("a clashing answer needs its definition", unsolved, ANSWERS, {k: v for k, v in DEFS.items() if k != "1-down"},
         "no definition is given for 1-down"),
        ("a fill with a light left out proves nothing", unsolved, {k: v for k, v in ANSWERS.items() if k != "5-across"}, DEFS,
         "5-across: no answer given"),
        ("no clash at all is not the count", unsolved, agree, DEFS, "list the squares")]:
    now, said = solve(start, answers, defs)
    check(name, now is None and says in said, said)
# --- one letter out and the rest rearranged: two steps the preamble states (listener-3830)
TAKEN = "Certain answers must have a letter removed; the grid entry is a word formed by rearranging the remaining letters."
got, why = apply_solution.altered({"preamble": TAKEN}, "5-down", "HARPIST", "ASHPIT")
check("a letter removed and the rest rearranged is worked out",
      got == {"from": "HARPIST", "steps": [{"op": "deletion", "gives": "HAPIST"}, {"op": "anagram"}]}, why)
for name, preamble, frm, to in (("only where the preamble says both", "Certain answers must have a letter removed.", "HARPIST", "ASHPIT"),
                                ("one letter only", TAKEN, "HARPISTS", "ASHPIT"), ("no other letter put in", TAKEN, "HARPIST", "ASHPOT")):
    check(f"... {name}", apply_solution.altered({"preamble": preamble}, "5-down", frm, to)[0] is None)
# --- "forming the light from the remaining letters" states the rearranging with no word for it (listener-1666)
for preamble in ("They are obtained from the clued across words by removing the initial letter and forming the light from the remaining letters.",
                 "Remove one letter: the light is formed from the remaining letters.",
                 "One letter of each answer is dropped, making another word with the other letters."):
    got, why = apply_solution.altered({"preamble": preamble}, "1-across", "JOBBER", "BEROB")
    check(f"rearranging said as forming a light: {preamble}",
          got == {"from": "JOBBER", "steps": [{"op": "deletion", "gives": "OBBER"}, {"op": "anagram"}]}, why)
for preamble in ("They are obtained from the clued across words by removing the initial letter.",
                 "The initial letter is removed. The remaining letters are entered.",
                 "One letter is removed, forming the light from the remaining letters in order.",
                 "One letter is removed from each. The remaining letters form a quotation."):
    check(f"... and is not read where unsaid: {preamble}",
          apply_solution.altered({"preamble": preamble}, "1-across", "JOBBER", "BEROB")[0] is None)
# --- a light of one square has no stroke to cut its answer at (listener-3415's lowest row)
lone = {"length": 1, "number": 9, "direction": "across", "position": {"x": 0, "y": 0}}
check("a light of one square holds a whole word where squares may", full_squares.laid({"fullSquares": []}, lone, "GOLD", str) == ["GOLD"])
check("... and nowhere else", full_squares.laid({}, lone, "GOLD", str) == list("GOLD"))
check("a puzzle with no grant is told of no proof", "not proved" not in solve(puzzle({}, **blank))[1])


def grid(rows, downs, count=None, cuts=None, split=(), unclued=None, preamble=""):
    """worked_out of a square grid of whole rows and columns: `cuts` gives an answer's parts, by entry id. `unclued`: the one
    entry id with no clue text."""
    lay, entries = {}, []
    for way, lines in (("across", rows), ("down", downs)):
        for i, line in enumerate(lines):
            at = {"x": 0, "y": i} if way == "across" else {"x": i, "y": 0}
            entries.append({"number": i + 1, "direction": way, "position": at, "length": len(rows), "solution": line,
                            "clue": {"missing": True} if f"{i + 1}-{way}" == unclued else {"text": "A clue"}})
            lay[f"{i + 1}-{way}"] = (cuts or {}).get(f"{i + 1}-{way}") or list(line)
    grants = [{**GRANT, **({"count": count} if count else {})}]
    marked = [{"x": x, "y": y, "stroke": "/", "split": True} for x, y in split]
    return full_squares.worked_out({"preamble": preamble, "preambleGrants": grants, "entries": entries, "marked": marked}, lay)


def down(rows, change):
    """The columns of `rows`, with the letters `change` ({(x, y): letter}) in place of theirs."""
    return ["".join(change.get((x, y), rows[y][x]) for y in range(len(rows))) for x in range(len(rows))]


def stepped(rows, squares):
    return {(x, y): chr((ord(rows[y][x]) - 64) % 26 + 65) for x, y in squares}


ROWS = ["STOAT", "HAZEL", "ARENA", "ROBIN", "PLANE"]
near = stepped(ROWS, [(0, 0), (1, 1), (2, 1), (3, 2), (4, 3), (0, 4), (2, 4)])
got, why = grid(ROWS, down(ROWS, near))
check("clashes all one step apart need no count, Z next to A", len(got) == 7 and {"x": 2, "y": 1, "holds": "ZA"} in got, why)
got, why = grid(ROWS, down(ROWS, {**near, (3, 0): "Q"}))
check("... one more by another step is a wrong answer's", not got and "same steps apart" in why, why)
got, why = grid(ROWS, down(ROWS, dict(list(near.items())[:5])))
check("... and five prove nothing", not got and "the 5 clashes" in why, why)
# --- the page prints which squares are split (Listener 2584)
halved_at = {(1, 1): "R", (3, 2): "D"}
got, why = grid(ROWS, down(ROWS, halved_at), split=[(1, 1), (3, 2), (4, 4)])
check("clashes in the squares the page prints split are the setter's", got == [
    {"x": 1, "y": 1, "holds": "AR"}, {"x": 3, "y": 2, "holds": "ND"}], why)
got, why = grid(ROWS, down(ROWS, halved_at), split=[(1, 1)])
check("... and one anywhere else is a wrong answer's", not got and "clash at [(3, 2)]" in why, why)
SIX = ["SECOND", "ATTAIN", "TIMBER", "RANDOM", "OFFICE", "WINTER"]
got, why = grid(SIX, down(SIX, stepped(SIX, [(x, 0) for x in range(6)])))
check("... nor do six that are one answer's", not got and "in several answers" in why, why)
got, why = grid(ROWS, down(ROWS, {(0, 0): "X", (1, 0): "Q", (2, 0): "Y"}), count=3)
check("an answer may clash more often than it agrees", len(got) == 3, why)
got, why = grid(ROWS, down(ROWS, {(0, 0): "X", (1, 0): "Q", (2, 0): "Y", (3, 0): "Z"}), count=4)
check("... but not nearly everywhere, whatever the count", not got and "1-across disagrees at 4 of its 5" in why, why)
# --- the page says no unclued answer has any of its clashes (Listener 3569)
three = down(ROWS, {(0, 0): "X", (1, 0): "Q", (2, 2): "Y"})
NEVER = "3 squares where crossing words clash (never involving an unclued answer) should be left blank in the final grid."
for bare, says, want in ((None, NEVER, None), ("4-down", NEVER, None), ("3-down", NEVER, "no unclued answer clashes, and 3-down does"),
                         ("3-down", NEVER.replace(" (never involving an unclued answer)", ""), None)):
    got, why = grid(ROWS, three, count=3, unclued=bare, preamble=says)
    check(f"clashes left blank, {bare} unclued: {want or 'filed'}", not got and want in why if want else len(got) == 3, why)
got, why = grid(ROWS, three, count=4, preamble=NEVER)
check("... and one clash too few is no fill of that page", not got and "the fill makes 3, the preamble says 4" in why, why)
# --- clashes that are all of one pair of letters check each other (Listener 3569: twenty of R against M)
PAIRED = ["ROARED", "ARARAT", "ERRORS", "MIRROR", "RAREST", "TERROR"]
at = [(0, 0), (1, 1), (2, 2), (3, 3), (4, 2), (2, 4), (5, 5)]
got, why = grid(PAIRED, down(PAIRED, dict.fromkeys(at, "M")), count=7)
check("clashes of one pair of letters, as many as the page counts, are filed", len(got) == 7 and {s["holds"] for s in got} == {"RM"}, why)
check("... and each letter there is checked by the other", full_squares.unchecked({"fullSquares": got}) == set())
check("... as it is not where the pairs differ", full_squares.unchecked({"fullSquares": [*got[1:], {"x": 0, "y": 0, "holds": "RD"}]}) == set(at))
check("... or where they are few", full_squares.unchecked({"fullSquares": got[:5]}) == {(s["x"], s["y"]) for s in got[:5]})
got, why = grid(PAIRED, down(PAIRED, {**dict.fromkeys(at, "M"), (5, 5): "D"}), count=7)
check("... and one of another letter is a wrong answer's, though the count is met", not got and "cell (5, 5) takes R and D" in why, why)
both = {"1-across": ["S", "TO", "O", "A", "T"], "2-down": ["TO", "A", "R", "O", "L"]}
got, why = grid(ROWS, down(ROWS, {}), cuts=both)
check("the same letters put in a square by both answers need no count", got == [{"x": 1, "y": 0, "holds": "TO"}], why)
for count in (None, 1):
    got, why = grid(ROWS, down(ROWS, {}), count, {**both, "1-across": ["S", "LACK", "O", "A", "T"], "2-down": ["B", "A", "R", "O", "L"]})
    check(f"different runs in a square are refused, count {count} (listener-4291)", not got and "takes LACK and B" in why, why)

# --- a page that counts each light's clashes by the letters of its clue that no answer uses (listener-3305)
DEFECTS = 'Each light has one such "defect" for each letter ignored in its clue.'


def ignored(clues, preamble=DEFECTS, change=None):
    """worked_out of ROWS under columns that clash at (0, 0) and (3, 2): `clues` are the lights', a plain one elsewhere. No
    answer uses J, K, M, V or W."""
    downs = down(ROWS, change or {(0, 0): "G", (3, 2): "D"})
    entries, lay = [], {}
    for way, lines in (("across", ROWS), ("down", downs)):
        for i, line in enumerate(lines):
            eid = f"{i + 1}-{way}"
            entries.append({"number": i + 1, "direction": way, "position": {"x": 0, "y": i} if way == "across" else {"x": i, "y": 0},
                            "length": 5, "clue": {"text": clues.get(eid, "Bread or toast")}})
            lay[eid] = list(line)
    return full_squares.worked_out({"preamble": preamble, "preambleGrants": [GRANT], "entries": entries}, lay)


SAID = {"1-across": "Weasel", "1-down": "Jar", "3-across": "Kite (?)", "4-down": "Vole"}
got, why = ignored(SAID)
check("clashes counted light by light by the clues need no other count",
      got == [{"x": 0, "y": 0, "holds": "SG"}, {"x": 3, "y": 2, "holds": "ND"}], why)
got, why = ignored({**SAID, "5-across": "Moth"})
check("... one light that has not its own number refuses them all", not got and "5-across clashes 0 times for 1" in why, why)
got, why = ignored(SAID, change={(0, 0): "G", (3, 2): "D", (4, 4): "D"})
check("... as a wrong answer's extra clash does", not got and "5-down clashes 1 times for 0" in why, why)
check("... and a page that does not say so proves nothing so", not ignored(SAID, preamble="Some letters fail to agree.")[0])

# --- a page that lets any square hold two letters and gives no count (listener-3781)
ANY_TWO = "Every square in the completed grid contains either one or two letters."
SEVEN = {(0, 0): "G", (3, 0): "Y", (1, 1): "K", (4, 2): "O", (2, 3): "V", (0, 4): "B", (3, 4): "D"}


def one_or_two(change, preamble=ANY_TWO, counts=None, cuts=None, **grant):
    """worked_out of ROWS under columns with the letters `change`, on a page that says `preamble`. `counts`: the letter
    count a clue prints where it is not its light's length (None: no count). `cuts`: what an answer puts in each of its
    squares, by entry id; its light is as long as that."""
    entries, lay = [], {}
    for way, lines in (("across", ROWS), ("down", down(ROWS, change))):
        for i, line in enumerate(lines):
            eid = f"{i + 1}-{way}"
            lay[eid] = (cuts or {}).get(eid) or list(line)
            count = (counts or {}).get(eid, len(lay[eid]))
            entries.append({"number": i + 1, "direction": way, "length": len(lay[eid]),
                            "position": {"x": 0, "y": i} if way == "across" else {"x": i, "y": 0},
                            "clue": {"text": "A clue", **({"enumeration": str(count)} if count else {})}})
    p = {"preamble": preamble, "preambleGrants": [{**GRANT, "words": preamble.rstrip("."), **grant}], "entries": entries}
    return full_squares.worked_out(p, lay)


got, why = one_or_two(SEVEN)
check("a page of one or two letters a square needs no count, across letter first",
      [s["holds"] for s in got] == ["SG", "AY", "AK", "AO", "BV", "PB", "ND"], why)
check("... nor does one that says squares may hold two", len(one_or_two(SEVEN, "Some squares may contain two letters.")[0]) == 7)
for says in ("Some letters fail to agree.", "Squares may not contain two letters.", "No square may contain two letters."):
    got, why = one_or_two(SEVEN, says)
    check(f"... but one that does not say it does: {says}", not got and "same steps apart" in why, why)
got, why = one_or_two(dict(list(SEVEN.items())[:5]))
check("... five squares may be a wrong answer's", not got and "5 are too few" in why, why)
got, why = one_or_two({**SEVEN, (1, 0): "Q", (2, 0): "X"})
check("... an answer that clashes nearly everywhere is wrong", not got and "1-across disagrees at 4 of its 5" in why, why)
got, why = one_or_two({(x, y): "Q" for x in range(5) for y in range(5) if (x + y) % 2 == 0})
check("... as is a fill most of whose crossings clash", not got and "13 of the 25 crossings" in why, why)
got, why = one_or_two(SEVEN, count=6)
check("... and a count the preamble gives still holds", not got and "makes 7, the preamble says 6" in why, why)
got, why = one_or_two(SEVEN, counts={"2-down": 6})
check("... an answer is as long as its clue says", not got and "2-down has 5 letters, and its clue prints 6" in why, why)

# 5-down is a square shorter than the grid, so nothing crosses 5-across in the last: PLANET ends there with two letters.
CUT = {"5-across": ["P", "L", "A", "N", "ET"], "5-down": list("TLON")}
got, why = one_or_two(SEVEN, cuts=CUT, counts={"5-across": 6})
check("an answer the page counts one longer than its light puts two letters where nothing crosses it",
      {"x": 4, "y": 4, "holds": "ET"} in got and len(got) == 8, why)
got, why = one_or_two(SEVEN, cuts=CUT, counts={"5-across": 5})
check("... not one the page counts as long as its light", not got and "5-across has 6 letters, and its clue prints 5" in why, why)
got, why = one_or_two(SEVEN, cuts=CUT, counts={"5-across": None})
check("... nor one with no count", not got and "5-across is cut, and its clue prints no letter count" in why, why)
got, why = one_or_two(SEVEN, cuts={**CUT, "5-across": ["P", "L", "AN", "E", "T"]}, counts={"5-across": 6})
check("... nor in a square another answer crosses with one letter", not got and "takes AN and A" in why, why)
got, why = one_or_two(SEVEN, cuts={**CUT, "5-across": ["P", "L", "A", "N", "ETS"]}, counts={"5-across": 7})
check("... nor three letters", not got and "one or two letters" in why, why)

# --- a page that says some answers are one letter too long for their lights (listener-3830)
LONG = "Some answers are one letter too long for their grid location, so some cells must contain two letters."


def too_long(cuts, counts, preamble=LONG, rows=("STA", "OAR", "BED"), downs=("SOB", "TAE", "ARD"), short=()):
    """worked_out of a 3x3 grid whose answers `cuts` gives cut; `counts`: what a clue prints other than its light's length;
    `short`: the down lights that end a square early, so nothing crosses the across answer there."""
    entries, lay = [], {}
    for way, lines in (("across", rows), ("down", downs)):
        for i, line in enumerate(lines):
            eid = f"{i + 1}-{way}"
            lay[eid] = cuts.get(eid) or list(line)[:2 if eid in short else 3]
            entries.append({"number": i + 1, "direction": way, "length": len(lay[eid]),
                            "position": {"x": 0, "y": i} if way == "across" else {"x": i, "y": 0},
                            "clue": {"text": "A clue", "enumeration": str(counts.get(eid, len(lay[eid])))}})
    p = {"preamble": preamble, "preambleGrants": [{**GRANT, "words": "some cells must contain two letters"}], "entries": entries}
    return full_squares.worked_out(p, lay)


ALONE = {"3-across": ["B", "E", "ND"]}
got, why = too_long(ALONE, {"3-across": 4}, short=["3-down"])
check("an answer its count makes one too long is cut where the crossings leave one way", got == [{"x": 2, "y": 2, "holds": "ND"}], why)
got, why = too_long({**ALONE, "3-down": ["A", "R", "ND"]}, {"3-across": 4, "3-down": 4})
check("... or where both answers put the same two", got == [{"x": 2, "y": 2, "holds": "ND"}], why)
got, why = too_long(ALONE, {"3-across": 4}, preamble="Some cells must contain two letters.", short=["3-down"])
check("... on a page that says so, and no other", not got, why)
got, why = too_long(ALONE, {}, short=["3-down"])
check("... of an answer whose own count says so", not got and "3-across has 4 letters, and its clue prints 3" in why, why)
got, why = too_long(ALONE, {"3-across": 4, "1-across": 4}, short=["3-down"])
check("... and no other answer's count is left over", not got and "1-across has 3 letters, and its clue prints 4" in why, why)
got, why = too_long(ALONE, {"3-across": 4}, downs=("SOB", "TAI", "ARD"), short=["3-down"])
check("a wrong answer's clash is still one", not got and "takes E and I" in why, why)
got, why = too_long(ALONE, {"3-across": 4}, short=["2-down", "3-down"])
check("two ways to cut it prove neither", not got and "more ways than one" in why, why)

# --- a page whose one full square gives a solution with either letter and with both (listener-3105)
THREE = "One square must contain two letters so that a solution is obtained whether one, the other or both together are read."


def three_ways(cut, preamble=THREE):
    p = {"preamble": preamble, "preambleGrants": [{**GRANT, "words": "One square must contain two letters", "count": 1}], "entries": [
        {"number": 1, "direction": "down", "position": {"x": 0, "y": 0}, "length": 3, "clue": {"text": "Theme", "enumeration": "3"}},
        {"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 3, "clue": {"text": "Pet", "enumeration": "3"}}]}
    return full_squares.worked_out(p, {"1-down": cut, "1-across": list("APE")}, defined={"1-across"})


check("three words prove the square, with no definition", three_ways(["A", "CR", "E"])[0] == [{"x": 0, "y": 1, "holds": "CR"}],
      three_ways(["A", "CR", "E"]))
got, why = three_ways(["A", "BL", "E"])
check("... not a cut whose one letter gives no word", not got and "gives ABE, no word" in why, why)
got, why = three_ways(["A", "CR", "E"], "One square must contain two letters.")
check("... nor on a page that does not say so", not got and "crosses" not in why and why, why)

# --- a page that lays each answer's halves one over the other (listener-1704)
WHOLES = {"1-across": "PITPAT", "2-across": "SOSO", "1-down": "TATA"}


def halved(wholes, count=1, cut=None, words="Each answer is to be written in half as many squares as there are letters."):
    p = {"preamble": words, "preambleGrants": [{**GRANT, "count": count}], "entries": [
        {"number": n, "direction": way, "position": {"x": x, "y": y}, "length": size} for n, way, x, y, size in
        ((1, "across", 0, 0, 3), (2, "across", 0, 2, 2), (1, "down", 2, 0, 2))]}
    lay = {"1-across": ["P", "IA", "T"], "2-across": ["S", "O"], "1-down": ["T", "A"], **(cut or {})}
    return full_squares.worked_out(p, lay, wholes=wholes)


check("a square no other answer crosses is proved by its own answer's halves", halved(WHOLES)[0] == [{"x": 1, "y": 0, "holds": "IA"}],
      halved(WHOLES))
check("... not without the whole answers", not halved({})[0])
check("... nor where the count is another", not halved(WHOLES, count=2)[0])
check("... nor cut otherwise than its halves", not halved(WHOLES, cut={"1-across": ["PI", "A", "T"]})[0])
check("... nor on a page that does not say so", not halved(WHOLES, words="Each answer is written once.")[0])


def filed_halves(wholes, cut=None, **grant):
    """halved() where a person filed `halves` for a preamble that hides the device (Listener 3354) and gives no count."""
    p = {"preamble": "Answers are to be entered economically.", "preambleGrants": [{**GRANT, "halves": True, **grant}], "entries": [
        {"number": n, "direction": way, "position": {"x": x, "y": y}, "length": 2} for n, way, x, y in
        ((1, "across", 0, 0), (2, "across", 0, 1), (1, "down", 0, 0))]}
    lay = {"1-across": ["AO", "G"], "2-across": ["IS", "O"], "1-down": ["OA", "SI"], **(cut or {})}
    return full_squares.worked_out(p, lay, wholes=wholes)[0]


TWICE = {"1-across": "AGOG", "2-across": "IOSO", "1-down": "OSAI"}
check("a person's `halves` proves the squares with no count, two letters in either order",
      filed_halves(TWICE) == [{"x": 0, "y": 0, "holds": "AO"}, {"x": 0, "y": 1, "holds": "IS"}], filed_halves(TWICE))
check("... not a cut that is not the answer's halves", not filed_halves({**TWICE, "2-across": "ISOO"}))
check("... nor a crossing of other letters", not filed_halves({**TWICE, "1-down": "OSUI"}, cut={"1-down": ["OU", "SI"]}))
check("... and a count still holds", not filed_halves(TWICE, count=3))

# --- readers of crossings leave a listed square open
check("a second look is shown no letter in a full square", second_look.pattern(good, good["entries"][1]) == "?XE",
      second_look.pattern(good, good["entries"][1]))
grid = puzzle_tags.grid_letters(puzzle(cut, **meant, fullSquares=two))
check("the grid's letters are the squares'", (grid[0, 1], grid[1, 2], grid[2, 2]) == ("AO", "REA", "D"), grid)

# --- a rewrite keeps them; a reading that grants them opens the list
fresh = puzzle({**cut, "5-across": "BREAD"}, **meant)
full_squares.carry(puzzle(cut, **meant, fullSquares=two), fresh)
check("a writer's fresh copy keeps squares and cut",
      fresh.get("fullSquares") == two and fresh["entries"][2].get("split") == "B/REA/D", fresh)
mended = puzzle(agree, preamble=None)
full_squares.carry(puzzle(preamble=None, fullSquares=[SLIP]), mended)
check("a slip goes with the answer that made it", "fullSquares" not in mended)
read = puzzle(first, **meant)
full_squares.carry(puzzle(first), read)
check("a granted reading leaves [] on an unsolved puzzle", read.get("fullSquares") == [])
untouched = puzzle(agree)
full_squares.carry(puzzle(agree), untouched)
check("a puzzle without the key gains nothing", untouched == puzzle(agree))
real = cloud_burn.gitio.blobs, cloud_burn._rel
cloud_burn._rel = lambda pid, commit: pid
cloud_burn.gitio.blobs = lambda specs, **_: [json.dumps(puzzle(first) if s.startswith("base:") else read).encode() for s in specs]
check("a reading that opened the list is only a reading", cloud_burn.read_since("base", "listener-1"))
cloud_burn.gitio.blobs, cloud_burn._rel = real
real, errors = validate_committed.committed_top, []
validate_committed.committed_top = lambda path: puzzle(**meant)
validate_committed.check_hand_filed_unchanged(good, None, errors)
validate_committed.committed_top = real
check("a hint run may not list squares", any("fullSquares changed" in w for w in errors), errors)

# --- the filing tool
PAGE = "<p>Alas. The answers at <b>4 across</b> and 1 down disagree in one square.</p><p>Bye</p>"


def lost(url):
    raise OSError("404")


check("a slip's sentence is found on its page", hand_answers.slip_unproved(SLIP, lambda url: PAGE) is None)
check("... refused when the page lacks it", "does not say" in (hand_answers.slip_unproved(SLIP, lambda url: "<p>Bye</p>") or ""))
check("... or cannot be read", "could not be fetched" in (hand_answers.slip_unproved(SLIP, lost) or ""))
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "listener-1.json"
    real, puzzle_paths.find = puzzle_paths.find, lambda pid: path
    real_write, hand_answers.write_puzzle_file = hand_answers.write_puzzle_file, \
        lambda to, p: to.write_text(json.dumps(p))

    def file(start, *lines, page=PAGE, squares=None):
        path.write_text(json.dumps(start))
        out = hand_answers.apply(hand_answers.parse("\n".join(lines)), write=True, get=lambda url: page,
                                 squares={"listener-1": squares} if squares else None)
        return out["refused"], json.loads(path.read_text())

    no, now = file(puzzle(half, preamble=None), "listener-1 1D COB")
    check("an answer that clashes is refused as before", bool(no) and "a crossing holds A" in no[0][1], no)
    no, now = file(puzzle(half, preamble=None), "listener-1 1D COB", squares=[SLIP])
    check("a slip and its answer are filed together",
          not no and now.get("fullSquares") == [SLIP] and now["entries"][3].get("solution") == "COB", no)
    no, now = file(puzzle(half, preamble=None), "listener-1 1D COB", squares=[SLIP], page="<p>Bye</p>")
    check("... and neither when the page lacks the words", len(no) == 2 and "fullSquares" not in now, no)
    start = puzzle({k: v for k, v in half.items() if k != "5-across"}, **meant)
    next(e for e in start["entries"] if e["number"] == 5)["clue"]["enumeration"] = "5"
    no, now = file(start, "listener-1 1D COB", "listener-1 5A B/REA/D", squares=two)
    check("squares the setter meant are filed with a cut answer", not no and now["entries"][2].get("split") == "B/REA/D", no)
    no, now = file(start, "listener-1 5A B/REA/D")
    check("a cut answer needs its square listed", bool(no) and "solution" not in now["entries"][2], no)
    no, now = file(start, squares=two)
    check("squares alone are filed before the answers", not no and now.get("fullSquares") == two, no)
    no, now = file(puzzle(half), squares=[CLASH])
    check("... but not where the preamble does not say so", bool(no) and "fullSquares" not in now, no)
    puzzle_paths.find, hand_answers.write_puzzle_file = real, real_write

# --- a page that prints which way each square is split, and how many letters of each answer that takes (Listener 2840)
TWICE = ("A horizontally split square is used once and a vertically split square twice for across lights, and a horizontally split square "
         "twice and a vertically split square once for down lights.")


def used_twice(across, downs, strokes=("-|", "|-")):
    entries, lay = [], {}
    for way, lines in (("across", across), ("down", downs)):
        for i, cut in enumerate(lines):
            at = {"x": 0, "y": i} if way == "across" else {"x": i, "y": 0}
            entries.append({"number": i + 1, "direction": way, "position": at, "length": 2, "clue": {"text": "A clue"},
                            "solution": cut.replace("/", ""), "split": cut})
            lay[f"{i + 1}-{way}"] = cut.split("/")
    p = {"preamble": TWICE, "preambleGrants": [{"grants": ["fullSquares"], "words": TWICE}], "entries": entries,
         "marked": [{"x": x, "y": y, "stroke": s, "split": True} for y, row in enumerate(strokes) for x, s in enumerate(row)]}
    got, why = full_squares.worked_out(p, lay)
    return got, why, full_squares.problems({**p, "fullSquares": got or [{"x": 0, "y": 0, "holds": "AB"}]})


got, why, filed = used_twice(["A/CD", "EF/G"], ["BA/F", "C/GH"])
check("each split square holds the two letters one answer has there", [s["holds"] for s in got] == ["BA", "CD", "EF", "GH"] and not filed, (got, why, filed))
got, why, filed = used_twice(["Z/CD", "EF/G"], ["BA/F", "C/GH"])
check("... the other's one letter is of the two", not got and "neither of the letters BA" in why and any("neither" in f for f in filed), (why, filed))
got, why, _ = used_twice(["A/CD", "EF/G"], ["BA/F", "C/GH"], ("||", "|-"))
check("... and the page's stroke says which answer has two", not got and "split '|'" in why, why)
# the same said by halves (Listener 3761)
check("a page saying by halves which way takes two letters reads the same", full_squares.USED_TWICE.search(
    "Across entries use both halves of the vertically split squares and either the top or bottom half of the horizontally split "
    "squares, whereas Down entries use both halves of the horizontally split squares and either the left-hand or right-hand half "
    "of the vertically split squares."))
check("... and not with the two ways the other way about", not full_squares.USED_TWICE.search(
    "Across entries use both halves of the horizontally split squares and either the left-hand or right-hand half of the vertically "
    "split squares, whereas Down entries use both halves of the vertically split squares."))

# --- the unchecked letters of the unclued lights make a phrase the page prints (Listener 3505)
SOME = "Some squares need to contain two letters."


def phrase(words, across=("S/TO/A/T", "P/L/AN/E"), downs={0: "S/A/P", 2: "A/R/AN"}):
    """Two rows with a gap between them, crossed by some columns; the lower row is unclued."""
    said = f"{SOME} The unclued lights must be deduced; their unchecked letters form the phrase: {words}"
    entries, lay = [], {}
    for name, at, cut in [("1-across", (0, 0), across[0]), ("9-across", (0, 2), across[1])] + [(f"{x + 1}-down", (x, 0), d) for x, d in downs.items()]:
        number, way = name.split("-")
        lay[name] = cut.split("/")
        entries.append({"number": int(number), "direction": way, "position": {"x": at[0], "y": at[1]}, "length": len(lay[name]), "split": cut,
                        "solution": cut.replace("/", ""), "clue": {"missing": True} if name == "9-across" else {"text": "A clue"}})
        if "/" + "/".join(lay[name]) == "/" + "/".join("".join(lay[name])):
            del entries[-1]["split"]
    p = {"preamble": said, "preambleGrants": [{"grants": ["fullSquares"], "words": SOME[:-1]}], "entries": entries}
    return full_squares.worked_out(p, lay)


got, why = phrase('"L" E', downs={0: "S/A/P", 1: "TO/M/L", 2: "A/R/AN"})
check("a phrase the unchecked letters do not make", not got and "L missing" in why, why)
got, why = phrase('"L" E', downs={0: "S/A/P", 2: "A/R/AN", 3: "T/O/E"})
check("... nor one with a letter fewer", not got and "E missing" in why, why)
got, why = phrase('"LAN" E', downs={0: "S/A/P"})
check("a full square that nothing checks and that could be cut elsewhere is not proved", not got and "cut another way" in why, why)
got, why = phrase('"L" E', across=("ST/O/A/T", "P/L/AN/E"), downs={0: "ST/A/P", 2: "A/R/AN"})
check("a page whose phrase and crossings settle every full square", [s["holds"] for s in got] == ["ST", "AN"], (got, why))
got, why = phrase('"L" E', across=("ST/O/A/T", "P/L/AN/E"), downs={0: "ST/A/P", 2: "E/R/AN"})
check("... has no clash", not got and "never clash" in why, why)

# --- a square the page prints with its letters already in it
PRINTED = {"x": 0, "y": 1, "letter": "AO"}
BOTH = {**ANSWERS, "4-across": "AO/X/E", "1-down": "C/AO/B"}
for answers in (BOTH, {}):
    how = "solved" if answers else "unsolved"
    shown = puzzle(answers, preamble=None, fullSquares=[CLASH], printed=[PRINTED])
    check(f"a square printed with two letters needs no words of the preamble ({how})", not full_squares.problems(shown), full_squares.problems(shown))
    flags = []
    puzzle_integrity.check_extra_cells(shown, flags)
    check(f"... and passes the check of the grid's squares ({how})", not flags, flags)
    said = [w for w in puzzle_schema.validate(shown) if "printed" in w or "fullSquares" in w]
    check(f"... and the schema ({how})", not said, said)
    for name, printed in (("nothing printed", []), ("one letter printed", [{**PRINTED, "letter": "A"}]),
                          ("other letters printed", [{**PRINTED, "letter": "AE"}]), ("another square printed", [{**PRINTED, "x": 1}])):
        got = full_squares.problems({**shown, "printed": printed})
        check(f"with {name}, the square still wants its grant ({how})", any("no words of the preamble" in w for w in got), got)
    got = full_squares.problems({**shown, "fullSquares": [CLASH, {"x": 1, "y": 1, "holds": "XY"}]})
    check(f"one printed square does not speak for another ({how})", any("no words of the preamble" in w for w in got), got)
    for name, squares in (("no list", None), ("other letters listed", [{**CLASH, "holds": "OA"}])):
        flags, bad = [], {**shown, "fullSquares": squares}
        if squares is None:
            del bad["fullSquares"]
        puzzle_integrity.check_extra_cells(bad, flags)
        check(f"two letters printed in a square with {name} are refused ({how})", any("printed AO" in f[2] for f in flags), flags)
shown = puzzle({}, preamble=None, fullSquares=[CLASH], printed=[PRINTED])
check("each light through it takes one letter more", full_squares.room(shown) == {**dict.fromkeys(CLUES, 3), "4-across": 4, "1-down": 4}, full_squares.room(shown))
for name, p in (("not printed", {**shown, "printed": []}), ("not listed", {k: v for k, v in shown.items() if k != "fullSquares"}),
                ("a slip", {**shown, "fullSquares": [SLIP]}), ("printed with one letter", {**shown, "printed": [{**PRINTED, "letter": "A"}]})):
    check(f"... and a letter a square where it is {name}", set(full_squares.room(p).values()) == {3}, full_squares.room(p))

sys.exit(1 if fails else 0)
