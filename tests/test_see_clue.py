#!/usr/bin/env python3
# A light whose whole clue is "See 10", clued by the clue at 10 that names it (tools/see_clue.py):
# which lights qualify, which near misses are refused (each with its own message), what the page's
# view carries (the source's words, never its answer), and how the stamp, the validator and the
# shape queue treat it.
import _path  # puts tools/ on sys.path
import copy
import json
import os
import sys
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import annotation
import groups
import puzzle_schema
import see_clue
import shape_queue
import validate_annotations as v

fails = 0


def check(name, ok, detail=""):
    global fails
    fails += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else detail)


def light(number, direction, text, solution, enum=None, **extra):
    clue = {"text": text}
    if enum:
        clue["enumeration"] = enum
    return {"number": number, "direction": direction, "length": len(solution), "clue": clue,
            "solution": solution, **extra}


def puz(*entries):
    return {"id": "times-1", "date": "1945-05-01", "entries": list(entries)}


def src(p, number, direction):
    e = next(x for x in p["entries"] if x["number"] == number and x["direction"] == direction)
    return see_clue.source(p["entries"], e), e


def ok_source(name, p, number, direction, want):
    (s, why), _ = src(p, number, direction)
    check(name, s is not None and groups.entry_id(s) == want, why)


def refused(name, p, number, direction, words):
    (s, why), _ = src(p, number, direction)
    check(name, s is None and words in why, (s and groups.entry_id(s), why))


# a. times-6100: 15-down "See 10", 10-across "He practises multiple 15"
base = puz(light(10, "across", "He practises multiple 15", "POLYGAMIST", "10"),
           light(15, "down", "See 10", "MARRYING"))
ok_source("a. 15D is clued by 10A", base, 15, "down", "10-across")
view = annotation.view({"seeClue": "10-across"}, base["entries"][1], base)
check("w. the view carries the source's words and the number's span, and this answer",
      view["seeClueText"] == "He practises multiple 15" and view["seeAt"] == [[22, 24]]
      and view["answer"] == "MARRYING" and view["seeClue"] == "10-across", view)
check("w. the source's solution is nowhere in the view", "POLYGAMIST" not in json.dumps(view), view)

# f. toughie-258: three lights, one source naming 1, 19 and 28 across; each marks its own number
t = puz(light(1, "across", "See 5 down", "COVENT"), light(19, "across", "See 5 down", "SITE"),
        light(28, "across", "See 5 down", "GARDEN"),
        light(5, "down", "Its 19 across is 1 across, 28 across", "ROYALOPERAHOUSE", "5,5,5"))
for n, want in ((1, [[17, 25]]), (19, [[4, 13]]), (28, [[27, 36]])):
    e = next(x for x in t["entries"] if x["number"] == n)
    got = see_clue.view_fields(t["entries"], e)
    check(f"f. toughie-258 {n} across marks only its own number", got["seeAt"] == want, got)

# g. a directed pointer picks its direction
g = puz(light(6, "across", "Peg is 3 across", "PIN"), light(6, "down", "Ordinary 3", "NORMAL"),
        light(3, "across", "See 6 across", "ONE"))
ok_source("g. See 6 across picks 6A of 6A/6D", g, 3, "across", "6-across")

# h. "15s" and "15." count
ok_source("h. 15s is a hit", puz(light(2, "across", "Plenty of 15s", "SEVERAL"), light(15, "down", "See 2", "ONE")),
          15, "down", "2-across")
ok_source("h. 15. is a hit", puz(light(2, "across", "Fixed on 15.", "SEVERAL"), light(15, "down", "See 2", "ONE")),
          15, "down", "2-across")

# i. the source does not name this number
refused("i. source does not name it", puz(light(2, "across", "Plenty of 14", "SEVERAL"),
                                          light(15, "down", "See 2", "ONE")), 15, "down", "does not name 15")
# j. undirected See 1 with 1A and 1D, neither names it
refused("j. two candidates, neither names it", puz(
    light(1, "across", "Stuff", "ABC"), light(1, "down", "Things", "DEF"), light(5, "down", "See 1", "GHI")),
    5, "down", "neither names")
# j2. taste 3: two at that number, exactly one names the light: accepted; both name it: refused
two = puz(light(1, "across", "Stuff of 5", "ABC"), light(1, "down", "Things", "DEF"), light(5, "down", "See 1", "GHI"))
ok_source("j2. two candidates, exactly one names it", two, 5, "down", "1-across")
refused("j2. two candidates, both name it", puz(
    light(1, "across", "Stuff of 5", "ABC"), light(1, "down", "Things like 5", "DEF"), light(5, "down", "See 1", "GHI")),
    5, "down", "both name")
refused("j2. the one that names it must still pass every rule (a pointer source is dropped, two remain)", puz(
    light(1, "across", "Stuff of 5", "ABC", group=["1-across", "2-across"]), light(2, "across", "See 1", "XY"),
    light(1, "down", "Things", "DEF"), light(5, "down", "See 1", "GHI")), 5, "down", "split answer")

# k. the source has a group; l. the light is in a group, or selfClued
refused("k. source leads a group", puz(
    light(10, "across", "Opposite of 15", "ABC", group=["10-across", "11-across"]), light(11, "across", "See 10", "DE"),
    light(15, "down", "See 10", "FGH")), 15, "down", "split answer")
refused("l. light is a continuation", puz(
    light(10, "across", "Opposite of 15", "ABC", group=["10-across", "15-down"]), light(15, "down", "See 10", "FGH")),
    15, "down", "split answer")
refused("l. light is selfClued", puz(
    light(10, "across", "Opposite of 15", "ABC", group=["10-across", "20-across"], selfClued=["15-down"]),
    light(20, "across", "See 10", "DE"), light(15, "down", "See 10", "FGH")), 15, "down", "split answer")
# m. the source's printed enumeration does not total its length
refused("m. enumeration of a split answer", puz(
    light(10, "across", "Ever so 15 (2,3,7,2,3,3)", "POLYGAMIST"), light(15, "down", "See 10", "MARRYING")),
    15, "down", "enumeration")
# n. not a bare pointer
for text in ("See 10, 12", "See 2 if confused", "See 3 for a hint"):
    p = puz(light(10, "across", "A 15 of 12 and 2 and 3", "POLYGAMIST"), light(15, "down", text, "MARRYING"))
    refused(f"n. {text!r} is no bare pointer", p, 15, "down", "bare")
# o. the source names 13 across and the light is 13 down
refused("o. other direction only", puz(
    light(5, "across", "Opposite of 13 across", "ABCDE"), light(13, "down", "See 5", "XYZ")), 13, "down",
    "other direction")
ok_source("o. the matching direction counts", puz(
    light(5, "across", "Opposite of 13 down", "ABCDE"), light(13, "down", "See 5", "XYZ")), 13, "down", "5-across")
# p. the source is only a number
refused("p. source is only a number", puz(light(2, "across", "20", "SEVERAL"), light(20, "down", "See 2", "ONE")),
        20, "down", "only a number")
# q. the answer is a whole word of the source
refused("q. the clue has the light's answer", puz(light(2, "across", "Marrying 15 again", "SEVERAL"),
                                                 light(15, "down", "See 2", "MARRYING")), 15, "down", "answer")
# r. a number inside a larger numeral
for bad, n in (("In 1914 or so", 14), ("In 1914 or so", 19), ("Worth 10,000", 10), ("Costs £15", 15),
               ("15% off", 15), ("Pages 3-15", 15), ("Pi is 1.5", 5), ("Pi is 1.5", 1)):
    refused(f"r. {n} is no token in {bad!r}", puz(light(2, "across", bad, "SEVERAL"),
                                                  light(n, "down", "See 2", "ONE")), n, "down", "does not name")
# s. no entry numbered N; t. the source is a pointer itself
refused("s. no entry at that number", puz(light(15, "down", "See 40", "ONE")), 15, "down", "no clued light")
refused("t. source is itself a pointer", puz(light(2, "across", "See 3", "SEVERAL"), light(15, "down", "See 2", "ONE")),
        15, "down", "no clued light")

# u./v. the validator: a stored id that differs, a stray key, a stale stamp
def errors_of(p):
    p = puzzle_schema.order(copy.deepcopy(p))
    return [e for e in v.validate_puzzle(p)[1] if "seeClue" in e or "See" in e]


stamped = copy.deepcopy(base)
stamped["entries"][1]["annotation"] = {"seeClue": "10-across"}
check("validator accepts the stamp", not errors_of(stamped), errors_of(stamped))
wrong = copy.deepcopy(stamped)
wrong["entries"][1]["annotation"] = {"seeClue": "11-across"}
check("u. a stored id that differs is refused", bool(errors_of(wrong)), errors_of(wrong))
stray = copy.deepcopy(stamped)
stray["entries"][1]["annotation"]["definitions"] = [{"text": "See 10", "at": 0}]
check("u. a stray key beside the stamp is refused", bool(errors_of(stray)), errors_of(stray))
stale = copy.deepcopy(stamped)
stale["entries"][0]["clue"]["text"] = "He practises multiple"
errs = errors_of(stale)
check("v. a source text edited after stamping is refused, naming the fix",
      bool(errs) and any("see_clue.py --write" in e for e in errs), errs)
cleared = copy.deepcopy(stale)
check("v. the stamp call clears the stale stamp", see_clue.stamp(cleared) == ["15-down"]
      and "annotation" not in cleared["entries"][1], cleared["entries"][1])

# x. stamp: keeps a real definition, replaces a pointer-only one, deletes the withheld record
real = copy.deepcopy(base)
real["entries"][1]["annotation"] = {"definitions": [{"text": "See 10", "at": 0}, {"text": "x", "at": 0}]}
real["entries"][1]["annotation"]["definitions"][1]["text"] = "Ten"
check("x. a hint with a real definition is kept", see_clue.stamp(real) == []
      and "seeClue" not in real["entries"][1]["annotation"])
pointer_only = copy.deepcopy(base)
pointer_only["entries"][1]["annotation"] = {"definitions": [{"text": "See 10", "at": 0}], "wordplay": {"op": "cryptic"}}
check("x. a hint whose only definition is the pointer is replaced", see_clue.stamp(pointer_only) == ["15-down"]
      and pointer_only["entries"][1]["annotation"] == {"seeClue": "10-across"})
noted = copy.deepcopy(base)
noted["entries"][1]["annotation"] = {"definitions": [{"text": "See 10", "at": 0, "note": "misprint for 16"}]}
check("x. a pointer definition carrying a note of its own is kept", see_clue.stamp(noted) == [])
withheld = copy.deepcopy(base)
withheld["entries"][1]["annotationWithheld"] = {"why": "no clue words", "clue": "See 10"}
check("x. stamp releases a withheld record", see_clue.stamp(withheld) == ["15-down"]
      and "annotationWithheld" not in withheld["entries"][1])
again = copy.deepcopy(withheld)
see_clue.stamp(again)
check("x. stamping twice changes nothing", see_clue.stamp(again) == [])

# z. the shape queue treats a stamp as settled
e = withheld["entries"][1]
check("z. shape_queue.settled is true for a stamp",
      shape_queue.settled(e, "bareInitial: a leaf gives the first letter", withheld))

print("FAILED" if fails else "all passed")
sys.exit(1 if fails else 0)
