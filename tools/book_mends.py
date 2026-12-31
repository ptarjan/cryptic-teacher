"""Slips of a book's scan put right by hand, one at a time (tools/data/book_mends.json).

kept() names the words of a clue that look like a slip and are the print's own, the row's "printed": the word check takes
them, and mark() writes them on the record as `asPrinted`, as the papers' filers do.

A row of "moves" is a clue the scan set down in another place of the list: [the clue as saved, the words it is printed
before, how it is known]. No letter of it changes. With "" for the place it is taken out: a clue the book prints for no light.

apply() is run on a book's saved text before it is split into puzzles; since() makes a book with a new mend due
for a re-read (tools/book_queue.py), and no other.
"""
import functools
import json
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data" / "book_mends.json"


@functools.lru_cache(maxsize=1)
def books():
    return json.loads(DATA.read_text(encoding="utf-8"))["books"]


def since(identifier):
    """The UTC time of the book's newest mend, "" with none."""
    return books().get(identifier, {}).get("since", "")


def apply(identifier, text):
    """`text` with the book's mends made. One whose words do not stand exactly once is left, and named."""
    row = books().get(identifier, {})
    for read, printed, _ in row.get("mends", ()):
        if text.count(read) == 1:
            text = text.replace(read, printed)
        else:
            print(f"book_mends.json: {read!r} stands {text.count(read)} times in {identifier}, not mended", file=sys.stderr)
    for words, before, _ in row.get("moves", ()):
        rest = text.replace(words, "")
        if text.count(words) == 1 and (not before or rest.count(before) == 1):
            text = rest.replace(before, words + before) if before else rest
        else:
            print(f"book_mends.json: {words!r} or its place {before!r} does not stand once in {identifier}, not moved", file=sys.stderr)
    return text


def kept(identifier, text):
    """The words of the clue `text` that the book itself prints odd, each named in the row of that very clue."""
    return [word for words, word, _ in books().get(identifier, {}).get("printed", ())
            if words in (text or "") and word in text.split()]


def mark(identifier, record):
    """`record`, a clue list or a puzzle, with each clue's kept() words as its `asPrinted`."""
    lights = [x for way in (record.get("clues") or {}).values() for x in way] + list(record.get("entries") or ())
    for light in lights:
        clue = light.get("clue") or {}
        if words := kept(identifier, clue.get("text")):
            clue["asPrinted"] = words
    return record
