#!/usr/bin/env python3
"""Cut the label words a scan left at the head of linked leaders' clues (label_words.cut).

    python3 tools/mend_label_words.py [--write] [PATH ...]
"""
import json
import sys
from pathlib import Path

import fetch_puzzle
import label_words


def main(argv):
    write = "--write" in argv
    paths = [a for a in argv if not a.startswith("--")] or sorted(str(p) for p in (fetch_puzzle.ROOT / "puzzles").rglob("*.json"))
    n = files = 0
    left = []
    for p in paths:
        path = Path(p)
        try:
            puzzle = json.loads(path.read_text(encoding="utf-8"))
            new = label_words.mended(puzzle)
        except (ValueError, KeyError, AttributeError):
            continue
        for a, b in zip(puzzle.get("entries") or [], new.get("entries") or []):
            if a == b and isinstance(a.get("clue"), dict) and label_words.cut(a["clue"].get("text")) is not None:
                left.append(f"{path.stem} {a['number']}-{a['direction']}: {a['clue']['text']!r} "
                            f"(group {a.get('group')}, {(puzzle.get('source') or {}).get('retrievedFrom')})")
        if new is puzzle:
            continue
        files += 1
        for a, b in zip(puzzle["entries"], new["entries"]):
            if a != b:
                n += 1
                print(f"{path.stem} {a['number']}-{a['direction']}: {a['clue']['text']!r} -> {b['clue']['text']!r}"
                      f"{' (hint)' if a.get('annotation') else ''}")
        if write:
            path.write_text(json.dumps(new, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            fetch_puzzle.write_shim(path, new)
    for line in left:
        print("LEFT", line)
    print(f"{len(left)} clues open with a label that is not mended (no group, not a leader, or not an OCR channel)")
    print(f"{n} clues in {files} puzzles {'mended' if write else 'mendable'}")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
