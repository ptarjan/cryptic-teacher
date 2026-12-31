"""book_typed_pages: a reprint book's clue list is matched to the one saved page it first ran on, a clue whose number the
scan lost goes to the light the page prints it at, and a list with a clue in doubt is not written (plain script)."""
import json
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import book_typed_pages as bt
from _check import quiet_want_got_args as check, fails


def clue(number, text, count):
    return {"number": number, "clue": text, "enumeration": count}


WORDS = ["Gardener keeps a very old spade indoors", "Sailor returning with a crate of lemons",
         "Doctor in the north mislaid his hat", "Quiet evening spoiled by brass bands", "Runner left behind at the harbour wall"]
page = {"clues": {**{f"{n}-across": {"text": t, "enumeration": str(n + 3)} for n, t in enumerate(WORDS, 1)},
                  "1-down": {"text": "", "enumeration": "6"}, "2-down": {"text": "Bird seen over the lake at dusk", "enumeration": "4"}}}
other = {"clues": {f"{n}-across": {"text": t[::-1], "enumeration": "5"} for n, t in enumerate(WORDS, 1)}}
book = {"across": [clue(str(n), t, str(n + 3)) for n, t in enumerate(WORDS, 1)],
        "down": [clue(None, "Vessel seen in the bath", "6"), clue(None, "Bird seen over the lake at dusk", "4")]}
readings = {"listener-3104": other, "listener-3105": page}

check("the page is the one whose clues the book prints", "listener-3105", bt.page_of(book, readings))
check("no page is taken when two print the clues", None, bt.page_of(book, {**readings, "listener-3106": page}))
check("no page is taken when none prints them", None, bt.page_of(book, {"listener-3104": other}))
got, faults = bt.laid(book, page)
check("every clue is laid", [], faults)
check("a clue with no number takes the page's light for its words", "4", got["2-down"]["enumeration"])
check("the one left takes the light the page numbers and could not read", "Vessel seen in the bath", got["1-down"]["clue"])
wrong = {**book, "down": [clue(None, "Vessel seen in the bath", "9"), book["down"][1]]}
check("not where the counts differ", 1, len(bt.laid(wrong, page)[1]))
late = {**book, "down": [book["down"][1], book["down"][0]]}
check("not where the light is out of the list's order", 1, len(bt.laid(late, page)[1]))
moved = {**book, "across": [clue("4", WORDS[0], "4"), *book["across"][1:]]}
check("a number that is another clue's on the page is a fault", True, "4-across is the page's 1-across" in bt.laid(moved, page)[1])
check("the lines are a reader's", ["A 1 " + WORDS[0] + " (4)", "A 2 " + WORDS[1] + " (5)"], list(bt.typed_lines(got))[:2])

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "listener-3105.json").write_text(json.dumps(page))
    (tmp / "book.txt").write_text("")
    import parse_penguin_book
    was, parse_penguin_book.parse_book = parse_penguin_book.parse_book, lambda path, barred=False: [{**book, "preamble": "Two lights are alike."}, moved]
    try:
        bt.main(["thebook", "--numbers", "3104-3106", "--out", str(tmp / "out"), "--text", str(tmp / "book.txt"), "--store", str(tmp)])
    finally:
        parse_penguin_book.parse_book = was
    from file_held_copies import typed_clues
    clues, why = typed_clues([tmp / "out" / "thebook" / "listener-3105.txt"])
    check("the filer reads the file", (None, 7), (why, len(clues or ())))
    check("the filer keeps words and count", ("Vessel seen in the bath", "6"), clues["1-down"])
    check("the preamble goes in the note", "preamble: Two lights are alike.\n",
          (tmp / "out" / "thebook" / "listener-3105.note.txt").read_text())

sys.exit(1 if fails else 0)
