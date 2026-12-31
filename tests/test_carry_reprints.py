#!/usr/bin/env python3
# Does reprints.carried give an unsolved copy its other print's answers and
# solutions block (a model solve stays model, an official key stays published),
# let a model fill take a published key, and leave every other pair alone?
#
#     python3 tests/test_carry_reprints.py
import os
import sys
from pathlib import Path

os.chdir(Path(__file__).resolve().parent.parent / "tools")
import _path  # puts tools/ on sys.path
import reprints as R

fails = 0


def run(cases):
    global fails
    for what, have, want in cases:
        ok = have == want
        fails += not ok
        print(("ok   " if ok else "FAIL ") + what + ("" if ok else f": expected {want!r}, got {have!r}"))


def puzzle(pid, origin, answers, **solutions):
    entries = [{"number": n, "direction": "across", "position": {"x": 0, "y": n}, "length": 3,
                "clue": {"text": f"clue {n} {pid}", "enumeration": "3"},
                **({"solution": a} if a else {})} for n, a in enumerate(answers, 1)]
    return {"id": pid, "dimensions": {"cols": 3, "rows": 3}, "entries": entries,
            "solutions": {"origin": origin, **solutions}}


unsolved = puzzle("book-1", "unsolved", [None, None])
model = puzzle("sundaytimes-1", "model", ["CAT", "DOG"], model="opus", date="2026-12-01", check="2 entries")
published = puzzle("sundaytimes-2", "published", ["CAT", "DOG"])
got = R.carried(unsolved, model)
run((
    ("answers carried", [e["solution"] for e in got["entries"]], ["CAT", "DOG"]),
    ("model stays model", got["solutions"]["origin"], "model"),
    ("model detail kept", got["solutions"]["model"], "opus"),
    ("check says where from", "sundaytimes-1" in got["solutions"]["check"], True),
    ("clue words stay", got["entries"][0]["clue"]["text"], "clue 1 book-1"),
    ("published stays published", R.carried(unsolved, published)["solutions"], {"origin": "published"}),
    ("model takes the key", R.carried(model, published)["solutions"], {"origin": "published"}),
    ("published is not overwritten", R.carried(published, model), None),
    ("two unsolved carry nothing", R.carried(unsolved, puzzle("book-2", "unsolved", [None, None])), None),
    ("a model never replaces a model", R.carried(model, puzzle("x-1", "model", ["CAT", "DOG"])), None),
))

# The lights with no clue are matched by their cells: the two prints list them in any order.
top, side = ([{"x": x, "y": 0} for x in range(3)], [{"x": 0, "y": y} for y in range(3)])
ten = {**model, "unclued": [{"cells": side, "solution": "TAR"}, {"cells": top, "solution": "TIN"}]}
bare = [{"cells": top}, {"cells": side}]
of = lambda t, s=ten: [u.get("solution") for u in (R.carried({**t, "unclued": bare}, s) or {}).get("unclued", ())]
twin = puzzle("book-4", "model", ["CAT", "DOG"], model="other")
run((
    ("unclued answers go with the rest", of(unsolved), ["TIN", "TAR"]),
    ("and alone to a copy with every other answer", of(twin), ["TIN", "TAR"]),
    ("whose own solve stays", R.carried({**twin, "unclued": bare}, ten)["solutions"], twin["solutions"]),
    ("not where a clued answer differs", of(puzzle("book-4", "model", ["CAT", "DIG"])), []),
    ("nor from a model into a published copy", of(published), []),
    ("an unclued answer held is not replaced",
     R.carried({**twin, "unclued": [{"cells": top, "solution": "TON"}]}, ten), None),
    ("an unclued light the source leaves blank stays blank",
     [u.get("solution") for u in R.carried({**unsolved, "unclued": bare}, model)["unclued"]], [None, None]),
))

# A figure that is an answer's number goes with that answer, between two prints of the same bases only.
bases = {"values": {"C": 0}, "across": [9], "down": [5]}
figures = puzzle("book-3", "model", ["332", "61"], model="opus", check="2 entries")
figures["entries"][0]["alteration"] = {"from": "ENSNARE", "steps": [{"op": "inBase"}]}
figures["numberBases"] = {**bases, "words": "the book's wording"}
of = lambda filed: [e.get("alteration") for e in R.carried({**unsolved, **filed}, figures)["entries"]]
run((
    ("a number goes with its answer", of({"numberBases": {**bases, "words": "the paper's"}}),
     [{"from": "ENSNARE", "steps": [{"op": "inBase"}]}, None]),
    ("not where the bases differ", of({"numberBases": {**bases, "across": [8]}}), [None, None]),
    ("nor where none are filed", of({}), [None, None]),
))

# The burn's queue solves one of a both-unsolved reprint pair, the newspaper's copy.
import prereset_plan as P
import carry_reprint_answers as C


def row(pid, solved=False):
    return {"id": pid, "hasSolutions": solved}


def ids(rows):
    return sorted(r["id"] for r in rows)


run((
    ("both unsolved: the newspaper's copy is solved",
     ids(P.without_reprint_twins([row("book-43065"), row("sundaytimes-2520")])), ["sundaytimes-2520"]),
    ("both unsolved, either order",
     ids(P.without_reprint_twins([row("sundaytimes-2520"), row("book-43065")])), ["sundaytimes-2520"]),
    ("a partner not queued leaves the row", ids(P.without_reprint_twins([row("book-43065")])), ["book-43065"]),
    ("an answered row is never dropped",
     ids(P.without_reprint_twins([row("book-43065", True), row("sundaytimes-2520")])),
     ["book-43065", "sundaytimes-2520"]),
    ("a row with no partner stays", ids(P.without_reprint_twins([row("azed-1")])), ["azed-1"]),
))

# carry() reports what plan() finds, so the burn's worker_carry (which runs the
# script for the puzzle it files) and the sweep share the one implementation.
real_plan = C.plan
C.plan = lambda only=(): ({"book-1": ("sundaytimes-1", got, Path("/nonexistent/book-1.json"))}, ["a note"])
done, notes, found = C.carry(["book-1"])
run((
    ("carry lists the target, source and origin", done, [("book-1", "sundaytimes-1", "model")]),
    ("carry passes the notes on", notes, ["a note"]),
    ("carry counts what plan found", found, 1),
))
C.plan = real_plan

# --unsolved: a puzzle with no answer is paired with the held one its clues are, one of the two a book
# (12-25: sundaytimes-2367 = book-42011). Two newspapers alike wait for a REPRINTS row.
files = {p["id"]: p for p in (unsolved, model, published, puzzle("times-9", "unsolved", [None, None]))}
alike = {"book-1": ["sundaytimes-1"], "times-9": ["sundaytimes-2", "book-1"], "sundaytimes-1": ["book-1"]}
run((
    ("an unsolved book takes its newspaper copy, a newspaper its book, and an answered or unheld one nothing",
     C.found_pairs(["book-1", "times-9", "sundaytimes-1", "gone-1"], files.get, lambda p: alike[p["id"]]),
     [("book-1", "sundaytimes-1"), ("times-9", "book-1")]),
))

# A model fill and the paper's key may differ in up to two lights, the key winning;
# mismatch() stays strict by default.
wrong = puzzle("book-3", "model", ["CAT", "DOG", "EEL"], model="opus", date="2026-12-01", check="3 entries")
key = puzzle("telegraph-3", "published", ["CAT", "DOT", "EEL"])
key2 = puzzle("telegraph-4", "published", ["CAT", "DOT", "EEK"])
key3 = puzzle("telegraph-5", "published", ["COT", "DOT", "EEK"])


def same_words(p, q):
    """`p` with the clue words of `q`: one clue in two prints."""
    return {**p, "entries": [{**e, "clue": dict(f["clue"])} for e, f in zip(p["entries"], q["entries"])]}


key = same_words(key, wrong)
took = R.carried(wrong, key)
run((
    ("strict by default", bool(R.mismatch(wrong, key)), True),
    ("one differing light allowed", R.mismatch(wrong, key, 2), None),
    ("two differing lights allowed", R.mismatch(wrong, key2, 2), None),
    ("three differing lights refused", bool(R.mismatch(wrong, key3, 2)), True),
    ("the key's answers win", [e["solution"] for e in took["entries"]], ["CAT", "DOT", "EEL"]),
    ("the key's solutions block", took["solutions"], {"origin": "published"}),
))

# A light whose clue was reworded in the other print is another clue: the key's answer to it is not
# carried (times-25205 against times-25451, 7 across HOB against HUB). Nor does a key replace an
# answer the paper itself printed, where the clue words agree (a scan's misread).
reworded = same_words(key, wrong)
reworded["entries"][1]["clue"]["text"] = "another clue altogether"
printed_model = {**wrong, "solutions": {**wrong["solutions"], "printed": {"2-across": "DOG"}}}
run((
    ("a reworded clue keeps the model's answer",
     [e["solution"] for e in R.carried(wrong, reworded)["entries"]], ["CAT", "DOG", "EEL"]),
    ("the paper's printed answer is not replaced",
     [e["solution"] for e in R.carried(printed_model, key)["entries"]], ["CAT", "DOG", "EEL"]),
    ("an unprinted light with the same words still takes the key",
     [e["solution"] for e in R.carried(wrong, key)["entries"]], ["CAT", "DOT", "EEL"]),
))
# A copy the reader is redirected to takes the hints too: a hint travels to the same answer under the same words,
# its offsets placed again, and a light worded differently is left and named.
def hinted_light(n, text, answer, hint=False):
    e = {"number": n, "direction": "across", "position": {"x": 0, "y": n}, "length": 3,
         "clue": {"text": text, "enumeration": "3"}, "solution": answer}
    if hint:
        e["annotation"] = {"definitions": [{"text": "pet", "at": text.index("pet")}]}
    return e


book = {"id": "book-1", "annotatedBy": ["m"], "entries": [
    hinted_light(1, '"A pet", said', "CAT", True), hinted_light(2, "A pet at home", "DOG", True)]}
paper = {"id": "sundaytel-1", "entries": [
    hinted_light(1, "A pet, said", "CAT"), hinted_light(2, "Pet at home", "DOG")]}
took, left = R.hinted(paper, book)
run((
    ("the hint travels across punctuation", took["entries"][0]["annotation"]["definitions"][0]["at"], 2),
    ("the copy keeps its own words", took["entries"][0]["clue"]["text"], "A pet, said"),
    ("a reworded light is left", "annotation" in took["entries"][1], False),
    ("and named", left, ["2-across"]),
    ("who hinted it travels", took["annotatedBy"], ["m"]),
    ("the source is untouched", book["entries"][0]["annotation"]["definitions"][0]["at"], 3),
    ("nothing to carry twice", R.hinted(took, book), (None, ["2-across"])),
))
sys.exit(1 if fails else 0)
