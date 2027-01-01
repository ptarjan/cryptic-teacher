#!/usr/bin/env python3
"""Two lights of a page that lists each light's squares, with a square of each exchanged (Listener 2688): a row puts the lists right at every
write, and holds only while the finished diagram reads what the preamble promises (tools/listed_routes.py). The page here is made up."""
import copy
import sys

import _path  # puts tools/ on sys.path
import listed_routes
from _check import got_want_below as same, fails

ROWS = ["CAT", "ODE", "WEN"]
LABELS = [[f"{col}{row}" for col in "ABC"] for row in "abc"]
ROW = {"routes": {"1-across": ["Aa-Ba-Cb", "Aa-Ba-Ca"], "4-across": ["Cc-Ca-Bc", "Cc-Cb-Bc"]}, "words": "a word reads down",
       "reads": "Ca-Cb-Cc", "text": "T en", "seen": "made up"}


def light(n, route):
    at = {name: (x, y) for y, row in enumerate(LABELS) for x, name in enumerate(row)}
    cells = [{"x": at[s][0], "y": at[s][1]} for s in listed_routes.names(route)]
    return {"number": n, "direction": "across", "position": cells[0], "length": 3, "cells": cells, "route": route, "clue": {"text": "A clue"}}


def page(solved=False, **routes):
    lists = {1: "Aa-Ba-Cb", 2: "Ab-Bb-Ca", 3: "Ac-Bc-Cb", 4: "Cc-Ca-Bc", **{int(k[1:]): v for k, v in routes.items()}}
    p = {"id": "made-up", "lightPaths": "listed", "squareLabels": LABELS, "preamble": "In the diagram a word reads down.",
         "entries": [light(n, route) for n, route in lists.items()]}
    for e in p["entries"] if solved else ():
        e["solution"] = "".join(ROWS[c["y"]][c["x"]] for c in e["cells"])
    return p


def faults(p, **row):
    return listed_routes.faults(p, {**ROW, **row})


right = page(n1="Aa-Ba-Ca", n4="Cc-Cb-Bc")
listed_routes.rows.cache_clear()
real, listed_routes.rows = listed_routes.rows, lambda: {"made-up": ROW}
mended = listed_routes.mend(page())
same("the two lists are put right, squares and all", mended, right)
same("and once they are, a write changes nothing", listed_routes.mend(copy.deepcopy(right)), right)
same("no other puzzle is touched", listed_routes.mend({**page(), "id": "another"})["entries"], page()["entries"])
listed_routes.rows = real
same("a row that holds", (faults(right), faults(page(True, n1="Aa-Ba-Ca", n4="Cc-Cb-Bc"))), ([], []))
same("lists that are not as the row says", len(faults(page())), 2)
for what, row in {"one list alone": {"routes": {"1-across": ROW["routes"]["1-across"]}},
                  "a square moved, not exchanged": {"routes": {**ROW["routes"], "4-across": ["Cc-Ca-Bc", "Cc-Cc-Bc"]}},
                  "words the preamble lacks": {"words": "a quotation"}, "a reading that passes the squares by": {"reads": "Aa-Ab-Ac", "text": "cow"},
                  "a reading that jumps": {"reads": "Ca-Cc-Cb"}, "a reading of another length": {"text": "tenth"}}.items():
    same(f"refused: {what}", bool(faults(right, **row)), True)
same("a solved diagram that reads something else", faults(page(True, n1="Aa-Ba-Ca", n4="Cc-Cb-Bc"), text="tin"),
     ["listed_route_wrong: the diagram does not read tin at Cb"])
ONE = {"misprint": True, "routes": {"1-across": ["Aa. Ba. Cb", "Aa. Ba. Ca"]}}
listed_routes.rows = lambda: {"made-up": {**ROW, **ONE}}
same("one misprinted number of one list, punctuated as printed", listed_routes.mend(page(n1="Aa. Ba. Cb"))["entries"][0],
     light(1, "Aa-Ba-Ca") | {"route": "Aa. Ba. Ca"})
listed_routes.rows = real
one = page(True, n1="Aa. Ba. Ca", n4="Cc-Cb-Bc")
one["entries"][0] |= light(1, "Aa-Ba-Ca") | {"route": "Aa. Ba. Ca"}
same("a misprint row that holds", faults(one, **ONE), [])
for what, row in {"two squares of it changed": {"routes": {"1-across": ["Aa. Bb. Cb", "Aa. Ba. Ca"]}},
                  "a number nothing like the print": {"routes": {"1-across": ["Aa. Ba. Bc", "Aa. Ba. Ca"]}},
                  "a reading that passes it by": {"reads": "Aa-Ab-Ac", "text": "cow"}}.items():
    same(f"refused of a misprint: {what}", bool(faults(one, **{**ONE, **row})), True)
clash = {(2, 0): {"1-across": "X", "2-across": "Y"}, (2, 1): {"3-across": "Y", "4-across": "X"}}
same("a refused fill is told of the exchange", [("Only Ca and Cb disagree" in a, "1-across and 3-across or of 2-across and 4-across" in a)
                                                 for a in listed_routes.advice(page(), clash)], [(True, True)])
same("not where the letters do not cross over", listed_routes.advice(page(), {**clash, (2, 1): {"3-across": "Z", "4-across": "X"}}), [])
same("nor on a page of plain lights", listed_routes.advice({**page(), "lightPaths": "line"}, clash), [])
for pid, row in real().items():
    same(f"{pid}: its row mends a square", (listed_routes.misprinted if row.get("misprint") else listed_routes.exchanged)(row["routes"])
         is not None, True)
sys.exit(1 if fails else 0)
