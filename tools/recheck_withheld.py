#!/usr/bin/env python3
"""Mark withheld clues to be looked at once more, with new evidence.

    python3 tools/recheck_withheld.py [--write] [--reason TEXT] (--ids-file FILE | ID ...)

An ID is "<puzzle id>#<clue>", the clue as a light's "5a" / "5d" (tools/withheld_scan_list.py's ids) or
"5-across" / "5-down", or an off-grid clue's own id ("12-offgrid", its place in `offGrid`). --ids-file holds one per line (blank lines and "#" comment lines skipped; text after
a tab is ignored, so a list with a reason column works). Each clue must carry an annotationWithheld that
still stands (puzzle_io.withheld_stands: no annotation, the note's clue text and answer are the
entry's now) and no `recheck` yet; any other clue is refused and named, and nothing is written for it.
The record gets `recheck` = REASON (default: the page scan is now shown), which makes withheld_stands
False, so the clue is due in the normal burn (annotate_check.unhinted / to_write), and the annotator is
told to open the scan first (annotate_check.recheck_view). A run that withholds it again writes a fresh
record without the key (puzzle_io.withheld_note), so a clue is bought once.

Without --write it only reports. An alsoLeads item is refused.

    python3 tools/recheck_withheld.py --pointers [--write] ID ...

takes puzzle ids, and marks in each the clues that only point at the preamble and were withheld for having no clue
(validate_annotations.withheld_pointers), with the reason puzzle_io.RECHECK_POINTER.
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
    hints round the blanks and does not solve again (puzzle_io.blank_lights_asked_again); its new hint
    then files the answer it proves (apply_solution.file_proven)."""
    import puzzle_io
    if entry is None:
        return "no such light"
    if entry.get("annotation"):
        return "it has a hint"
    held = entry.get(puzzle_io.WITHHELD)
    if not isinstance(held, dict):
        return "no withheld note"
    if held.get(puzzle_io.RECHECK):
        return f"already marked ({held[puzzle_io.RECHECK]})"
    if not puzzle_io.withheld_stands(entry):
        return "its withheld note no longer stands (clue or answer changed): it is due already"
    if not entry.get("solution"):
        if puzzle_io.blank_lights_asked_again(puzzle):
            return "no answer on file (a rechecked blank light would be solved cold)"
    return None


def mark(puzzle, lights, reason):
    """{light id: refusal or None}; the entries of `puzzle` named in `lights` that can be marked are."""
    import puzzle_io
    import groups
    by_id = {**{f"{e['number']}-{e['direction']}": e for e in puzzle.get("entries") or ()}, **dict(groups.line_clues(puzzle))}
    # an answer split over lines was withheld against the whole of it
    by_id.update({cid: groups.line_entry(puzzle, cid) for cid, item in groups.line_clues(puzzle) if item.get("group")})
    out = {}
    for lid in lights:
        why = (refusal(by_id.get(lid), puzzle) if lid in by_id or light_id(lid) == lid
               else "not a light or an off-grid clue (an alsoLeads clue is not handled)")
        out[lid] = why
        if why is None:
            by_id[lid][puzzle_io.WITHHELD][puzzle_io.RECHECK] = reason
    return out


def pointers(pids):
    """(the reason, the "<puzzle>#<light>" ids) of the lights of `pids` withheld for being only a pointer at the preamble."""
    import puzzle_io
    import puzzle_paths
    import validate_annotations
    out = []
    for pid in pids:
        puzzle = puzzle_io.read_puzzle_file(puzzle_paths.find(pid))
        notes = {cid: e[puzzle_io.WITHHELD]["why"] for cid, e in puzzle_io.clues_by_id(puzzle) if puzzle_io.withheld_stands(e)}
        out += [f"{pid}#{cid}" for cid in validate_annotations.withheld_pointers(puzzle, notes)]
    return puzzle_io.RECHECK_POINTER, out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--ids-file")
    ap.add_argument("--reason", default=DEFAULT_REASON)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--pointers", action="store_true")
    args = ap.parse_args(argv)
    if args.pointers:
        args.reason, args.ids = pointers(args.ids)
    lines = list(args.ids)
    if args.ids_file:
        lines += Path(args.ids_file).read_text(encoding="utf-8").splitlines()
    wanted = parse_ids(lines)
    if not wanted or not args.reason.strip():
        print("recheck_withheld: no ids, or an empty reason", file=sys.stderr)
        return 2
    import puzzle_io
    import shims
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
        puzzle = puzzle_io.read_puzzle_file(path)
        result = mark(puzzle, lights, args.reason.strip())
        refused += [f"{pid}#{lid}: {why}" for lid, why in result.items() if why]
        done = sum(1 for why in result.values() if why is None)
        if done and args.write:
            json_merge.save_puzzle(path, puzzle)
            shims.write_shim(path, puzzle)
        marked += done
    for line in refused:
        print(f"refused {line}", file=sys.stderr)
    print(f"{marked} clue(s) {'marked' if args.write else 'markable'} for a recheck, {len(refused)} refused")
    return 1 if refused else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
