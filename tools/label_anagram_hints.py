#!/usr/bin/env python3
"""Write the hint of a withheld clue that is nothing but fodder and its label ("Attunes (anag.)" = TETANUS).

    python3 tools/label_anagram_hints.py [--write] [--skip-file FILE] ID ...

Old papers printed bare anagrams with no definition. Such a clue proves itself (style_profile.labelled_anagram: less
the closing label its letters are the answer's, every one), so its whole hint is an anagram of the printed fodder with
the label for indicator and `wordplayOnly`, and no model is asked for it. A clue is written only when its paper and
year allow the flag (docs/STYLE_PROFILES.md 4.3), it carries an annotationWithheld that still stands, and the puzzle
has hints. --skip-file names clues to leave, one "<puzzle>#<clue>" a line (text after a tab is ignored): an &lit is
filed as one by the hint writer (tools/recheck_withheld.py marks it), never here. The finished puzzle is validated: a clue
an error names stays withheld, and a puzzle broken in any other way is left as it was and named.

Without --write it only prints each clue, its fodder and its answer.
"""
import argparse
import copy
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import json_merge
import provenance
import puzzle_io
import puzzle_paths
import recheck_withheld
import shims
import style_profile
import validate_annotations
from groups import entry_id


def hint(entry):
    """The annotation of a clue style_profile.labelled_anagram proves, None for any other."""
    got = style_profile.labelled_anagram(entry)
    if got is None:
        return None
    fodder, at, label, label_at = got
    note = (f"{label} is short for anagram" if label.lower().startswith("anag") and "ram" not in label.lower()
            else f"{label} is the paper's own label") + ", telling us to rearrange the letters before it"
    return {"wordplayOnly": True,
            "wordplay": {"op": "anagram", "indicators": [{"text": label, "at": label_at, "note": note}],
                         "parts": [{"words": fodder, "at": at}]},
            "features": {"aptDefinition": False}}


def due(puzzle, skip=()):
    """The entries of `puzzle` this tool may write."""
    if not provenance.has_hints(puzzle):
        return []
    style = style_profile.of(puzzle)
    return [e for e in puzzle["entries"]
            if not e.get("annotation") and not e.get("group") and puzzle_io.withheld_recorded(e)
            and f"{puzzle['id']}#{entry_id(e)}" not in skip
            and style_profile.labelled_anagram(e) and style.allows_flag("wordplayOnly", e)]


def errors_of(puzzle):
    """Every ERROR the finished file gets: the validator's own and the per-field ratchet's (a missing `surface` or
    `spelling` is only a warning until backlog_errors counts it)."""
    _, errors, warnings = validate_annotations.validate_puzzle(puzzle, corpus=True)[:3]
    return errors + validate_annotations.backlog_errors(puzzle["id"], warnings, style=style_profile.of(puzzle))


def fill(puzzle, skip=()):
    """(the ids written, None), or ([], why) with `puzzle` as it was when the validator finds an error the file did not have.
    A clue the check wants a field for that code cannot write (AESOP'S FABLES needs its `spelling`) is left withheld, for
    the hint writer."""
    entries = due(puzzle, skip)
    if not entries:
        return [], None
    had = set(errors_of(puzzle))
    before = copy.deepcopy(entries)
    for e in entries:
        del e[puzzle_io.WITHHELD]
        e["annotation"] = hint(e)
    new = [m for m in errors_of(puzzle) if m not in had]
    if new:
        for e, was in zip(entries, before):
            e.clear()
            e.update(was)
        named = {t for m in new for t in re.findall(r"\b\d+[AD]\b", m.split(": ")[0])}
        faulty = {f"{puzzle['id']}#{entry_id(e)}" for e in entries
                  if f"{e['number']}{e['direction'][0].upper()}" in named}
        return fill(puzzle, set(skip) | faulty) if faulty else ([], "; ".join(new))
    return [entry_id(e) for e in entries], None


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="+")
    ap.add_argument("--skip-file")
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args(argv)
    lines = Path(args.skip_file).read_text(encoding="utf-8").splitlines() if args.skip_file else []
    skip = {f"{pid}#{cid}" for pid, cid in recheck_withheld.parse_ids(lines)}
    count, broken = 0, 0
    for pid in args.ids:
        path = puzzle_paths.find(pid)
        if path is None:
            print(f"refused {pid}: puzzle not held", file=sys.stderr)
            broken += 1
            continue
        puzzle = puzzle_io.read_puzzle_file(path)
        written, why = fill(puzzle, skip)
        if why:
            print(f"refused {pid}: {why}", file=sys.stderr)
            broken += 1
        for e in puzzle["entries"]:
            if entry_id(e) in written:
                print(f"{pid}#{entry_id(e)}\t{e['clue']['text']}\t{e['solution']}")
        if written and args.write:
            json_merge.save_puzzle(path, puzzle)
            shims.write_shim(path, puzzle)
        count += len(written)
    print(f"{count} hint(s) {'written' if args.write else 'to write'}, {broken} puzzle(s) refused", file=sys.stderr)
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
