#!/usr/bin/env python3
"""Mark withheld clues to be looked at once more, with new evidence.

    python3 tools/recheck_withheld.py [--write] [--reason TEXT] (--ids-file FILE | ID ...)

An ID is "<puzzle id>#<clue>", the clue as a light's "5a" / "5d" (tools/withheld_scan_list.py's ids) or
"5-across" / "5-down". --ids-file holds one per line (blank lines and "#" comment lines skipped; text after
a tab is ignored, so a list with a reason column works). Each clue must carry an annotationWithheld that
still stands (fetch_puzzle.withheld_stands: no annotation, the note's clue text and answer are the
entry's now) and no `recheck` yet; any other clue is refused and named, and nothing is written for it.
The record gets `recheck` = REASON (default: the page scan is now shown), which makes withheld_stands
False, so the clue is due in the normal burn (annotate_check.unhinted / to_write), and the annotator is
told to open the scan first (annotate_check.recheck_view). A run that withholds it again writes a fresh
record without the key (fetch_puzzle.withheld_note), so a clue is bought once.

Without --write it only reports. An alsoLeads item or an off-grid clue is refused (not a light).
"""
import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

DEFAULT_REASON = "the page scan is now shown"
LIGHT = re.compile(r"^(\d+)(?:-?(a|d|across|down))$", re.IGNORECASE)


def light_id(text):
    """"5a" or "5-across" -> "5-across"; None when it is not a light's id."""
    m = LIGHT.match(text.strip())
    if not m:
        return None
    return f"{int(m[1])}-{'across' if m[2].lower() in ('a', 'across') else 'down'}"


def parse_ids(lines):
    """[(puzzle id, light id or the bad text)] from "<puzzle>#<clue>" lines."""
    out = []
    for line in lines:
        line = line.split("\t")[0].strip()
        if not line or line.startswith("#"):
            continue
        pid, _, clue = line.partition("#")
        out.append((pid.strip(), light_id(clue) or clue.strip()))
    return out


def refusal(entry, puzzle):
    """Why `entry` of `puzzle` cannot be marked, or None. A light with no answer can be only where the planner
    hints round the blanks and does not solve again (prereset_plan.blank_lights_asked_again); its new hint
    then files the answer it proves (apply_solution.file_proven)."""
    import fetch_puzzle as F
    if entry is None:
        return "no such light"
    if entry.get("annotation"):
        return "it has a hint"
    held = entry.get(F.WITHHELD)
    if not isinstance(held, dict):
        return "no withheld note"
    if held.get(F.RECHECK):
        return f"already marked ({held[F.RECHECK]})"
    if not F.withheld_stands(entry):
        return "its withheld note no longer stands (clue or answer changed): it is due already"
    if not entry.get("solution"):
        from prereset_plan import blank_lights_asked_again
        if blank_lights_asked_again(puzzle):
            return "no answer on file (a rechecked blank light would be solved cold)"
    return None


def mark(puzzle, lights, reason):
    """{light id: refusal or None}; the entries of `puzzle` named in `lights` that can be marked are."""
    import fetch_puzzle as F
    by_id = {f"{e['number']}-{e['direction']}": e for e in puzzle.get("entries") or ()}
    out = {}
    for lid in lights:
        why = refusal(by_id.get(lid), puzzle) if light_id(lid) == lid else "not a light's id (an alsoLeads or off-grid clue is not handled)"
        out[lid] = why
        if why is None:
            by_id[lid][F.WITHHELD][F.RECHECK] = reason
    return out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--ids-file")
    ap.add_argument("--reason", default=DEFAULT_REASON)
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args(argv)
    lines = list(args.ids)
    if args.ids_file:
        lines += Path(args.ids_file).read_text(encoding="utf-8").splitlines()
    wanted = parse_ids(lines)
    if not wanted or not args.reason.strip():
        print("recheck_withheld: no ids, or an empty reason", file=sys.stderr)
        return 2
    import fetch_puzzle as F
    import json_merge
    import puzzle_paths
    by_puzzle = defaultdict(list)
    for pid, lid in wanted:
        by_puzzle[pid].append(lid)
    marked, refused = 0, []
    for pid, lights in sorted(by_puzzle.items()):
        path = puzzle_paths.find(pid)
        if path is None:
            refused += [f"{pid}#{lid}: puzzle not held" for lid in lights]
            continue
        puzzle = F.read_puzzle_file(path)
        result = mark(puzzle, lights, args.reason.strip())
        refused += [f"{pid}#{lid}: {why}" for lid, why in result.items() if why]
        done = sum(1 for why in result.values() if why is None)
        if done and args.write:
            json_merge.save_puzzle(path, puzzle)
            F.write_shim(path, puzzle)
        marked += done
    for line in refused:
        print(f"refused {line}", file=sys.stderr)
    print(f"{marked} clue(s) {'marked' if args.write else 'markable'} for a recheck, {len(refused)} refused")
    return 1 if refused else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
