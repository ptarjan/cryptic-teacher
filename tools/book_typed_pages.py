#!/usr/bin/env python3
"""Lay a reprint book's clue lists out as a typed reading of the newspaper pages its puzzles first ran on.

    python3 tools/book_typed_pages.py <identifier> --numbers 3104-3420 --out DIR
    python3 tools/file_typed_pages.py --readings DIR --series listener --out verdicts.jsonl

A barred book (the Listener's) prints no grid its text can give and no size, and its answers seldom cross as they stand,
so its puzzles cannot be filed from the book. The same crosswords ran in the paper, and where that page is saved our
reading of it holds the clue numbers and the grid's picture, but rarely every clue. The book's list and the page's are
one list set twice: this matches them (page_of: the clues they share, no other page near), puts a book clue whose number
the scan lost on the light the page prints it at (laid), and writes <out>/<identifier>/<id>.txt and .note.txt, the files
tools/file_typed_pages.py takes from a reader. That tool judges: a clue stands only where the page's own reading or its
saved lines spell the same words, and the grid is the page's.

Nothing is filed or changed here. A puzzle with a clue on no light, or two on one, is named and not written.
"""
import argparse
import difflib
import json
import re
import sys
from pathlib import Path

import clue_text
import clues_only

#: A book clue and a page's are one clue at this likeness of their letters: both are scans, and other clues of a puzzle
#: are far under it.
ALIKE = 0.8
#: A page is the puzzle's when this many clues of this many letters or more are spelt alike in both. Two crosswords
#: share none; a page read badly still keeps a handful.
SHARED, LONG = 4, 18


def letters(text):
    return re.sub(r"[^a-z]+", "", str(text or "").lower())


def shared(puzzle, reading):
    """How many long clues of the page's `reading` the book's `puzzle` prints letter for letter."""
    ours = {letters(c["clue"]) for d in ("across", "down") for c in puzzle.get(d) or ()}
    return len({t for c in reading["clues"].values() if len(t := letters(c.get("text"))) >= LONG} & ours)


def page_of(puzzle, readings):
    """The id of the one reading of `readings` ({id: reading}) that is the book's `puzzle`, or None."""
    near = [pid for pid, reading in readings.items() if shared(puzzle, reading) >= SHARED]
    return near[0] if len(near) == 1 else None


def in_turn(printed, clue, light, out):
    """Whether `light` numbers `clue` between its neighbours in the book's `printed` list that `out` has laid: a page's
    19 read as a 9 leaves a bare 9 far from the clue's place (No 3132)."""
    direction, number = order(light)
    at = next(i for i, c in enumerate(printed) if c is clue)
    laid_at = [(i, order(k)[1]) for k, c in out.items() if order(k)[0] == direction
               for i, p in enumerate(printed) if p is c]
    return all((n < number) if i < at else (n > number) for i, n in laid_at)


def laid(puzzle, reading):
    """({light id: book clue}, [what stops the list being laid]) of the book's `puzzle` on the page's lights.

    A clue keeps the number the book's scan gives it. One that lost its number takes the light of the page's clue that
    reads like it and no other; failing that, the only light of its direction the page numbers without reading its words
    and with no other count. A number two clues claim, or a clue the page has under another number, is a misread one."""
    out, loose, faults = {}, [], []
    page = reading["clues"]
    for d in ("across", "down"):
        texts = {k: letters(c.get("text")) for k, c in page.items() if k.endswith(f"-{d}") and letters(c.get("text"))}
        for clue in puzzle.get(d) or ():
            said = letters(clue["clue"])
            like = [k for k, t in texts.items() if difflib.SequenceMatcher(None, said, t).ratio() >= ALIKE]
            light = f"{int(clue['number'])}-{d}" if str(clue.get("number") or "").isdigit() else None
            if light and like and light not in like:
                faults.append(f"{light} is the page's {like[0]}")
            light = light or (like[0] if len(like) == 1 else None)
            if not light:
                loose.append((d, clue))
            elif light in out:
                faults.append(f"two clues on {light}")
            else:
                out[light] = clue
    for d, clue in loose:
        count = clue_text.count_total(clue.get("enumeration"))
        bare = [k for k, c in page.items() if k.endswith(f"-{d}") and k not in out and not letters(c.get("text"))
                and clue_text.count_total(c.get("enumeration")) in (None, 0, count)]
        if len(bare) == 1 and sum(e == d for e, _ in loose) == 1 and in_turn(puzzle[d], clue, bare[0], out):
            out[bare[0]] = clue
        else:
            faults.append(f"no light for {clue['clue'][:30]!r}")
    return out, faults


def order(light):
    number, direction = light.split("-")
    return direction, int(number)


def typed_lines(clues):
    """The lines of a reader's .txt for `clues` ({light id: book clue})."""
    for light in sorted(clues, key=order):
        number, direction = light.split("-")
        count = clues[light].get("enumeration")
        yield f"{direction[0].upper()} {number} {clues[light]['clue']}" + (f" ({count})" if count else "")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("identifier", help="the archive.org book")
    ap.add_argument("--numbers", required=True, help="the paper's numbers the book collects, FIRST-LAST: only these pages are read")
    ap.add_argument("--out", type=Path, required=True, help="the --readings folder to write a reader into")
    ap.add_argument("--text", type=Path, help="the book's text (default: the held one)")
    ap.add_argument("--store", type=Path, help="our readings of the pages (default: gale_listener's)")
    args = ap.parse_args(argv)
    import book_queue
    from parse_penguin_book import parse_book
    store = args.store
    if store is None:
        import gale_listener
        store = gale_listener.STORE
    first, last = map(int, args.numbers.split("-"))
    readings = {f"listener-{n}": json.loads(path.read_text(encoding="utf-8")) for n in range(first, last + 1)
                if (path := store / f"listener-{n}.json").exists()}
    folder = args.out / args.identifier
    folder.mkdir(parents=True, exist_ok=True)
    puzzles = parse_book(args.text or book_queue.TEXT_DIR / f"{args.identifier}.txt", clues_only.book_barred(args.identifier))
    written = matched = 0
    for position, puzzle in enumerate(puzzles, 1):
        if not (pid := page_of(puzzle, readings)):
            continue
        matched += 1
        clues, faults = laid(puzzle, readings[pid])
        if faults:
            print(f"#{position} {pid}: not written: {'; '.join(faults)}")
            continue
        (folder / f"{pid}.txt").write_text("\n".join(typed_lines(clues)) + "\n", encoding="utf-8")
        if puzzle.get("preamble"):
            (folder / f"{pid}.note.txt").write_text(f"preamble: {puzzle['preamble']}\n", encoding="utf-8")
        written += 1
        print(f"#{position} {pid}: {len(clues)} clues")
    print(f"{len(puzzles)} puzzles, {matched} on a saved page of {len(readings)}, {written} written to {folder}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
