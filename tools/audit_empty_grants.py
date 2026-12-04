#!/usr/bin/env python3
"""Print, read only, each puzzle whose stored preambleGrants is [] but whose preamble has a sentence saying
the wordplay or its indications lead to a mutilated, altered or entered form (azed-2488's wording).

    python3 tools/audit_empty_grants.py

A loose, one-off audit (the daily-units `audit-grants` unit, run by name only): it writes nothing and stores no
rule. Each hit prints `id<TAB>sentence` for a person to read against the preamble."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "puzzles"
EMPTY = '"preambleGrants": []'
FORM = re.compile(r"mutilat|truncat|abbreviat|shortened|altered|amended|modified|\bentered\b|as (?:they )?appear|"
                  r"as (?:they are )?entered|in the diagram|in the grid|before entry", re.I)
LEADS = re.compile(r"wordplay|subsidiary|indication|anagram|clue|cryptic|refer", re.I)


def main():
    hits = scanned = 0
    for path in sorted(ROOT.glob("*/*/*.json")):
        text = path.read_text(encoding="utf-8")
        if EMPTY not in text:
            continue
        try:
            puzzle = json.loads(text)
        except ValueError:
            continue
        preamble = puzzle.get("preamble") or ""
        if puzzle.get("preambleGrants") != [] or not preamble:
            continue
        scanned += 1
        for sentence in re.split(r"(?<=[.;:!?])\s+", preamble):
            if FORM.search(sentence) and LEADS.search(sentence):
                print(f"{puzzle.get('id') or path.stem}\t{sentence.strip()}")
                hits += 1
    print(f"{scanned} puzzles with a preamble and empty grants; {hits} matching sentences", file=sys.stderr)


if __name__ == "__main__":
    main()
