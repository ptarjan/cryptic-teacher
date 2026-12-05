#!/usr/bin/env python3
"""Cut the count a scan's reader left on a filed clue's words (enumeration.left_count).

    python3 tools/mend_left_counts.py [--write] [--report FILE] [PATH ...]

A scanned clue ends at its own count, and the count has its own key. When the reader lost a comma ("(74)" for
"7,4"), misread a digit ("(37)") or lost the count's tail ("(6,2,7,5,2,)", "()"), the bracket parses to no light,
was left on the words, and a reread then replaced clean text with the same text plus the count. The writer cuts it
now (fetch_puzzle.mend_left_counts); this mends the files filed before. Only a puzzle of an OCR channel is read;
no enumeration is invented (a clue with none gets the cut figures only where they fill its light). An annotation
quoting words the cut took is dropped, so the clue is annotated again. With no PATH every puzzle under puzzles/ is read."""
import argparse
import json
import sys
from pathlib import Path

import fetch_puzzle


def mend_file(path, write=False):
    """[light ids mended] of the puzzle file at `path`, rewritten (with its shim) when `write` and any were."""
    path = Path(path)
    puzzle = json.loads(path.read_text(encoding="utf-8"))
    mended = fetch_puzzle.mend_left_counts(puzzle)
    if mended is puzzle:
        return []
    was = {(e["number"], e["direction"]): e for e in puzzle["entries"]}
    lights = [f"{e['number']}-{e['direction']}" for e in mended["entries"] if e is not was[(e["number"], e["direction"])]]
    if write:
        path.write_text(json.dumps(mended, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        fetch_puzzle.write_shim(path, mended)
    return lights


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--report", help="write {puzzle id: [light]} here")
    args = ap.parse_args(argv)
    paths = args.paths or sorted(str(p) for p in (fetch_puzzle.ROOT / "puzzles").rglob("*.json"))
    report = {}
    for p in paths:
        try:
            lights = mend_file(p, args.write)
        except (ValueError, KeyError):
            continue  # not a puzzle file
        if lights:
            report[Path(p).stem] = lights
    if args.report:
        Path(args.report).write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(f"{sum(map(len, report.values()))} clues in {len(report)} puzzles {'mended' if args.write else 'mendable'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
