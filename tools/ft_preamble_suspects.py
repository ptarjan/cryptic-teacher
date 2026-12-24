#!/usr/bin/env python3
"""List FT cryptics filed with no preamble that probably printed one.

Run by hand, as an audit after a batch of FT scans is filed; nothing schedules it.

    python3 tools/ft_preamble_suspects.py [--series ftcryptic] > suspects.txt

A themed FT puzzle whose instruction was lost at filing cannot be annotated: the
annotator withdraws it only after a burn has been spent (tools/await_preamble.py).
The cheap signal, read per file with no annotation or answer needed: a clue opens
with "*" (STAR_LEAD: the printed asterisk that the missing instruction explains) and
the file holds no preamble, themeClue or awaitsPreamble. It misses a theme with no
asterisks (7426, 6922, 7325); those need the page read.

Reads every file of the series (about 12,000 for ftcryptic): run it in CI or on the
desktop, not through the local corpus guard. Prints "<id>\\t<signal>" lines.
"""
import argparse
import json
import sys

import puzzle_paths

HELD = puzzle_paths.ROOT / "puzzles"


def suspects(series):
    for path in sorted((HELD / series).rglob(f"{series}-*.json")):
        try:
            puzzle = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if puzzle.get("preamble") or puzzle.get("themeClue") or puzzle.get("awaitsPreamble"):
            continue
        starred = [e for e in puzzle.get("entries", [])
                   if str((e.get("clue") or {}).get("text") or "").startswith("*")]
        if starred:
            yield puzzle["id"], f"star x{len(starred)}"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--series", default="ftcryptic")
    args = ap.parse_args(argv)
    n = 0
    for pid, why in suspects(args.series):
        print(f"{pid}\t{why}")
        n += 1
    print(f"{n} suspects", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
