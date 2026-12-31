#!/usr/bin/env python3
# A hand mend of a book's scan is made where its words stand once, and makes that book alone due again.
#
#     python3 tests/test_book_mends.py
import datetime
import sys

import _path  # puts tools/ on sys.path
import book_mends
import book_queue
from _check import silent_noted_got_want as check, fails

for name, row in book_mends.books().items():
    check(f"{name}: since is a UTC time", datetime.datetime.fromisoformat(row["since"]).utcoffset(), datetime.timedelta(0))
    # A time ahead of the clock keeps the book due through every read until that time comes.
    check(f"{name}: since is not in the future", datetime.datetime.fromisoformat(row["since"]) <= datetime.datetime.now(datetime.timezone.utc), True)
    for read, printed, why in row["mends"]:
        check(f"{name}: {read!r} is changed, with its reason", bool(read != printed and why), True)

    for words, before, why in row.get("moves", ()):
        check(f"{name}: {words!r} is moved, with its reason", bool(words and why and words != before), True)

    for words, word, why in row.get("printed", ()):
        check(f"{name}: {word!r} is a word of the clue, with its reason", bool(word in words.split() and why), True)

_row = {"since": "", "printed": [["on th deck", "th", "x"]]}
book_mends.books = lambda: {"b": _row}
check("a word the book prints odd is kept in its own clue alone",
      (book_mends.kept("b", "Sat on th deck (4)"), book_mends.kept("b", "In th end (4)"), book_mends.kept("c", "Sat on th deck (4)")),
      (["th"], [], []))
check("and is marked on the record", book_mends.mark("b", {"clues": {"across": [{"clue": {"text": "Sat on th deck"}},
                                                                                 {"clue": {"text": "Sat"}}]}}),
      {"clues": {"across": [{"clue": {"text": "Sat on th deck", "asPrinted": ["th"]}}, {"clue": {"text": "Sat"}}]}})
book_mends.books = lambda: {"b": {"since": "2999-01-01T00:00:00+00:00", "mends": [["tbe cat", "the cat", "x"]]}}
check("mended", book_mends.apply("b", "See tbe cat"), "See the cat")
check("twice is left", book_mends.apply("b", "tbe cat, tbe cat"), "tbe cat, tbe cat")
check("another book is left", book_mends.apply("c", "tbe cat"), "tbe cat")
book_mends.books = lambda: {"b": {"since": "", "moves": [["4 Four (4)\n", "5 Five (4)", "x"]]}, "c": {"since": "", "moves": [["9 Odd (4)\n", "", "x"]]}}
check("a clue is moved to its place", book_mends.apply("b", "3 Three (5)\n5 Five (4)\n4 Four (4)\n"), "3 Three (5)\n4 Four (4)\n5 Five (4)\n")
check("one whose place is not found is left", book_mends.apply("b", "4 Four (4)\n3 Three (5)\n"), "4 Four (4)\n3 Three (5)\n")
check("a clue printed for no light is taken out", book_mends.apply("c", "8 Even (4)\n9 Odd (4)\n"), "8 Even (4)\n")
book_mends.books = lambda: {"b": {"since": "2999-01-01T00:00:00+00:00"}}
book_queue.reads = lambda: {b: {"on": "2998-01-01T00:00:00+00:00"} for b in ("b", "c")}
check("a new mend makes its book due", (book_queue.due("b"), book_queue.due("c")), (True, False))
sys.exit(1 if fails else 0)
