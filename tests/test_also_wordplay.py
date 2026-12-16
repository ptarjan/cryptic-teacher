#!/usr/bin/env python3
# A clue that builds its answer two ways (`alsoWordplay`, tools/annotation.routes): real clues the
# mechanism accepts, and near-misses it keeps refusing.
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import annotation
import apply_annotations
import preamble_grants
import wordplay
import validate_annotations as v
import validate_shape_ops as shape_ops

fails = 0


def check(name, want, got):
    global fails
    ok = want == got
    fails += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else f"want {want!r}, got {got!r}")


def entry(text, answer, enum):
    return {"number": 1, "direction": "across", "solution": answer,
            "clue": {"text": text, "enumeration": enum}}


def build(text, answer, enum, definition, wps, notes):
    e = entry(text, answer, enum)
    ann = annotation.from_model({"def": definition, "wp": wps, "notes": notes}, e, {"entries": [e]})
    return e, ann


def problems(text, answer, enum, definition, wps, notes):
    e, ann = build(text, answer, enum, definition, wps, notes)
    return v.also_route_errors(ann, text, answer), v.shape_warnings("1A", ann, text, answer), ann


ASIS = "taken as written"
ENG = "Grenade exploding and terribly angered, let's fight!"
errs, warns, ann = problems(
    ENG, "ENGARDE", "2,5", "let's fight!", ["ana<exploding>([Grenade])", "ana<terribly>([angered])"],
    {"exploding": "a grenade that explodes is blown apart, so its letters scatter into a new order",
     "terribly": "terribly says the letters of angered are in a dreadful state, so they are rearranged",
     "Grenade": ASIS, "angered": ASIS})
check("two anagrams of different words: no route error", [], errs)
check("and no shape finding on either route", [], warns)
check("the second route is stored beside the first", 1, len(ann["alsoWordplay"]))
check("only the link word 'and' is left over: both routes and the definition cover the rest", ["and"],
      annotation.link_words(ENG, annotation.tree_spans(ann["wordplay"]) + annotation.also_spans(ann)
                            + [(d["at"], d["text"]) for d in ann["definitions"]]))
m = annotation.to_model(ann)
check("to_model writes wp as one expression a route", 2, len(m["wp"]))
again = annotation.from_model(m, entry(ENG, "ENGARDE", "2,5"), {"entries": [entry(ENG, "ENGARDE", "2,5")]})
check("and from_model reads it back to the same trees", ann["alsoWordplay"], again["alsoWordplay"])

# One indicator, two fodders joined by "or": the shared-indicator case.
PERM = "Permit Oslo or Rome to slip badly as main city"
errs, warns, ann = problems(
    PERM, "METROPOLIS", "10", "main city", ["ana<badly>([Permit Oslo])", "ana<badly>([Rome to slip])"],
    {"badly": "badly means done wrongly, so the letters are set in a wrong order", "badly#2": "badly means done wrongly, so the letters are set in a wrong order",
     "Permit Oslo": ASIS, "Rome to slip": ASIS})
check("two anagram routes sharing 'badly', joined by 'or', pass", [], errs + warns)
# the same clue read as one route alone has 'Rome to slip' between fodder and indicator
solo = {k: v_ for k, v_ in ann.items() if k != "alsoWordplay"}
check("a lone route would be indicator-apart, which the shared indicator excuses", True,
      bool(v.ana_apart(solo["wordplay"], solo, PERM)))

# Near-misses.
errs, _, _ = problems(
    "Permit Oslo with Rome to slip badly as main city", "METROPOLIS", "10", "main city",
    ["ana<badly>([Permit Oslo])", "ana<badly>([Rome to slip])"],
    {"badly": "badly means done wrongly, so the letters are set in a wrong order", "badly#2": "badly means done wrongly, so the letters are set in a wrong order",
     "Permit Oslo": ASIS, "Rome to slip": ASIS})
check("a shared indicator joined by 'with' is refused", True, any("only and, or, too" in e for e in errs))

errs, _, _ = problems(
    ENG, "ENGARDE", "2,5", "let's fight!", ["ana<exploding>([Grenade])", "ana<terribly>([Grenade])"],
    {"exploding": "a grenade that explodes is blown apart, so its letters scatter into a new order",
     "terribly": "terribly says the letters of grenade are in a dreadful state, so they are rearranged",
     "Grenade": ASIS, "Grenade#2": ASIS})
check("a second route that re-uses the first one's fodder is refused", True, any("both use" in e for e in errs))

ann2 = dict(ann)
check("a route that is one leaf is refused", True, any("bare leaf" in e for e in v.also_route_errors(
    {**ann2, "alsoWordplay": [{"words": "city", "at": 40, "gives": "METROPOLIS"}]}, PERM, "METROPOLIS")))
check("a cryptic route is refused", True, any("cryptic" in e for e in v.also_route_errors(
    {**ann2, "alsoWordplay": [{"op": "cryptic", "parts": [{"words": "city", "at": 40}]}]}, PERM, "METROPOLIS")))
check("a leaf that is no clue word, abbreviation or lexicon word is refused",
      True, "no clue word" in shape_ops._route_leaf_problem({"words": "angered", "at": 0, "gives": "QXZVK"}))
check("a clue word as written is fine", "", shape_ops._route_leaf_problem({"words": "angered", "at": 0, "gives": "ANGERED"}))
check("a table abbreviation is fine", "", shape_ops._route_leaf_problem({"words": "soft", "at": 0, "gives": "P"}))

try:
    annotation.from_model({"def": "x", "wp": ["a", "b", "c", "d"], "notes": {}}, entry("x a b c d", "X", "1"), None)
    check("four routes are refused", True, False)
except wordplay.WordplayError:
    check("four routes are refused", True, True)

# A preamble that makes each clue three clues (Listener 2284: to the answer plus a letter, to the answer less one, and to
# the answer): a `letterStep` lets a further route hold that one bare letter, beside `noDefinition` the routes need no
# definition and may be four. Nothing of it holds without the grants.
STEP = [{"grants": ["letterStep"], "words": "by the omission of one letter"}]
NODEF = [{"grants": ["noDefinition", "anagram"], "words": "an anagram of the answer"}]
MISSING = "the one letter the preamble says is missing from the shorter word"
SPARES = "Slander spares those who merely imitate others"


def three(text, answer, definition, wps, notes, grants):
    e = entry(text, answer, str(len(answer)))
    m = {"wp": wps, "notes": notes, **({"def": definition} if definition else {"definedByPreamble": True})}
    ann = shape_ops.stamp_device_ops(annotation.from_model(m, e, {"entries": [e]}), grants)
    return v.also_route_errors(ann, text, answer, grants), v.shape_warnings("1A", ann, text, answer), ann


ASPERS = (SPARES, "ASPERS", None, ["ana([spares])", "ins([those who merely imitate others]APERS, S)", "del([Slander]ASPERSE, E)"],
          {"S": MISSING, "those who merely imitate others": "an aper mimics", "Slander": "to asperse is to slander"})
errs, warns, ann3 = three(*ASPERS, STEP + NODEF)
check("2284: three clues with no definition pass under both grants", [], errs)
check("2284: and no shape finding on any route", [], warns)
check("2284: every route's unsignalled step is marked device", [True] * 3, [t.get("device") for t in annotation.trees(ann3)])
check("2284: which the preamble signs", [], shape_ops.check_device_ops(ann3, STEP + NODEF))
check("2284: a further route's device is refused without the letter step", ["container", "deletion"],
      shape_ops.check_device_ops(ann3, NODEF))
for name, grants in (("no grant", []), ("a letter step alone", STEP), ("noDefinition alone", NODEF)):
    check(f"2284: two routes and no definition are refused under {name}", ["alsoWordplay needs a wordplay and a definition beside it"],
          v.also_route_errors(ann3, SPARES, "ASPERS", grants))

ROCK = ("High fives for low rock", "BASAL", "low", ["ins([High fives]BAAL, S)", "del([rock]BASALQ, Q)"],
        {"S": MISSING, "High fives": "x", "rock": "x"})
check("2284: the longer word may be in no table under a letter step", [], three(*ROCK, STEP)[0])
check("2284: and is refused without one", True, any("no clue word" in e for e in three(*ROCK, [])[0]))
two = ("High fives for low rock", "BASAL", "low", ["ins([High fives]BAAL, S)", "del([rock]BASALQX, QX)"],
       {"S": MISSING, "High fives": "x", "rock": "x"})
check("2284: a two-letter step is not the preamble's one", True, any("no clue word" in e for e in three(*two, STEP)[0]))

STUFF = ("Make believe stuff: hence a scream", "SCRAM", "hence", ["S + [Make believe stuff]CRAM", "del([a scream]SCREAM, E)"],
         {"S": MISSING, "Make believe stuff": "to cram is to stuff", "a scream": "x"})
errs, _, ann4 = three(*STUFF, STEP)
check("2284: a letter noted as the preamble's is not given its neighbour's clue words", {"gives": "S", "note": MISSING},
      ann4["wordplay"]["parts"][0])
check("2284: and the clue passes", [], errs)

four = ("Greek comic renamed dramatist The repairer", "MEANDER", None,
        ["ana([renamed])", "ins([The repairer]MENDER, A)", "del([Greek comic]MENANDER, N)", "del([dramatist]MENANDER, N)"],
        {"A": MISSING, "The repairer": "x", "Greek comic": "x", "dramatist": "x"})
check("2284: the longer word clued on both sides of the anagram makes four routes", [], three(*four, STEP + NODEF)[0])
e = {**entry(four[0], "MEANDER", "7"), "number": 22, "direction": "down"}
puzzle = {"preamble": "x", "preambleGrants": STEP + NODEF, "entries": [e]}
new = apply_annotations.landed({"wp": four[3], "notes": four[4], "definedByPreamble": True}, e, [e], "22-down", [], puzzle)
check("2284: an anagram the preamble signs is given no spare clue word as its indicator", None, new["wordplay"].get("indicators"))
STABLE = ("Port, cat and dog", "PORT", "Port", ["[cat]PO + [and]RT", "[dog]PO + [and]RT", "P + [cat]ORT", "P + [dog]ORT"], {})
try:
    three(*STABLE, STEP)
    check("2284: a clue with a definition keeps the limit of three", True, False)
except wordplay.WordplayError:
    check("2284: a clue with a definition keeps the limit of three", True, True)
over = {"preamble": "x", "preambleGrants": [{**STEP[0], "count": 1}, NODEF[0]],
        "entries": [{**entry(SPARES, "ASPERS", "6"), "number": n, "annotation": ann3} for n in (1, 2)]}
check("2284: a counted letter step counts the further routes", 1, len(preamble_grants.over_count(over)))

sys.exit(1 if fails else 0)
