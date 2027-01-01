#!/usr/bin/env python3
"""Printed answers read by machine that nothing on the board checks.

    python3 tools/unproved_answers.py [--out FILE]     # report only: writes no puzzle

A printed answer is held to its crossings. Where a crossing light has no printed answer, a letter misread in that
square passes: a model's solve is free to leave the light blank or to fill it around the misread. Lists every
printed answer (provenance.printed_answers, less those a person or a write-up checked) that crosses such a light and
holds a word ocr_clues does not know. A misread that spells known words (OLDSAVING for OLDSAYING) is not found.
Reads the whole corpus, so it runs in CI (.github/workflows/unproved-answers.yml).
"""
import argparse
import re
import sys
from pathlib import Path

import build_clue_lm
import ocr_clues
import provenance
import puzzle_io
import puzzle_paths
from groups import entry_id


def cells(entry):
    x, y = entry["position"]["x"], entry["position"]["y"]
    across = entry["direction"] == "across"
    return {(x + i, y) if across else (x, y + i) for i in range(entry["length"])}


def words(entry, by_id):
    """The words of a light's answer: the enumeration's counts cut from it, a linked light's from the whole
    group's letters. A light of a group the counts do not fit is judged with its group, as one word."""
    group = [by_id[g] for g in entry.get("group") or [] if g in by_id]
    if len(group) < 2:
        return build_clue_lm.answer_words(entry)
    letters = "".join(e.get("solution") or "" for e in group)
    if not all(e.get("solution") for e in group):
        return []  # part of the phrase is missing: its words cannot be cut
    return build_clue_lm.answer_words({"solution": letters, "clue": group[0].get("clue")})


def unproved(puzzle, known=ocr_clues.known):
    """[(light, answer, unknown words, crossing lights with no printed answer), ...] of one puzzle."""
    printed = provenance.printed_answers(puzzle)
    entries = [e for e in puzzle.get("entries") or [] if e.get("position")]
    by_id = {entry_id(e): e for e in entries}
    solutions = puzzle.get("solutions") or {}
    checked = set(solutions.get("hand") or ()) | set(solutions.get("graded") or ())
    held = {eid: cells(e) for eid, e in by_id.items()}
    out = []
    for eid, answer in printed.items():
        if eid not in by_id or eid in checked or not re.fullmatch("[A-Za-z]+", answer or ""):
            continue
        blank = sorted(other for other, squares in held.items()
                       if other not in printed and squares & held[eid])
        if not blank:
            continue
        entry = {**by_id[eid], "solution": answer}
        unknown = [w for w in words(entry, {**by_id, eid: entry}) if len(w) > 1 and not known(w)]
        if unknown:
            out.append((eid, answer, [w.upper() for w in unknown], blank))
    return out


def main(argv=None):
    args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    args.add_argument("--out", type=Path, help="also write the list to this file, tab separated")
    args = args.parse_args(argv)
    rows, read = [], 0
    for path in puzzle_paths.puzzle_files():
        puzzle = puzzle_io.read_puzzle_file(path)
        read += 1
        rows += [(puzzle["id"], eid, answer, " ".join(unknown), " ".join(blank))
                 for eid, answer, unknown, blank in unproved(puzzle)]
    head = ("puzzle", "light", "answer", "unknown words", "crossing lights with no printed answer")
    text = "".join("\t".join(row) + "\n" for row in [head, *rows])
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    sys.stdout.write(text)
    print(f"{len(rows)} printed answers to look at, of {read} puzzles read")
    return 0


if __name__ == "__main__":
    sys.exit(main())
