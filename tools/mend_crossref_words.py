#!/usr/bin/env python3
"""Quote the cross-reference number a words-less `gives` leaf stands for.

A clue like "Fall-guy gets worried about 6" parses the 6 (another light's answer, here OO) as a leaf
`{"gives": "OO", "note": ...}`. Without `words` the validator reads it as letters the preamble supplies and
refuses it ("a block with no clueFragment ... is for letters the preamble supplies"). Where the clue holds
exactly one bare number no other span quotes and the puzzle's annotation has exactly one such leaf, the leaf
is that number: set `words` to its text and `at` to its offset. More than one candidate on either side is
listed, never decided.

    python3 tools/mend_crossref_words.py [--write] [--root=DIR] [PATH ...]

With no PATH, streams every puzzle file under --root (default: this tree's puzzles/) once.
"""
import json
import os
import re
import sys
from pathlib import Path

import annotation

#: A bare cross-reference number in a clue: digits not part of a longer figure ("1,000", "3.5", "70s", "1-2").
NUMBER = re.compile(r"(?<![\w.,'’\-–/£$])\d+(?![\w%]|[.,]\d|[\-–/]\d)")


def _theme_source(puzzle):
    return bool(puzzle.get("preamble") or puzzle.get("themeClue"))


def _nodes(tree):
    yield tree
    for p in tree.get("parts") or []:
        if isinstance(p, dict):
            yield from _nodes(p)


def wordless_leaves(puzzle, entry):
    """Every leaf of the entry's wordplay trees that gives letters, quotes no clue words, and whose
    letters the validator refuses as a block with no clueFragment (letters a deletion takes out, or an
    own-letters piece an op reads, make no such block and are no cross-reference)."""
    import wordplay
    ann = entry["annotation"]
    try:
        blocks = annotation.view(ann, entry, puzzle).get("blocks") or []
    except (wordplay.WordplayError, ValueError, KeyError, TypeError, AttributeError):
        return []
    bare = [b.get("gives") for b in blocks if b.get("gives") and not b.get("clueFragment")]
    return [n for t in annotation.trees(ann) for n in _nodes(t)
            if "parts" not in n and "op" not in n and n.get("gives") and not n.get("words")
            and n["gives"] in bare]


def _quoted(ann, clue, foreign=()):
    """(start, end) of every clue span some definition, indicator, link word or leaf quotes. `foreign`, when the
    puzzle puts definitions in other clues (`definitionSource`), is the (at, text) other entries define by here."""
    spans = [(at, at + len(t)) for at, t in foreign]
    for d in ann.get("definitions") or []:
        if isinstance(d, dict) and isinstance(d.get("text"), str) and isinstance(d.get("at"), int):
            spans.append((d["at"], d["at"] + len(d["text"])))
    for t in annotation.trees(ann):
        for n in _nodes(t):
            for i in n.get("indicators") or []:
                if isinstance(i, dict) and isinstance(i.get("text"), str) and isinstance(i.get("at"), int):
                    spans.append((i["at"], i["at"] + len(i["text"])))
            if isinstance(n.get("words"), str) and isinstance(n.get("at"), int):
                spans.append((n["at"], n["at"] + len(n["words"])))
    for w in ann.get("linkWords") or []:
        if isinstance(w, str) and w and w in clue:
            h = clue.find(w)
            spans.append((h, h + len(w)))
    return spans


def unquoted_numbers(ann, clue, foreign=()):
    """[(offset, text)] of the bare numbers in `clue` that no span of `ann` covers."""
    import definitions
    import validate_annotations
    spans = _quoted(ann, clue, foreign) + [m.span() for m in validate_annotations.WORDED_HINT.finditer(clue)]
    if tail := definitions.ENUM_TAIL.search(clue):
        spans.append(tail.span())      # a printed count "(5, 3)" is no cross-reference
    return [(m.start(), m.group()) for m in NUMBER.finditer(clue)
            if not any(s < m.end() and m.start() < e for s, e in spans)]


def plan(puzzle, entry):
    """None when the clue is not this shape; ("fix", leaf, offset, text) when unambiguous;
    ("ambiguous", why) otherwise."""
    entry = annotation.as_read(entry, puzzle)    # a whole clue printed at another number
    ann = entry.get("annotation")
    clue = (entry.get("clue") or {}).get("text")
    if not isinstance(ann, dict) or not isinstance(clue, str) or _theme_source(puzzle):
        return None
    leaves = wordless_leaves(puzzle, entry)
    if not leaves:
        return None
    if entry.get("definitionSource"):
        ann = {k: v for k, v in ann.items() if k != "definitions"}    # offsets in another clue
    nums = unquoted_numbers(ann, clue, annotation.held_definitions(entry, puzzle))
    if not nums:
        return None
    if len(nums) == 1 and len(leaves) == 1:
        return ("fix", leaves[0], nums[0][0], nums[0][1])
    return ("ambiguous", f"{len(leaves)} words-less leaf(s) {[l['gives'] for l in leaves]}, "
                         f"{len(nums)} unquoted number(s) {[n[1] for n in nums]}")


def mend_puzzle(puzzle):
    """([ "7D" ], [ "7D why" ]): clues mended in place, and ambiguous ones left alone."""
    done, left = [], []
    for e in puzzle.get("entries") or []:
        tag = f"{e.get('number')}{'A' if e.get('direction') == 'across' else 'D'}"
        p = plan(puzzle, e)
        if not p:
            continue
        if p[0] == "ambiguous":
            left.append(f"{tag} {p[1]}")
            continue
        _, leaf, at, text = p
        rest = {k: v for k, v in leaf.items() if k not in ("words", "at")}
        leaf.clear()
        leaf.update({"words": text, "at": at, **rest})
        done.append(tag)
    return done, left


def off_by_one(puzzle):
    """["7D 'words' at N"] leaves whose `at` misses their words by exactly one place."""
    out = []
    for e in puzzle.get("entries") or []:
        ann, clue = e.get("annotation"), (e.get("clue") or {}).get("text")
        if not isinstance(ann, dict) or not isinstance(clue, str):
            continue
        for t in annotation.trees(ann):
            for n in _nodes(t):
                w, at = n.get("words"), n.get("at")
                if isinstance(w, str) and w and isinstance(at, int) and clue[at:at + len(w)] != w \
                        and any(clue[at + d:at + d + len(w)] == w for d in (-1, 1)):
                    out.append(f"{e.get('number')}{e.get('direction', '?')[0].upper()} {w!r} at {at}")
    return out


def main(argv):
    import fetch_puzzle
    import json_merge
    write = "--write" in argv
    root_arg = next((a.split("=", 1)[1] for a in argv if a.startswith("--root=")), None)
    paths = [a for a in argv if not a.startswith("--")]
    if not paths:
        root = Path(root_arg) if root_arg else fetch_puzzle.ROOT / "puzzles"
        paths = (os.path.join(d, f) for d, _, fs in os.walk(root) for f in fs
                 if f.endswith(".json") and not f.endswith("_ann.json"))
    n = files = amb = off = 0
    by_series = {}
    for p in paths:
        path = Path(p)
        try:
            puzzle = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(puzzle, dict) or "entries" not in puzzle:
                continue
            done, left = mend_puzzle(puzzle)
            ob = off_by_one(puzzle)
        except (ValueError, KeyError, AttributeError, TypeError, OSError):
            continue
        series = path.stem.rsplit("-", 1)[0]
        off += len(ob)
        for l in left:
            amb += 1
            print("AMBIGUOUS", path.stem, l)
        if ob:
            print("OFFBYONE", path.stem, "; ".join(ob))
        if not done:
            continue
        files += 1
        n += len(done)
        by_series[series] = by_series.get(series, 0) + len(done)
        print(path.stem, ", ".join(done), "mended" if write else "mendable")
        if write:
            json_merge.save_puzzle(path, puzzle)
            fetch_puzzle.write_shim(path, puzzle)
    print(f"{n} clues in {files} puzzles {'mended' if write else 'mendable'}; by series {by_series}; "
          f"{amb} ambiguous; {off} leaves with `at` off by one")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
