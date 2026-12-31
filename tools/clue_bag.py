#!/usr/bin/env python3
"""Which tail puzzles one annotate session takes together: a bag.

    ids | python3 tools/clue_bag.py [--due] [--hold | --any-listed | --blog | --field] [--spread SLOTS] RUNS_DIR LEADER [RESUME_DIR]

A run pays ~25-30k tokens before its first clue, and a puzzle missing ten clues
or fewer (a tail) has ~3.4k of work in it: measured per clue, 28.5k alone and
3.5-4k at 21-32 clues in a session, with the same quality. So the burn
(tools/prereset_backfill.sh pool_launch) asks here, with the queue after LEADER
on stdin, for the puzzles to annotate in LEADER's session. Prints the bag's ids,
LEADER first, one per line; LEADER alone when it is not bagged. With --due each
line is "<id> <clues due>", for the burn's log line naming the bag's size.

The shape-rule backfills (Backfill wordplay.<rule>) bag the same way: their
puzzles are hinted with a clue or two on the shape redo list, which is a tail,
and a bag of them pays the session's fixed cost once instead of per clue.
With --any-listed the candidates after the queue are every puzzle on the shape
redo list, whatever its rule: a bag's view lists each puzzle's flagged clues of
every rule anyway, and most rules' queues hold too few clues to fill one (11-03:
26 of the 33 rules left under 30 clues; 50 sessions per rule, 29 across them).

The blog re-check ("Re-check against its blog:", tools/prereset_backfill.sh section 3)
bags the same way with --blog: a puzzle's clues due are the ones tools/blog_compare.py
--due flags for it (the `due` of tools/data/blog_compare.json, 1-3 clues a puzzle: 11-03
measured ~7.3k tokens a clue run alone, one session each). Its session is the same bag as
any other: one view (tools/annotate_bag.py, with the blog's warnings and our hints beside
them), one write, one check; a hint that stands is filed under "_keep".

A field backfill ("Backfill indicators.note", explanation.surface, features, blocks.note,
explanation.definitionFit) bags the same way with --field, the field named in CT_BACKFILL_FIELD: a
puzzle's clues due are the ones annotate_check.field_due finds the validator warning lack it. Those
fields were a session per puzzle (a whole puzzle's worth of clues for most, 1-10 for a few); a
puzzle with more than MAX_DUE clues due is its own bag, through the same view, write and check.

THE HOLD (--hold, the Annotate queue's; held_back): a session is not spent on one or a few
clues while whole puzzles are queued. A tail leader whose bag has under MIN_BAG clues waits
while a queued id after it is no tail; the exit status is then HELD and the ids printed are
the ones that wait. The launcher goes on to the next puzzle and puts them first among the
next tail leader's candidates, so they launch once MIN_BAG clues have gathered, or once
nothing else is queued (prereset_backfill.sh pool_release_tails; a cloud pick leaves them
in the burn's queue). No timer. A hand request (tools/data/burn_requests.json) never waits,
and a stopped conversation is resumed without asking here. The shape, blog and field
pools never hold: --spread sizes their bags.

A bag is LEADER plus the next tails in queue order until the clues they have
due add up to BAG_TARGET (the last one added may pass it; there is no hard
cap: with MAX_DUE 10 a bag runs 30 to 39 clues). MAX_DUE is 10 because, over the
shape redo queue (34,292 clues in 11,680 puzzles), cutoff 5 costs ~172M tokens
with 1,498 puzzles solo, 10 costs ~147M with 191 solo, 15 only ~145M, and at 10
every bag still mixes at least three puzzles. With --spread SLOTS (the burn's
free runs) the target drops to the tails' clues left over SLOTS, never below
MIN_TARGET, so the last of a list fills the width instead of one slot. Whole puzzles only, so a linked group ("see 5") is never split: a puzzle's
due clues are what annotate_check.to_write lists, groups whole.

A puzzle is bagged only when it is partly hinted (or hinted with a few clues on the shape redo list) with at most MAX_DUE clues due,
every clue readable, no cold solve owed (every answer present, or its blank lights
hinted round: prereset_plan.solve_owed; or the blank ones were sent back to be solved
again, which the bag's hints do, each once: apply_solution.reopened_lights), and carries no preamble or
theme clue: a preamble describes a device that runs across the clues (misprints,
extra letters, unclued entries), which a session must see whole. A plain barred
grid or a jumbo has none and may be bagged. Not by setter or series. One a
conversation is already paid for (a sid file in RUNS_DIR, a resume note in
RESUME_DIR) or with nothing due is left to the queue.
"""
import json
import sys
from pathlib import Path

BAG_TARGET = 30
MAX_DUE = 10
MIN_BAG = 15  # --hold: fewer clues than this wait for more tails while whole puzzles are queued
HELD = 3      # main()'s exit status for a bag that waits
TOOLS = Path(__file__).resolve().parent
MIN_TARGET = 6  # --spread never shrinks a bag below this many clues; --hold: enough for one with an answer missing
SCAN = 3000  # queue entries looked at past the leader; tails sit at its head


def due_clues(puzzle):
    """How many clues a run on this puzzle writes, when it is a tail worth
    bagging; None when it is not. Its preamble and theme clue keep it whole."""
    import annotate_check
    from puzzle_io import puzzle_is_solved
    if puzzle.get("preamble") or puzzle.get("themeClue") or puzzle.get("cluesUnplaced"):
        return None
    if not puzzle_is_solved(puzzle):
        # A blank light that no solve will be asked for again (its clue was withheld, then
        # reopened) is hinted round, answer and all, by the same run a bag is. So is one whose
        # answer was sent back: its hint gives the answer (apply_solution.file_reopened).
        import apply_solution
        import prereset_plan
        if prereset_plan.solve_owed(puzzle) and not apply_solution.reopened_lights(puzzle):
            return None
    due = annotate_check.to_write(puzzle, None)
    if not due or len(due) > MAX_DUE:
        return None
    return len(due)


# Re-annotation reasons code fixes without the model (tools/fill_spellings.py,
# tools/prefill_hidden.py): they never make a clue due.
CODE_FIXED = ("spelling.unsaid", "hidden")


def redo_due(pid):
    """How many clues of pid are on the shape re-annotation list
    (tools/shape_queue.py: the per-clue redo, what annotate_check.to_write adds
    for a hinted puzzle), not counting reasons code fixes. Cheap: one cached dict."""
    import shape_queue
    return sum(1 for why in shape_queue.pending().get(pid, {}).values()
               if not str(why).startswith(CODE_FIXED))


def shape_clues(pid):
    """How many clues of pid a shape-rule run would redo: annotate_check.shape_due (none when it
    awaits its preamble, none for a clue with no published text), less the reasons code fixes.
    None when its file will not read."""
    import annotate_check
    import shape_queue
    from fetch_puzzle import resolve_puzzle
    from puzzle_io import read_puzzle_file
    try:
        puzzle = read_puzzle_file(resolve_puzzle(pid))
        flagged = shape_queue.flagged(puzzle)
        return sum(1 for cid in annotate_check.shape_due(puzzle)
                   if not str(flagged.get(cid, "")).startswith(CODE_FIXED))
    except (SystemExit, OSError, ValueError, KeyError):
        return None


def ledger_skipped(only=None):
    """Ids the annotate ledger (tools/failed_inputs.py) holds out on the puzzle as it is now.
    A bag's members come from a queue cut hours or days before (the leader's own stdin) and from
    the shape list, which never read the ledger: a puzzle that failed since, or was never cut
    against it, was bagged again for nothing (11-05: cryptic-22081, unchanged since 10-19, failed
    and was bagged again). It leaves the bag when its record holds, and returns when the puzzle changes.
    `only`: of those ids alone, the rest of the ledger not judged."""
    import failed_inputs
    return set(failed_inputs.skipped(failed_inputs.load(), "annotate", only))


def pickable_ids(rows=None):
    """shape_queue.puzzle_ids() less the puzzles the index marks awaitsPreamble or numeric and those the
    annotate ledger holds out: the shape-rule pickers' list, as the annotate picker
    (prereset_plan.backlog) leaves those out."""
    import shape_queue
    from puzzle_io import takes_no_hints
    if rows is None:
        import prereset_plan
        rows = prereset_plan.index_rows_of(shape_queue.puzzle_ids())
    held = ledger_skipped()
    return {pid for pid in shape_queue.puzzle_ids()
            if pid not in held and not (rows.get(pid) or {}).get("awaitsPreamble")
            and not takes_no_hints(rows.get(pid) or {})}


def row_is_tail(row, redo=True):
    """Whether an index row is a tail by the index alone: 1..MAX_DUE clues due
    (missing an annotation, plus those on the shape redo list), no preamble
    awaited. A blank light does not rule it out: the file says whether a solve
    is owed. The planner puts these at the head of the Annotate
    queue so they are bagged first; the file check in due_clues still decides
    at launch. The planner's tails stage uses the default (redo=True), so
    flagged-clue redo tails go ahead of the nearly-done/small-series stage.
    redo=False counts only the missing ones."""
    if not row:
        return False
    if not 1 <= row.get("unannotated", 0) + (redo_due(row.get("id")) if redo else 0) <= MAX_DUE:
        return False
    from puzzle_io import takes_no_hints
    return not (row.get("clues") or row.get("awaitsPreamble") or takes_no_hints(row))


def row_outdated(row):
    """Whether a queued puzzle's index row calls it finished: nothing missing, nothing on the redo list.
    A finished puzzle is not queued, so its file changed after the index was written (12-21: 8,465
    puzzles marked for a recheck under a burn that indexes only at its start ran one a session, at
    four times the cost a clue). The file decides, as due_clues reads it."""
    from puzzle_io import takes_no_hints
    return bool(row and row.get("annotated")
                and not row.get("awaitsPreamble") and not takes_no_hints(row) and not redo_due(row.get("id")))


def file_due(pid):
    """due_clues of pid's file, None when it will not read."""
    from fetch_puzzle import resolve_puzzle
    from puzzle_io import read_puzzle_file
    try:
        return due_clues(read_puzzle_file(resolve_puzzle(pid)))
    except (SystemExit, OSError, ValueError, KeyError):
        return None


def tail_due(pid, row, runs, resume_dir):
    """due_clues for queued id pid, or None when it is not bagged: not a tail
    on the index, a run already holds it, or its file will not read."""
    if not row_is_tail(row) and not row_outdated(row):
        return None
    if (runs / f"{pid}.sid").exists() or (resume_dir / f"ct-prereset-{pid}.resume").exists():
        return None
    from fetch_puzzle import resolve_puzzle
    from puzzle_io import read_puzzle_file
    try:
        return due_clues(read_puzzle_file(resolve_puzzle(pid)))
    except (SystemExit, OSError, ValueError, KeyError):
        return None


def bag_of(leader, queue, rows, runs, resume_dir, target=BAG_TARGET, due=tail_due, counts=None):
    """[leader, *members]: the leader and the tails after it in `queue` (ids),
    `rows` the index rows by id. Just [leader] unless the leader is a tail
    itself, and when too few others are found. `counts`, a dict, is filled with
    each bagged id's clues due."""
    counts = {} if counts is None else counts
    total = due(leader, rows.get(leader), runs, resume_dir)
    if total is None:
        return [leader]
    counts[leader] = total
    bag, seen = [leader], {leader}
    for pid in queue[:SCAN]:
        if total >= target:
            break
        if pid in seen:
            continue
        seen.add(pid)
        n = due(pid, rows.get(pid), runs, resume_dir)
        if n is not None:
            bag.append(pid)
            counts[pid] = n
            total += n
    return bag


def lacks_answer(pid):
    """Whether puzzle pid has a light sent back to be solved again that a bag may answer."""
    import apply_solution
    from fetch_puzzle import resolve_puzzle
    from puzzle_io import read_puzzle_file
    try:
        return bool(apply_solution.reopened_lights(read_puzzle_file(resolve_puzzle(pid))))
    except (SystemExit, OSError, ValueError, KeyError, TypeError):
        return False


def held_back(bag, counts, queue, rows, asked=frozenset(), blank=None):
    """Whether `bag` (bag_of's, `counts` its clues due) waits for more tails: its leader is a
    tail, it has under MIN_BAG clues, none of it is in `asked` (hand requests), and `queue`
    still holds a puzzle that is no tail by the index. MIN_TARGET clues are enough for a bag with
    a puzzle that lacks an answer (`blank`, lacks_answer): its page shows a hole, not only a missing hint."""
    if bag[0] not in counts or sum(counts[p] for p in bag) >= MIN_BAG or not asked.isdisjoint(bag):
        return False
    if sum(counts[p] for p in bag) >= MIN_TARGET and any(map(blank or lacks_answer, bag)):
        return False
    return any(p not in bag and not (row_is_tail(rows.get(p)) or row_outdated(rows.get(p))) for p in queue)


def rows_now(ids):
    """The index rows of `ids` and of the hand requests, those of files written since the index was built read
    again. The burn builds its index once, as it starts: by that one alone a puzzle solved and hinted since, with one
    answer sent back, has no answers and no hints, so it is no tail and was never bagged (12-24, ftcryptic-353)."""
    import prereset_plan
    return prereset_plan.fresh_rows_of([*ids, *prereset_plan.requested([])])


def asked_for(rows):
    """The hand requests still owed hints (prereset_plan.requested)."""
    import prereset_plan
    return set(prereset_plan.requested(list(rows.values())))


def with_listed(queue, listed, held=()):
    """`queue`, then the ids of `listed` it lacks, in id order (--any-listed), less
    `held`: the puzzles already in a bag in flight. Those left the queue when their
    bag formed, but the list still holds them until their run is committed."""
    seen = set(queue) | set(held)
    return list(queue) + sorted(p for p in listed if p not in seen)


def held_in_bags(runs):
    """Every id the bag files in RUNS_DIR name: the bags in flight."""
    return {line.strip() for b in Path(runs).glob("*.bag") for line in b.read_text().splitlines() if line.strip()}


def est_due(pid, row):
    """The clues a candidate has due by the index and the shape list alone (no
    file read), 0 when it is no tail: what spread_target adds up."""
    if not row_is_tail(row):
        return 0
    return row.get("unannotated", 0) + redo_due(pid)


def spread_target(leader, queue, rows, slots, target=BAG_TARGET, least=MIN_TARGET):
    """The bag target with `slots` free runs to fill: the tails' clues left
    (leader and queue[:SCAN]) shared over the slots, between `least` and `target`.
    A full bag is cheapest per clue, but one bag of the last 30 clues holds one
    slot of 14 while the rest idle; with the week's quota to spend, width wins."""
    if slots <= 1:
        return target
    total = est_due(leader, rows.get(leader)) + sum(est_due(p, rows.get(p)) for p in queue[:SCAN])
    return max(least, min(target, -(-total // slots)))


def blog_due():
    """{puzzle id: [entry id, ...]} the blog re-check has due (blog_compare.py --due's
    puzzles): the clues whose definition, type or blocks disagree with the blog and
    that nobody has filed as kept. Read from the report the phase began with."""
    try:  # not blog_compare.OUT: importing it loads the validator and the corpus code
        held = json.loads((TOOLS.parent / "tools" / "data" / "blog_compare.json").read_text(encoding="utf-8")).get("due") or {}
    except (OSError, ValueError):
        return {}
    return {pid: sorted({row[0] for row in rows}) for pid, rows in held.items()}


def blog_tail_due(pid, row, runs, resume_dir, table=None):
    """The clues a blog re-check run has due on pid, when it is worth bagging: 1..MAX_DUE
    of them and no conversation already holds it. None otherwise (it runs alone). `row`
    is unused (the index knows nothing of the blogs); `table` is blog_due()."""
    n = len((table if table is not None else blog_due()).get(pid) or ())
    if not 1 <= n <= MAX_DUE:
        return None
    if (runs / f"{pid}.sid").exists() or (resume_dir / f"ct-prereset-{pid}.resume").exists():
        return None
    return n


def blog_spread_target(leader, queue, table, slots, target=BAG_TARGET, least=MIN_TARGET):
    """spread_target for the blog re-check: the clues due on the leader and queue[:SCAN]."""
    if slots <= 1:
        return target
    total = sum(len(table.get(p) or ()) for p in [leader, *queue[:SCAN]])
    return max(least, min(target, -(-total // slots)))


def field_clues(pid):
    """How many clues of pid a field backfill run (CT_BACKFILL_FIELD, the pool's field) has
    due, by its file; 0 when it will not read."""
    import annotate_check
    from fetch_puzzle import resolve_puzzle
    from puzzle_io import read_puzzle_file
    try:
        return len(annotate_check.field_due(read_puzzle_file(resolve_puzzle(pid))))
    except (SystemExit, OSError, ValueError, KeyError):
        return 0


def field_tail_due(pid, row, runs, resume_dir):
    """The clues a field backfill run has due on pid, when it is worth bagging (1..MAX_DUE and
    no conversation already holds it); None otherwise. Read from the file: the index knows no field."""
    if (runs / f"{pid}.sid").exists() or (resume_dir / f"ct-prereset-{pid}.resume").exists():
        return None
    n = field_clues(pid)
    return n if 1 <= n <= MAX_DUE else None


def field_spread_target(leader, queue, slots, target=BAG_TARGET, least=MIN_TARGET):
    """spread_target for a field backfill: the clues the field's allowance
    (tools/annotation_backlog.json, the clues a puzzle lacks it on) holds for the leader and queue[:SCAN]."""
    import os
    if slots <= 1:
        return target
    try:
        held = json.loads((TOOLS / "annotation_backlog.json").read_text(encoding="utf-8")).get(os.environ.get("CT_BACKFILL_FIELD", ""), {})
    except (OSError, ValueError):
        return target
    total = sum(min(MAX_DUE, held.get(p, 0)) for p in [leader, *queue[:SCAN]])
    return max(least, min(target, -(-total // slots)))


def tail_ids(ids, rows=None):
    """The ids among `ids` that are tails by the index alone (row_is_tail): one corpus load for
    the lot. The burn's launcher asks this per window of its queue, so a leader that is no tail
    (bag_of would return just [leader]) costs no clue_bag start of its own."""
    import prereset_plan
    rows = prereset_plan.fresh_rows_of(ids) if rows is None else rows
    return [pid for pid in ids if row_is_tail(rows.get(pid))
            or (row_outdated(rows.get(pid)) and file_due(pid) is not None)]


def main(argv):
    if "--tails" in argv:
        wanted = sys.stdin.read().split()
        print("\n".join(tail_ids(wanted)))
        return 0
    with_due = "--due" in argv
    any_listed = "--any-listed" in argv
    slots = 1
    if "--spread" in argv:
        i = argv.index("--spread")
        slots = int(argv[i + 1])
        del argv[i:i + 2]
    blog = "--blog" in argv
    field = "--field" in argv
    hold = "--hold" in argv
    argv = [a for a in argv if a not in ("--due", "--any-listed", "--blog", "--field", "--hold")]
    if len(argv) not in (2, 3):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    held = ledger_skipped()
    queue = [p for p in sys.stdin.read().split() if p not in held]
    if blog:
        table = blog_due()
        resume_dir = Path(argv[2] if len(argv) == 3 else "/tmp")
        counts = {}
        bag = bag_of(argv[1], queue, {}, Path(argv[0]), resume_dir,
                     target=blog_spread_target(argv[1], queue, table, slots), counts=counts,
                     due=lambda pid, row, runs, resume: blog_tail_due(pid, row, runs, resume, table))
        counts.setdefault(argv[1], len(table.get(argv[1]) or ()))  # a leader too big to bag still counts its clues
        print("\n".join(f"{pid} {counts.get(pid, 0)}" if with_due else pid for pid in bag))
        return 0
    if field:
        resume_dir = Path(argv[2] if len(argv) == 3 else "/tmp")
        counts = {}
        bag = bag_of(argv[1], queue, {}, Path(argv[0]), resume_dir,
                     target=field_spread_target(argv[1], queue, slots), counts=counts, due=field_tail_due)
        if not counts.get(argv[1]):
            counts[argv[1]] = field_clues(argv[1])
        print("\n".join(f"{pid} {counts.get(pid, 0)}" if with_due else pid for pid in bag))
        return 0
    import prereset_plan
    if any_listed:
        import shape_queue
        rows = prereset_plan.index_rows_of([argv[1], *queue, *shape_queue.puzzle_ids()])
        queue = with_listed(queue, pickable_ids(rows), held_in_bags(argv[0]))
    else:
        rows = rows_now([argv[1], *queue[:SCAN]])
    resume_dir = Path(argv[2] if len(argv) == 3 else "/tmp")
    counts = {}
    target = spread_target(argv[1], queue, rows, slots)
    bag = bag_of(argv[1], queue, rows, Path(argv[0]), resume_dir, target=target, counts=counts)
    if any_listed and argv[1] not in counts:
        # A leader that is no tail still has a count: 0 here is real (it awaits its preamble, or
        # its listed clues have no text), and the burn drops a bag with none due.
        counts[argv[1]] = shape_clues(argv[1]) or 0
    print("\n".join(f"{pid} {counts.get(pid, 0)}" if with_due else pid for pid in bag))
    return HELD if hold and held_back(bag, counts, queue, rows, asked_for(rows)) else 0


if __name__ == "__main__":
    import puzzle_paths
    import shape_queue
    with shape_queue.steady(), puzzle_paths.listed_once():   # one list for the bag, not a look for changes per puzzle
        status = main(sys.argv[1:])
    sys.exit(status)
