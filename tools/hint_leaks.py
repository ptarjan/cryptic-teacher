#!/usr/bin/env python3
"""Find a piece's note that hands over a different, later piece.

One hint buys one unit: an indicator, the definition, the type, one piece, one
grid letter, the Solution. The Indicator step prints no model prose (the app
builds it from each indicator's operation, `for`), so an indicator's own note,
which names the word it acts on, is shown only with the step-by-step, after the
pieces are out. The Pieces step reveals a piece by design, so its note may say
what that piece is and means; it must not spell the letters of a LATER piece.

  python3 tools/hint_leaks.py                  # the corpus: counts and examples
  python3 tools/hint_leaks.py --sample 2000    # a random sample of puzzles
  python3 tools/hint_leaks.py cryptic-30098    # these puzzles
"""
import random
import re
import sys
from collections import Counter

from find_answer_leaks import letters

_TOKEN = re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)*")

# Words a note may say without handing a piece over.
GENERIC = set("""
about above after again against all also and any are around back been before behind being below beside between
both but can clue clues could does down each else end ends even every few first for from get gets give gives
given had has have her here him his how into its just keep last less letter letters like make makes many may more
most much must near next not now off once one only onto other out outer over own part parts piece pieces put
read said same say says see set shows some such take takes taken than that the their them then there these they
this those through thus too under until upon use used very was way well were what when where which while who
whole will with within without word words would you your start opening close middle centre inside outside front
head tail top bottom second third means mean meaning tells tell
""".split())

SHAPES = {"piece letters": "the letters of a later piece"}

REDO = ("Rewrite each of those notes in the same edit: a piece's note says what its own clue "
        "words mean and where its letters come from, and never spells another piece. "
        "\"a cat is a puss\" belongs on the cat piece; \"a cat is a puss, then add the tea\" "
        "does not.")


def _tokens(text):
    return [re.sub(r"['’]s?$", "", m.group().lower()) for m in _TOKEN.finditer(str(text or ""))]


def block_leaks(ann):
    """[(clue fragment, shape, what it names, note)]: a block's note that spells,
    as a whole word, the letters of a block after it (three letters or more, more
    than that piece's own clue words, not a letter run inside its own)."""
    blocks = [b for b in ann.get("blocks") or [] if isinstance(b, dict)]
    answer = letters(ann.get("answer"))
    found = []
    for i, b in enumerate(blocks):
        note = b.get("note")
        if not isinstance(note, str) or not note.strip():
            continue
        own = letters(b.get("gives"))
        own_words = set(_tokens(b.get("clueFragment"))) | set(_tokens(b.get("gives")))
        toks = set(_tokens(note))
        for later in blocks[i + 1:]:
            g = letters(later.get("gives"))
            if (len(g) < 3 or g == answer or g == own or g in own_words or g in GENERIC
                    or g in own or own in g or g == letters(later.get("clueFragment"))):
                continue
            if g in toks:
                found.append((b.get("clueFragment") or "", "piece letters", g.upper(), note))
                break
    return found


def leaks_in(ann):
    """[{step, shape, at, names, note}] for one viewed annotation."""
    return [{"step": "Pieces", "shape": shape, "at": at, "names": names, "note": note}
            for at, shape, names, note in block_leaks(ann)]


def main(argv):
    from puzzle_paths import puzzle_files, resolve_puzzle
    from puzzle_io import read_puzzle_view
    args = list(argv)
    sample = None
    if "--sample" in args:
        at = args.index("--sample")
        sample = int(args[at + 1])
        del args[at:at + 2]
    paths = [resolve_puzzle(a) for a in args] if args else list(puzzle_files())
    if sample:
        random.Random(1).shuffle(paths)
        paths = paths[:sample]
    counts, examples, notes = Counter(), {}, 0
    for p in paths:
        try:
            view = read_puzzle_view(p)
        except (OSError, ValueError, KeyError):
            continue
        for e in view.get("entries", []):
            ann = e.get("annotation")
            if not isinstance(ann, dict):
                continue
            notes += sum(1 for b in ann.get("blocks") or [] if isinstance(b, dict) and b.get("note"))
            for lk in leaks_in(ann):
                counts[lk["shape"]] += 1
                examples.setdefault(lk["shape"], []).append(f"{p.stem} {ann.get('answer')} [{lk['at']}] "
                                                            f"names {lk['names']!r}: {lk['note']}")
    print(f"{len(paths)} puzzles, {notes} piece notes read")
    for shape, n in counts.items():
        print(f"\n{shape}: {n} ({100 * n / max(1, notes):.2f}%)")
        for line in random.Random(2).sample(examples[shape], min(10, n)):
            print("  " + line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
