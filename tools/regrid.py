#!/usr/bin/env python3
"""Try the answers of refused solves in a grid again, with no model call.

    python3 tools/regrid.py [ID...]             # each refused puzzle: fits, or why not
    python3 tools/regrid.py --release [ID...]   # and let the ones that fit go on

A cold solve of a clues-only puzzle whose answers no one grid held is refused, and
its answers are kept (.failed_fills/<id>.json, tools/puzzle_worker.sh). The answers
can be right and the search too weak: 35 of 68 refused book solves crossed in one
grid once the search was given room (12-24). So new search code, or a new grid on
file (tools/known_grids.py), is tried on the answers already paid for, a puzzle whose
answers are kept with no row to say why included, and
tools/failed_inputs.py due() buys no second solve on a code change alone.

--release clears the ledger row of each puzzle whose answers fit and marks its fill
for reuse, so its next run starts from that fill. A row under --hold is reported and
left. Every check of tools/apply_solution.py still runs on the fill.
"""
import argparse
import json
import subprocess
import sys

import clues_only
import failed_inputs
import kept_fill

KEPT = kept_fill.folder()


def refused(data):
    """The ids whose answers are kept and whose recorded solve was refused because no one grid held them, or that are
    still held as clues with no solve recorded: a row can be cleared and its answers left (46 books, 12-26)."""
    return sorted(pid for pid in {*data["solve"], *(path.stem for path in clues_only.files())}
                  if (pid not in data["solve"] or failed_inputs.GRID_REFUSED.search(data["solve"][pid].get("reason") or ""))
                  and (KEPT / f"{pid}.json").is_file())


def judge(pid):
    """None when the kept answers of `pid` now make its puzzle, else why not."""
    from apply_solution import promote_clues_only
    record = clues_only.read(pid)
    if record is None:
        return "no longer held as its clues alone"
    fill = json.loads((KEPT / f"{pid}.json").read_text(encoding="utf-8"))
    _, _, problems = promote_clues_only(record, fill)
    return problems[0] if problems else None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--release", action="store_true", help="clear the row of each puzzle that fits and reuse its answers")
    args = ap.parse_args()
    data = failed_inputs.load()
    for pid in args.ids or refused(data):
        why = judge(pid)
        held = data["solve"].get(pid, {}).get("hold")
        print(f"{pid}: {why or 'fits'}{' (held)' if held and not why else ''}", flush=True)
        if args.release and not why and not held:
            # A mark already there keeps the clues its fill answered.
            marked = KEPT / f"{pid}.reuse"
            if not marked.is_file() or not marked.read_text(encoding="utf-8").strip():
                kept_fill.mark(pid)
            if pid in data["solve"]:
                subprocess.run([sys.executable, failed_inputs.__file__, "clear", "solve", pid], check=True)
    return 0


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    sys.exit(main())
