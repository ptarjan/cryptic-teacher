#!/usr/bin/env python3
# Does the write gate hold an entry's `alteration` to the letters it claims?
#
#     python3 tests/test_alteration.py
#
# A Listener whose preamble or clue alters answers before entry files the
# grid's letters as `solution` and the clue's own word as `alteration.from`;
# each step's op has to turn the word before it into the word after. Every op
# is held to one mapping it must accept and one it must refuse, then a real
# puzzle carrying an alteration is written through refuse_bad_write and broken
# one way at a time (an enumeration may count either word, never a third), an
# annotation is held to building `from`, not the entry, and every light in
# listener_puzzles.ARCHIVE_ALTERED is held to being filed that way.
import copy
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
import _path  # puts tools/ on sys.path
os.chdir(REPO)
import fetch_puzzle as fetcher
import listener_puzzles as lp
import puzzle_integrity
import puzzle_schema
import quotes
import validate_annotations as va

fails = 0
lines = []


def emit(*parts):
    lines.append(" ".join(str(p) for p in parts))


def grep(prefix):
    return "\n".join(l for l in lines if l.startswith(prefix))


def same(what, got, want):
    global fails
    if got == want:
        print(f"  ok: {what}")
    else:
        print(f"  FAIL: {what}\n    want {want}\n    got  {got}")
        fails += 1


OPS = puzzle_integrity.ALTERATION_OPS
CASES = {  # op: (accepted, refused)
    "reversal": (("FOETOR", "ROTEOF"), ("FOETOR", "FOETOR")),
    "anagram": (("CANOPY", "PYCANO"), ("CANOPY", "CANOPE")),
    "move": (("TRITE", "RITTE"), ("TRITE", "ETIRT")),
    "deletion": (("BASIN", "BAI"), ("BASIN", "BIA")),
    "insertion": (("BAI", "BAIT"), ("BAI", "TIAB")),
    "substitution": (("SALON", "TALON"), ("SALON", "TALONS")),
}
for op, (good, bad) in CASES.items():
    emit(f"OP {op}", OPS[op](*good), OPS[op](*bad))

real = fetcher.read_puzzle_file(fetcher.resolve_puzzle("listener-1"))
e = next(e for e in real["entries"] if len(e["solution"]) >= 4)
good = copy.deepcopy(real)
good["preamble"] = "Answers are entered reversed."
g = next(x for x in good["entries"] if x["number"] == e["number"] and x["direction"] == e["direction"])
g["alteration"] = {"from": e["solution"][::-1], "steps": [{"op": "reversal"}]}


def verdict(p):
    try:
        puzzle_integrity.refuse_bad_write(puzzle_schema.order(quotes.straighten(p)))
        return "accepted"
    except ValueError as err:
        return " | ".join(f"{k}" for k, _, w in err.flags)


def broken(name, change):
    p = copy.deepcopy(good)
    change(p)
    emit(name, verdict(p))


def alt(p):
    return next(x for x in p["entries"] if "alteration" in x)["alteration"]


emit("GOOD", verdict(good))
broken("WRONGOP", lambda p: alt(p)["steps"].__setitem__(0, {"op": "deletion"}))
broken("CLUESAYSIT", lambda p: p.pop("preamble"))


def unprinted(p):
    p.pop("preamble")
    t = next(x for x in p["entries"] if "alteration" in x)
    t["clue"] = {"missing": True}
    t.pop("annotation", None)


broken("NOPREAMBLE", unprinted)


def counted(n):
    def change(p):
        t = next(x for x in p["entries"] if "alteration" in x)
        t["alteration"] = {"from": t["solution"][::-1] + "S", "steps": [
            {"op": "deletion", "gives": t["solution"][::-1]}, {"op": "reversal"}]}
        t["clue"] = {**t["clue"], "enumeration": str(len(t["solution"]) + n)}
    return change


broken("COUNTSENTRY", counted(0))
broken("COUNTSFROM", counted(1))
broken("COUNTSNEITHER", counted(2))

# Every archive entry ARCHIVE_ALTERED names is filed with that alteration.
for n, lights in lp.ARCHIVE_ALTERED.items():
    held = fetcher.read_puzzle_file(fetcher.resolve_puzzle(f"listener-{n}"))
    by = {(x["number"], x["direction"]): x for x in held["entries"]}
    for k, (word, op) in lights.items():
        x = by.get(k, {})
        ok = (x.get("alteration") == {"from": word, "steps": [{"op": op}]}
              and OPS[op](word, x.get("solution", "")))
        if not ok:
            emit("ARCHIVE", n, k, x.get("solution"), x.get("alteration"))
emit("ARCHIVE done")
broken("LASTGIVES", lambda p: alt(p)["steps"][0].__setitem__("gives", e["solution"]))
broken("CHAINOK", lambda p: alt(p).__setitem__("steps", [
    {"op": "insertion", "gives": e["solution"][::-1] + "S"},
    {"op": "deletion", "gives": e["solution"][::-1]}, {"op": "reversal"}]))
broken("CHAINNOGIVES", lambda p: alt(p).__setitem__("steps", [{"op": "insertion"}, {"op": "deletion"}]))
broken("BADOPNAME", lambda p: alt(p)["steps"].__setitem__(0, {"op": "jumble"}))

# The annotation's wordplay builds the clue's word, not the entry.
w = g["alteration"]["from"]
for pieces, name in (([w[:2], w[2:]], "FROM"), ([e["solution"][:2], e["solution"][2:]], "ENTRY")):
    p = copy.deepcopy(good)
    t = next(x for x in p["entries"] if "alteration" in x)
    words = t["clue"]["text"].split()
    t["annotation"] = {"definitions": t["annotation"]["definitions"],
                       "wordplay": {"op": "charade", "parts": [{"words": words[0], "gives": pieces[0]},
                                                                {"words": words[-1], "gives": pieces[1]}]}}
    errors = va.validate_puzzle(p)[1]
    emit("PIECES", name, any("wordplay does not give" in x for x in errors))

# A hidden word that is one part of a charade hides that part's letters, not
# the whole answer: TRI in "Triumphant" under a "leaders" indicator.
p = copy.deepcopy(good)
t = next(x for x in p["entries"] if "alteration" in x)
t.pop("alteration")
t["solution"] = "TRICOLOUR"
t["clue"] = {**t["clue"], "text": "Triumphant leaders adopt standard flag"}
t["annotation"] = {"definitions": t["annotation"]["definitions"],
                   "wordplay": {"op": "charade", "parts": [
                       {"op": "hidden", "indicators": [{"text": "leaders", "at": 11}],
                        "parts": [{"words": "Triumphant", "gives": "TRI", "at": 0}]},
                       {"words": "standard", "gives": "COLOUR", "at": 25}]}}
errors = va.validate_puzzle(p)[1]
emit("HIDDENPART", any("hidden answer" in x for x in errors))
same("a hidden part of a charade is not held to hide the whole answer", grep("HIDDENPART"), "HIDDENPART False")

for op in "reversal anagram move deletion insertion substitution".split():
    same(f"{op} accepts its mapping and refuses a wrong one", grep(f"OP {op} "), f"OP {op} True False")
same("a correct alteration is written", grep("GOOD"), "GOOD accepted")
same("an op that does not map the word is refused", grep("WRONGOP"), "WRONGOP ALTERED")
same("a clue printed without a preamble may say how", grep("CLUESAYSIT"), "CLUESAYSIT accepted")
same("neither preamble nor clue printed, no alteration", grep("NOPREAMBLE"), "NOPREAMBLE ALTERED")
same("an enumeration may count the entry", grep("COUNTSENTRY"), "COUNTSENTRY accepted")
same("an enumeration may count the clue's word", grep("COUNTSFROM"), "COUNTSFROM accepted")
same("an enumeration counting neither is refused", grep("COUNTSNEITHER"), "COUNTSNEITHER LENGTH")
same("every ARCHIVE_ALTERED light is filed altered", grep("ARCHIVE"), "ARCHIVE done")
same("the last step's result is the solution, not a gives", grep("LASTGIVES"), "LASTGIVES ALTERED")
same("a chain of steps through gives is accepted", grep("CHAINOK"), "CHAINOK accepted")
same("a middle step without gives is refused", grep("CHAINNOGIVES"), "CHAINNOGIVES ALTERED")
same("an op outside the enum is refused", grep("BADOPNAME"), "BADOPNAME ALTERED | SCHEMA")
same("pieces building the clue's word pass", grep("PIECES FROM"), "PIECES FROM False")
same("pieces building the entry fail", grep("PIECES ENTRY"), "PIECES ENTRY True")

# A preamble read as having the wordplay build the form entered (`preambleGrants`, azed-2324's Letters
# Latent) has it build the entry, not `from`: `builds: entered`.
import clue_peek
import definitions as D

AZED_2324 = fetcher.read_puzzle_file(fetcher.resolve_puzzle("azed-2324"))
same("azed-2324's preamble has the wordplay build the entered forms", D.wordplay_builds_entry(AZED_2324, "1-across"), True)
same("a preamble that does not grant it stays strict", D.wordplay_builds_entry({"preamble": "x", "preambleGrants": []}, "1-across"), False)
same("no preamble stays strict", D.wordplay_builds_entry({}, "1-across"), False)
cabbalist = {"preamble": AZED_2324["preamble"], "entries": [{
    "number": 1, "direction": "across", "solution": "CBBLIST",
    "alteration": {"from": "CABBALIST", "steps": [{"op": "deletion"}], "builds": "entered"},
    "clue": {"text": "Alec bblistering sort of mystic", "enumeration": "9"}}]}
hidden_wp = "[sort of mystic] + hid([Alec bblistering])"
same("--try: a hidden word builds the entered form (CBBLIST)",
     "ok, the letters come out" in clue_peek.try_wp(cabbalist, "1-across", hidden_wp), True)
strict = copy.deepcopy(cabbalist)
del strict["entries"][0]["alteration"]["builds"]
same("--try: without `builds` the wordplay must build `from` (CABBALIST)",
     "does not give CABBALIST" in clue_peek.try_wp(strict, "1-across", hidden_wp), True)
for name, builds in (("entered", True), ("strict", False)):
    p = copy.deepcopy(good)
    p["preamble"] = AZED_2324["preamble"]
    t = next(x for x in p["entries"] if "alteration" in x)
    if builds:
        t["alteration"]["builds"] = "entered"
    words = t["clue"]["text"].split()
    t["annotation"] = {"definitions": t["annotation"]["definitions"],
                       "wordplay": {"op": "charade", "parts": [
                           {"words": words[0], "gives": e["solution"][:2]},
                           {"words": words[-1], "gives": e["solution"][2:]}]}}
    emit("BUILDS", name, any("wordplay does not give" in x for x in va.validate_puzzle(p)[1]))
same("the validator expects the entered letters under `builds: entered`", grep("BUILDS entered"), "BUILDS entered False")
same("and `from` without it", grep("BUILDS strict"), "BUILDS strict True")
flagged = copy.deepcopy(good)
alt(flagged)["builds"] = "entered"
same("`builds: entered` is refused where the preamble does not say so", verdict(flagged), "ALTERED")
flagged.update({k: AZED_2324[k] for k in ("preamble", "preambleGrants")})
same("and accepted where it does", verdict(flagged), "accepted")

# A whole word put in the clue's word's place (Genius 105, 212): a `replacement` step, only where the
# preamble says so, counted by the clue's own word (`from`).
def replaced(preamble):
    def change(p):
        p["preamble"] = preamble
        t = next(x for x in p["entries"] if "alteration" in x)
        t["alteration"] = {"from": "ELEPHANTS" if t["solution"] != "ELEPHANTS" else "GIRAFFES",
                           "steps": [{"op": "replacement"}]}
        t["clue"] = {**t["clue"], "enumeration": str(len(t["alteration"]["from"]))}
    return change


broken("REPLACEDSAID", replaced("The required grid entry, however, is the other partner in the pairing."))
broken("REPLACEDSILENT", replaced("Answers are entered reversed."))
broken("REPLACEDFOIL", replaced("Four across, 18 (two words), 23 and 25 are of a kind - clues are for their respective 21s."))
broken("REPLACEDKIND", replaced("Four across, 18, 23 and 25 are of a kind."))
same("a whole-word replacement stands where the preamble says it", grep("REPLACEDSAID"), "REPLACEDSAID accepted")
same("and is refused where it does not", grep("REPLACEDSILENT"), "REPLACEDSILENT ALTERED")
same("clues given for their respective foils say it too", grep("REPLACEDFOIL"), "REPLACEDFOIL accepted")
same("answers merely of a kind do not", grep("REPLACEDKIND"), "REPLACEDKIND ALTERED")
same("steps_for finds no replacement unless told", (
    __import__("genius_puzzles").steps_for("ELEPHANT", "NELLIE", set(OPS)),
    __import__("genius_puzzles").steps_for("ELEPHANT", "NELLIE", set(OPS), whole=True)), (None, [{"op": "replacement"}]))

# A linked answer counted light by light: an altered light by its clue's word, the rest by their cells
# (Genius 80's (5,7) over RIAN altered from BRIAN, then BLESSED).
linked = {"id": "x-1", "preamble": "Down solutions lose a letter.", "entries": [
    {"number": 24, "direction": "down", "length": 4, "solution": "RIAN", "group": ["24-down", "17-across"],
     "alteration": {"from": "BRIAN", "steps": [{"op": "deletion"}]},
     "clue": {"text": "Actor", "enumeration": "5,7"}},
    {"number": 17, "direction": "across", "length": 7, "solution": "BLESSED", "clue": {"text": "See 24"}}]}


def length_flags(p):
    out = []
    puzzle_integrity.check_length(p, p["entries"], out)
    return [f[0] for f in out]


same("a linked answer with an altered light counts it by its clue's word", length_flags(linked), [])
unaltered = copy.deepcopy(linked)
del unaltered["entries"][0]["alteration"]
same("the same count with no alteration is still refused", length_flags(unaltered), ["LENGTH"])

if fails:
    print(f"{fails} failed")
    sys.exit(1)
print("all passed")
