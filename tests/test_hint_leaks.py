#!/usr/bin/env python3
# A piece's note may say what its own piece is and means; it must not spell a
# LATER piece. (The indicator rung prints no model prose at all: see APP.md.)
import _path  # puts tools/ on sys.path
import hint_leaks as H

fails = 0


def check(name, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else f"want {want!r}, got {got!r}")


def ann(first, second="a cat"):
    return {"answer": "SLAINPUSS", "blocks": [
        {"clueFragment": "fell", "gives": "SLAIN", "note": first},
        {"clueFragment": "cat", "gives": "PUSS", "note": second}]}


def names(a):
    return [l["names"] for l in H.leaks_in(a)]


check("own piece is fine", names(ann("slain means fell")), [])
check("a later piece is a leak", names(ann("slain means fell, then puss follows")), ["PUSS"])
check("an earlier piece is not", names(ann("slain means fell", "puss is a cat, slain before it")), [])
check("three letters is enough", names({"answer": "ABCDE", "blocks": [
    {"clueFragment": "x", "gives": "AB", "note": "ab then cde"},
    {"clueFragment": "y", "gives": "CDE", "note": "y"}]}), ["CDE"])

raise SystemExit(1 if fails else 0)
