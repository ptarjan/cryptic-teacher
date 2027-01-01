#!/usr/bin/env python3
# Is a newspaper's alphabetical jigsaw, typed as a list of clues by letter, read as
# one clue for each printed count, and held back unless the counts fill the grid?
#
#     python3 tests/test_lettered_jigsaw.py
#
# A planted 7x5 grid of seven lights (41 letters) and a list that prints two
# clues under one letter, one of them carried on from the other's count.
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import file_typed_pages as ftp

fails = []
GRID = [".......", ".#.#.#.", ".......", ".#.#.#.", "......."]
LINES = ["- [A] Planted first answer (Alice) (7)",
         "- [B] Planted second (7) Planted third answer (7)",
         "- [C] Planted fourth, part A, (2, 3){} and fifth (5)",
         "- [D] Planted sixth answer (5)",
         "- [E] Planted last answer (5)"]


def read(*typings):
    with tempfile.TemporaryDirectory() as scratch:
        paths = []
        for n, lines in enumerate(typings):
            paths.append(Path(scratch) / f"{n}.loose")
            paths[-1].write_text("\n".join(lines) + "\n", encoding="utf-8")
        return ftp.lettered_clues(paths)


one = [line.replace("{}", "...") for line in LINES]
spaced = [line.replace("{}", " ...") for line in LINES]
clues, why = read(one, spaced)
if why or [count for _, count in clues or ()] != ["7", "7", "7", "2, 3", "5", "5", "5"]:
    fails.append(f"a letter's two clues were not read as two: {clues} {why}")
elif clues[1][0] != "(B) Planted second" or clues[2][0] != "(B) Planted third answer" or clues[4][0] != "(C) … and fifth":
    fails.append(f"the clues lost their letter or words: {clues}")
elif why := ftp.lettered_fill(clues, GRID):
    fails.append(f"counts that fill the grid were refused: {why}")
elif not ftp.lettered_fill(clues[:-1], GRID):
    fails.append("a list a clue short of the grid was taken")
if not read(one, one[:-1] + ["- [E] Planted lost answer (5)"])[1]:
    fails.append("readers who differ on a clue were taken")
if not read(one)[1]:
    fails.append("one reader's list was taken")
if read(one[1:], one[1:]) != (None, None) or read(["- A line with no letter (5)"] * 2, one) != (None, None):
    fails.append("a list not lettered from A was taken for an alphabetical jigsaw")

# words that run straight on from the letter take no space after the label, and the label still comes off
import clue_text
on = ["- [A] 's planted first (7)", "- [B] , planted second (7)", "- [C] 'Planted third' (5)", "- [D] … and fourth (5)"]
texts = [text for text, _ in read(on, on)[0] or ()]
if texts != ["(A)'s planted first", "(B), planted second", "(C) 'Planted third'", "(D) … and fourth"]:
    fails.append(f"a clue running on from its letter was spaced wrong: {texts}")
elif [clue_text.LETTER_LABEL.sub("", t) for t in texts] != ["'s planted first", ", planted second", "'Planted third'", "… and fourth"]:
    fails.append(f"a label was not read off its clue: {texts}")

# words in italics go to the clue of their line, and a line of two clues with italics is held
def read_italics(italics):
    placed = {}
    with tempfile.TemporaryDirectory() as scratch:
        paths = [Path(scratch) / f"{n}.loose" for n in range(2)]
        for path in paths:
            path.write_text("\n".join(one) + "\n", encoding="utf-8")
        _, why = ftp.lettered_clues(paths, italics, placed)
    return placed, why


if read_italics({4: [(8, 0)]}) != ({5: [(8, 0)]}, None):
    fails.append(f"italics did not go to their line's clue: {read_italics({4: [(8, 0)]})}")
if "italics" not in (read_italics({2: [(8, 0)]})[1] or ""):
    fails.append("italics on a line of two clues were placed")
with tempfile.TemporaryDirectory() as scratch:
    folders = {n: Path(scratch) / n for n in "ab"}
    for d in folders.values():
        d.mkdir()
        (d / "p.loose").write_text("\n".join(one) + "\n", encoding="utf-8")
        (d / "p.note.txt").write_text("preamble: Solve the clues and then fit the planted answers into the grid wherever they will go.\n",
                                      encoding="utf-8")
    if not ftp.lettered_italics({("italics", 4): [(8, 0)]}, folders, {}, "p"):
        fails.append("a lettered jigsaw's italics were not taken")
    if ftp.lettered_italics({("italics", 4): [(8, 0)], "setting": "verse"}, folders, {}, "p"):
        fails.append("a jigsaw typed with another form was taken for italics alone")
    for d in folders.values():
        (d / "p.note.txt").write_text("preamble: Nine of the planted clues are thematic and have no definition at all.\n", encoding="utf-8")
    if ftp.lettered_italics({("italics", 4): [(8, 0)]}, folders, {}, "p"):
        fails.append("italics were taken on a page no preamble calls a jigsaw")

print("\n".join(fails) or "ok")
sys.exit(1 if fails else 0)
