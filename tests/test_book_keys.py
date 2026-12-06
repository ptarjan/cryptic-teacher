#!/usr/bin/env python3
# Does tools/book_keys.py read the answer list a book prints at its back, match it to ONE puzzle, and
# file its answers as printed? Every word and puzzle here is invented: no book text lives in the repo.
#
#     python3 tests/test_book_keys.py
import os
import sys
from pathlib import Path

os.chdir(Path(__file__).resolve().parent.parent / "tools")
import _path  # puts tools/ on sys.path
import book_keys as K

fails = 0


def run(cases):
    global fails
    for what, have, want in cases:
        ok = have == want
        fails += not ok
        print(("ok   " if ok else "FAIL ") + what + ("" if ok else f": expected {want!r}, got {have!r}"))


def puzzle(pid, across, down, width=5, origin="unsolved", fill=True):
    """Three across lights (rows 0, 2, 4) and three down lights (columns 0, 2, 4) of a 5-high grid."""
    entries = []
    for number, y, word in zip((1, 4, 5), (0, 2, 4), across):
        entries.append({"number": number, "direction": "across", "position": {"x": 0, "y": y}, "length": width,
                        "clue": {"text": f"clue {number}a {pid}", "enumeration": str(width)},
                        **({"solution": word} if fill and word else {})})
    for number, x, word in zip((1, 2, 3), (0, 2, 4), down):
        entries.append({"number": number, "direction": "down", "position": {"x": x, "y": 0}, "length": 5,
                        "clue": {"text": f"clue {number}d {pid}", "enumeration": "5"},
                        **({"solution": word} if fill and word else {})})
    solutions = {"origin": origin, **({"model": "opus", "date": "2026-12-01", "check": "6 entries, 9 crossings, 0 conflicts",
                                       "officialKey": "never"} if origin == "model" else {})}
    return {"id": pid, "dimensions": {"cols": width, "rows": 5}, "entries": entries, "solutions": solutions}


# Two puzzles on one grid: PLATE/OCEAN/GRAPE and CRANE/TIGER/SPADE (their down words cross the across ones).
A = (["PLATE", "OCEAN", "GRAPE"], ["PAOXG", "ABEDA", "EONRE"])
B = (["CRANE", "TIGER", "SPADE"], ["CQTZS", "AKGMA", "EDRXE"])
K.MIN_AGREE = 4        # the invented puzzles have six lights, a book's have twenty-four and more
TEXT = """\
Some page of clues
ACROSS
1 A clue about nothing (5)
DOWN
1 Another clue (5)

74 | 3
ACROSS: 1 Plate, 4 O-
cean, 5 Grape. DOWN: 1 Pa-
oxg, 2 Abeda, 3 Eonre.221

ACROSS: | Crane, 4 Tiger, 5 Spade.
DOWN: 1 Cqtzs, 2 Akgma, 3 Edrxe.
"""
keys = K.keys_of(TEXT)
run((
    ("a clue list is not a key, the two answer lists are", len(keys), 2),
    ("a hyphen split over lines is joined", keys[0]["down"][1], "PAOXG"),
    ("a hyphen inside an answer stays a word break", keys[0]["shape"][(4, "across")], (1, 4)),
    ("a page number glued to the last answer is dropped", keys[0]["down"][3], "EONRE"),
    ("DOWN after a full stop on the same line is a heading", sorted(keys[0]["across"]), [1, 4, 5]),
    ("a bar is a lost 1", keys[1]["across"][1], "CRANE"),
))

# Matching: the puzzles on one grid are told apart by what they already answer, a unique grid by its lights.
wide = puzzle("book-23903", ["PLATEX", "OCEANX", "GRAPEX"], ["PAOXG", "ABEDA", "EONRE"], width=6, fill=False)
wide_key = K.keys_of("ACROSS: 1 Platex, 4 Oceanx, 5 Grapex. DOWN: 1 Paoxg, 2 Abeda, 3 Eonre.\n")[0]
mine = puzzle("book-23901", A[0], ["PBOXG", "ABEDA", "EONRE"], origin="model")
other = puzzle("book-23902", B[0], B[1], origin="model")
for p in (mine, other):
    p["source"] = {"book": {"identifier": "isbn_9780330451789"}}
got, why = K.matches(keys + [wide_key], [mine, other, wide])
run((
    ("a model fill finds its own key", got["book-23901"]["down"][1], "PAOXG"),
    ("the other puzzle on the grid finds its own", got["book-23902"]["across"][4], "TIGER"),
    ("an unsolved puzzle on a grid of its own takes the key that fits", got["book-23903"] is wide_key, True),
))
twin = puzzle("book-23904", A[0], A[1], fill=False)
twin2 = puzzle("book-23905", A[0], A[1], fill=False)
got, why = K.matches(keys, [twin, twin2])
run((
    ("two unsolved puzzles on one grid are told apart by nothing, so neither is filed", got, {}),
    ("and each says why", sorted(why), ["book-23904", "book-23905"]),
))

# The answers filed: the key wins over a model fill, the lights it differs in are named, the rest stand.
new, kind, notes = K.plan(mine, keys[0], known=frozenset())
by = {(e["number"], e["direction"]): e.get("solution") for e in new["entries"]}
run((
    ("every light answered, the book's answers published", kind, "published"),
    ("the key's answer replaces the model's", by[(1, "down")], "PAOXG"),
    ("provenance says it was a model fill", new["solutions"], {"origin": "published", "previousOrigin": "model"}),
    ("clue words untouched", new["entries"][0]["clue"]["text"], mine["entries"][0]["clue"]["text"]),
    ("a published puzzle is never rewritten",
     K.plan({**mine, "solutions": {"origin": "published"}}, keys[0], frozenset())[1], "already published"),
))

# A misread number, a letter dropped and a missing entry are mended only as far as the crossings decide.
slipped = K.keys_of("ACROSS: 1 Plate, 4 Ocean, 5 Grapes. DOWN: 1 Paoxg, 5 Abeda, 3 Eonre.\n")[0]
new, kind, notes = K.plan(mine, slipped, known=frozenset())
by = {(e["number"], e["direction"]): e.get("solution") for e in new["entries"]}
run((
    ("2 down misread as 5 goes back to its light", by[(2, "down")], "ABEDA"),
    ("a word one letter too long is cut to what the file and crossings hold", by[(5, "across")], "GRAPE"),
))
gap = K.keys_of("ACROSS: 1 Plate, 4 Ocean, 5 Grape. DOWN: 1 Paoxg, 3 Eonre, 2 Abeda.\n")[0]
nogap = {**gap, "list": {**gap["list"], "down": gap["list"]["down"][:2]}}
fill, kept, notes = K.settle(puzzle("book-23906", A[0], A[1], fill=False), nogap, frozenset())
run((
    ("a light the key lacks keeps the letters its crossings give", "".join(c or "." for c in kept[(2, "down")]), "A.E.A"),
))
# A puzzle held as its clues alone takes the one key whose answers have its lengths and word breaks.
def light(count, length=5):
    return {"clue": {"text": "a clue", "enumeration": count}, "length": length}


plain = {"clues": {"across": [light("5")] * 3, "down": [light("5")] * 3}}
# Key 0 prints "O-cean" and "Pa-oxg": a hyphen at a line end reads as a word break too.
hyphened = {"clues": {"across": [light("5"), light("1,4"), light("5")], "down": [light("2,3"), light("5"), light("5")]}}
short = {"clues": {"across": [light("5")] * 3, "down": [light("5")] * 2}}
run((
    ("the clue counts pick the key whose words break as they say", K.record_keys(plain, keys), [1]),
    ("a split word in a count picks the key that splits it", K.record_keys(hyphened, keys), [0]),
    ("a clue list one light short fits no key", K.record_keys(short, keys), []),
    ("a puzzle whose answers are what the key gives is left as it is",
     K.same_answers(mine, {**mine, "entries": [dict(e) for e in mine["entries"]]}), True),
))

# Acquiring a book files its key at once (acquire_book.file_keys), and only for a whole real run.
import argparse
import tempfile

import acquire_book as AB

calls = []
original_calls = []
real_file_book = K.file_book
real_file_originals = K.file_originals
K.file_originals = lambda identifier, write=False, **kw: (
    original_calls.append((identifier, write, kw.get("text"))) or {"done": []})
K.file_book = lambda identifier, write=False, err=None, root=None, text=None: (
    calls.append((identifier, write, root, text)) or {"keys": 2, "done": [1], "left": {}})
with tempfile.TemporaryDirectory() as tmp:
    text_path = Path(tmp) / "book.txt"
    text_path.write_text(TEXT, encoding="utf-8")
    def ask(identifier, **kw):
        return argparse.Namespace(**{"identifier": identifier, "file": True, "max_pages": None,
                                     "only": None, "limit": None, **kw})
    AB.file_keys(ask("isbn_9780330451789"), Path(tmp) / "puzzles", text_path)
    AB.file_keys(ask("x", file=False), Path(tmp), text_path)
    AB.file_keys(ask("y", only=[3]), Path(tmp), text_path)
K.file_book = real_file_book
K.file_originals = real_file_originals
run((
    ("a --file run files the key of the book it acquired", [c[:2] for c in calls], [("isbn_9780330451789", True)]),
    ("from the text it read", calls[0][3], TEXT),
    ("into the puzzle folder it filed in", calls[0][2].name, "puzzles"),
    ("and passes the key to the held Telegraph originals of the book's copies too",
     [c[:2] for c in original_calls], [("isbn_9780330451789", True)]),
))

# A clues-only record is a copy of a held puzzle only where its clues are that puzzle's, clue for clue.
original = {"entries": [{"clue": {"text": f"Clue number {i} of the original puzzle"}} for i in range(10)]}
copy = {"clues": {"across": [{"clue": {"text": f"Clue number {i} of the original puzzle"}} for i in range(5)],
                  "down": [{"clue": {"text": f"Clue number {i} of the original puzzle"}} for i in range(5, 10)]}}
cut = {"clues": {"across": copy["clues"]["across"], "down": [
    {"clue": {"text": f"Clue number {i} of the original puzzle."}} for i in range(5, 10)]}}
other = {"clues": {"across": [{"clue": {"text": f"A wholly different clue {i} here"}} for i in range(10)], "down": []}}
run((
    ("a record whose clues are the original's is its copy", K.clues_match(copy, original), True),
    ("a stray mark does not make it another puzzle", K.clues_match(cut, original), True),
    ("other clues are not", K.clues_match(other, original), False),
))
sys.exit(1 if fails else 0)
