#!/usr/bin/env python3
# A clue that builds its answer two ways (`alsoWordplay`, tools/annotation.routes): real clues the
# mechanism accepts, and near-misses it keeps refusing.
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import annotation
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

sys.exit(1 if fails else 0)
