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
    for read, printed, why in row["mends"]:
        check(f"{name}: {read!r} is changed, with its reason", bool(read != printed and why), True)

book_mends.books = lambda: {"b": {"since": "2999-01-01T00:00:00+00:00", "mends": [["tbe cat", "the cat", "x"]]}}
check("mended", book_mends.apply("b", "See tbe cat"), "See the cat")
check("twice is left", book_mends.apply("b", "tbe cat, tbe cat"), "tbe cat, tbe cat")
check("another book is left", book_mends.apply("c", "tbe cat"), "tbe cat")
book_queue.reads = lambda: {b: {"on": "2998-01-01T00:00:00+00:00"} for b in ("b", "c")}
check("a new mend makes its book due", (book_queue.due("b"), book_queue.due("c")), (True, False))
sys.exit(1 if fails else 0)
