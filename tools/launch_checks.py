#!/usr/bin/env python3
"""The read-only checks the burn makes before it pays for a run, for a window of ids in one python process.

pool_launch used to start one python per check per launch (the puzzle's path, the nightly's lock, the
clue-list plausibility, the clue/answer fit, the grid's symmetry, the Quick-clue test: ~6 starts a launch,
serial in the shell that also commits). It asks once per window of the queue now; the answers are kept in the
shell (pool_checks_of) and the recording of a refusal stays there.

    ids | tools/launch_checks.py

prints, for each id, one line "ID<TAB>path<TAB>PATH" (PATH is the puzzle's file under puzzles/, else its
clues-only file under clues_only/, which only the implausible check reads; empty when it has neither)
and one line "ID<TAB>KIND<TAB>WHY" for every check that refuses it, KIND one of:
  nightly      the nightly's unit for it is running (WHY empty)
  held         the hold list keeps it from everything (solutions_wanted.full_held; WHY the day that ends)
  implausible  no grid can hold its clue list (clues_only.not_solvable_why): a solve is not paid for
  misfiled     its clues belong to another puzzle than its answers (clue_answer_fit.misfiled)
  gridcut      a scan-read grid that is not half-turn symmetric (grid_halfturn.held)
  quickset     a Gale Telegraph page's Quick clue list filed as the cryptic's (quick_set_held.held)
and, WHY empty, for what else the launch asks of it off the same rows:
  cold         no cold solve of it is started now (prereset_plan.cold_held_many)
  tail         a few clues of it are due, so it may share a session (clue_bag.tail_ids)
  done         no run has anything to write on it (annotate_check.nothing_due_id): hinted, or takes no hints
WHY is what the single-id tools print (tools/clues_only.py implausible, clue_answer_fit.py check,
grid_halfturn.py check, quick_set_held.py check), so the burn's log and the ledgers' reasons stay as they were.
A check of the first list that fails to run refuses nothing, as the single-id call that exits non-zero with no output
did. Exit status 0; the caller falls back to the single-id tools when this does not run to its end.
"""
import json
import sys
from pathlib import Path


def lines_for(pids):
    """(id, kind, why) for each id, in the order pool_launch asks. Each series' folders are listed once for
    the whole window (puzzle_paths.listed_once): the misfiled check looks up 24 neighbours of every id."""
    import puzzle_paths
    with puzzle_paths.listed_once():
        yield from _lines_for(pids)


def burn_lines(pids):
    """All that main() prints. In one process: each question in one of its own loaded the same rows and modules again,
    minutes each on a busy machine, and a launch needs every answer."""
    import annotate_check
    import clue_bag
    import prereset_plan
    import puzzle_paths
    import shape_queue
    with shape_queue.steady(), puzzle_paths.listed_once():
        rows = prereset_plan.fresh_rows_of(pids)
        for pid in clue_bag.tail_ids(pids, rows):
            yield pid, "tail", ""
        for pid in prereset_plan.cold_held_many(pids, prereset_plan.cold_rows(pids, rows)):
            yield pid, "cold", ""
        for pid in pids:
            if annotate_check.nothing_due_id(pid):
                yield pid, "done", ""
        yield from _lines_for(pids)


def _lines_for(pids):
    import clue_answer_fit
    import clues_only
    import grid_halfturn
    import puzzle_paths
    import puzzle_write
    import solutions_wanted
    import quick_set_held
    import unit_queue
    daily = unit_queue.Ledger("daily")
    reviewed = clue_answer_fit.reviewed_ok()
    held = solutions_wanted.full_held()
    for pid in pids:
        filed = puzzle_paths.find(pid)
        # A puzzle held as its clues alone (clues_only/) is the burn's cold solve: its file is the
        # clues-only record when puzzles/ has none, as tools/puzzle_paths.py's own command answers.
        path = filed or clues_only.find(pid) or ""
        yield pid, "path", str(path)
        if pid in held:
            yield pid, "held", held[pid].isoformat()
        try:
            if daily.running(f"annotate:{pid}"):
                yield pid, "nightly", ""
        except Exception:
            pass
        try:
            record = clues_only.read(pid)
            why = clues_only.not_solvable_why(record, puzzle_write.dry_index()) if record else None
            if why:
                yield pid, "implausible", f"{pid}: {why}"
        except Exception:
            pass
        if not filed:
            continue   # no filed puzzle: a clues-only record has no entries for the checks below to read
        try:
            puzzle = json.loads(Path(filed).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for kind, ask in (
                ("misfiled", lambda: None if pid in reviewed else clue_answer_fit.misfiled(
                    puzzle, clue_answer_fit.neighbour_loader(puzzle.get("id") or pid))),
                ("gridcut", lambda: grid_halfturn.held(puzzle)),
                ("quickset", lambda: quick_set_held.held(puzzle))):
            try:
                why = ask()
            except Exception:
                continue
            if why:
                yield pid, kind, f"clue_answer_fit.py: {pid}: {why}" if kind == "misfiled" else why


def main():
    pids = list(dict.fromkeys(sys.stdin.read().split()))
    for pid, kind, why in list(burn_lines(pids)):
        print(f"{pid}\t{kind}\t{' '.join(str(why).split())}")
    return 0


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    sys.exit(main())
