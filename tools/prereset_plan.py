#!/usr/bin/env python3
"""In what order the pre-reset backfill takes the queue, and the planner's command. How many runs at once
(the meters, the resets, the machine) is tools/burn_pace.py: its names resolve here too, but one set or
patched here does not reach its code.

The queue is backlog(): every un-annotated puzzle, those without all their
answers included (the burn solves them cold, then annotates them), every hinted
one owed a second solve of a blank light (hinted_retries), and every
puzzle held as its clues alone (tools/clues_only.py), whose solve derives its
grid in tools/apply_solution.py as the nightly's does. Those rank by the same
rules as an index row: clues_only_rows() gives them one. Its order
is head_of_queue()'s: the puzzles a lockout cut off first, the hand requests,
then the redo puzzles (redo_first: hinted, with a live row on the shape
re-annotation list; owner 12-04: "Can you prioritize them?", which wins over
the 10-20 recent-first rule where they conflict),
then the newest answered puzzles of the PRIORITY_SERIES (priority_ids: the
series that bring the site's search traffic, each with its own window of newest
puzzles; the nightly's picker reads the same list),
then the series to finish off (finish_off_series: under FINISH_OFF unhinted
puzzles left, fewest left first; owner 10-22: "Can we finish off series who has
less than 200 unhinted puzzles first?"),
then the recent tier (recent_first: never annotated puzzles dated within a year
of today, newest first; owner 10-20: "puzzles newer than a year should go
first"), then the partly hinted ones (some clues hinted, some not; fewest clues missing
first; owner 10-15: "Partly hinted puzzles should be first"), then the nearly-done and small series' puzzles (small_series: those at least
NEARLY_DONE hinted whatever their size, then those under SMALL_SERIES known,
then filed; each tier fewest left to hint first, so a set completes soonest),
then the puzzles /showcase/ would pick
once annotated (showcase.wanted), then
each series' first puzzle (series.is_first_issue), then each series'
OLDEST_PER_SERIES oldest puzzles, oldest first, then the puzzles with a notable
tag (tools/puzzle_tags.py), then the indicator cover (tools/indicator_cover.py),
then the rest round-robin across the series, newest first inside each one.
Answered first (owner 10-21: "Should we do the ones with solutions first"): one
stable partition of all those pins, after the lockout cut-offs and hand
requests, which stay at the very front. The puzzles with every answer keep
their order; the cold solves and clues-only ones (cold solves fail about 86%)
leave the head and go behind the whole queue. The round-robin rest gets the
same partition: the final queue is the lockout cut-offs and hand requests, then
every answered puzzle (pins, the indicator cover, then the round-robin rest),
then every cold or clues-only one (the formerly pinned in pin order, then the
rest in round-robin order). The cover never reorders that tail.

    tools/prereset_plan.py [--may-pause] --width [CURRENT]  # runs to keep in flight here, and those the quota allows anywhere (widths)
    tools/prereset_plan.py --why  # the cap that set the last width, in words
    tools/prereset_plan.py --deadline EPOCH  # it as "Wed 04:00"
    tools/prereset_plan.py --backlog "ANNOTATE_BLOCKED" "SOLVE_BLOCKED"  # the queue
    tools/prereset_plan.py --unsolved ID      # exit 0 when ID lacks any answer
    ids | tools/prereset_plan.py --cold-held-many   # those of the ids the burn starts no cold solve of now (cold_hold)
    tools/prereset_plan.py --media-held ID    # exit 0 when ID's filing needs the media disk's blog posts and it is missing
    ids | tools/prereset_plan.py --cover-first "PINNED"   # the queue, cover first
    tools/prereset_plan.py --replan PREFIX "PINNED"   # the burn's re-plan, by the files PREFIX.* (replan)
    tools/prereset_plan.py --nightly-pick annotate MAX BLOCKED KEYED  # the nightly's queue (nightly_annotate)
    tools/prereset_plan.py --nightly-pick solve MAX BLOCKED  # the nightly's cold solves (nightly_solve)
    tools/prereset_plan.py --rush [MINUTES]   # burn flat out until the weekly meter hits 100% or its reset (MINUTES is optional, unused)
    tools/prereset_plan.py --weekly           # pace the weekly meter, a window per manual reset (the default)
    tools/prereset_plan.py --refresh-spend    # read what the transcripts gained, which --width starts and goes by
    tools/prereset_plan.py --refresh-bridge-mean [HOME]  # measure the bridge over 7 days into HOME/.prereset.bridge_mean
    tools/prereset_plan.py --resets           # the manual resets free before the natural one, the plan, and his nights
    tools/prereset_plan.py --resets-left N    # the owner's own count of manual resets left (his word beats the log)
    tools/prereset_plan.py --natural-only [UNTIL_EPOCH]  # plan no manual resets until then (default: the natural reset)
"""
import datetime as dt
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import NamedTuple

import burn_pace
import gitio
import json_merge
import mem_gate
import provenance
import series

REPO = burn_pace.REPO


def __getattr__(name):
    """burn_pace's names, for the files that ask the planner for them."""
    return getattr(burn_pace, name)


# Tags too common to jump the queue on. A plain pangram is about one puzzle in
# thirty and "barred" is every Mephisto: promoting either would have the burn do
# little else. Every other tag is rare, and its puzzles are the ones a
# solver goes looking for.
COMMON_TAGS = {"pangram", "barred"}
INDEX = REPO / "puzzles" / "index.json"


_INDEXES = {}


def read_index(index_path=INDEX):
    """The index at index_path, read once a process; {} when there is none."""
    key = str(index_path)
    if key not in _INDEXES:
        try:
            _INDEXES[key] = json.loads(Path(index_path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _INDEXES[key] = {}
    return _INDEXES[key]


def index_rows(index_path=INDEX):
    index = read_index(index_path)
    return index.get("puzzles", []) + index.get("unlisted", [])


def index_rows_of(ids, index_path=None):
    """{id: its index row} for `ids` alone, the rest of the index unread (index_store)."""
    import index_store
    return index_store.rows_of(INDEX if index_path is None else index_path, ids)


def tagged_puzzles(index_path=INDEX):
    """{id: its tags outside COMMON_TAGS} from the index, which the burn
    rebuilds as it starts, so a puzzle tagged since is promoted on the next run.
    Empty when there is no index to read."""
    return notable_tags(index_rows(index_path))


def notable_tags(rows):
    """tagged_puzzles() of the index `rows` in hand."""
    out = {}
    for row in rows:
        notable = [t for t in row.get("tags", ()) if t not in COMMON_TAGS]
        if notable:
            out[row["id"]] = notable
    return out


def showcase_wanted(index_path=INDEX):
    """The unannotated puzzles /showcase/ would pick (tools/showcase.py), which
    shows only annotated ones: a reader opens a pick to solve it with hints.
    Empty when there is no index to read."""
    index = read_index(index_path)
    if not index:
        return set()
    import showcase
    return set(showcase.wanted(showcase.corpus_facts(index)))


def first_issues(queue, pinned):
    """pinned, then the queue's series-first puzzles in queue order: a
    series' No 1 is a special puzzle."""
    taken = set(pinned)
    return pinned + [pid for pid in queue if series.is_first_issue(pid) and pid not in taken]


def promote(queue, pinned, tagged):
    """pinned, then the queue's tagged puzzles in queue order: the new pinned."""
    taken = set(pinned)
    return pinned + [pid for pid in queue if pid in tagged and pid not in taken]


# How many of each series' oldest puzzles go ahead of the rest of the queue.
# Old puzzles are
# interesting; a few per series reach every paper's oldest without the burn
# doing little else.
OLDEST_PER_SERIES = 10


def oldest_ids(rows, n=OLDEST_PER_SERIES):
    """The ids of each series' n oldest puzzles the burn can take among the whole index's `rows`, oldest first."""
    from puzzle_io import cold_solvable
    lanes = {}
    for r in rows:
        day = series.puzzle_day(r)
        if day and (r.get("annotated") or r.get("hasSolutions") or cold_solvable(r)):
            lanes.setdefault(r["series"], []).append((day, r["id"]))
    return [pid for _, pid in sorted(x for lane in lanes.values() for x in sorted(lane)[:n])]


def oldest_per_series(queue, pinned, rows, n=OLDEST_PER_SERIES, oldest=None):
    """pinned, then the queued ones among each series' n oldest puzzles the
    burn can take (rows annotated, answered or cold-solvable, dated by
    series.puzzle_day), oldest first. The n are picked from the whole index,
    annotated rows included, so annotating them does not pull the next oldest
    up: a set picked from the queue alone slides, and walks every series
    oldest-first. `oldest`: oldest_ids(rows), when the rows in hand are not the whole index's."""
    oldest = oldest_ids(rows, n) if oldest is None else oldest
    queued = set(queue)
    taken = set(pinned)
    return pinned + [pid for pid in oldest if pid in queued and pid not in taken]


# Series order within a round, so a window cut short by a lockout has spent
# itself on the papers people search for most. This ranks SERIES, never
# puzzles: every entry in a round is already its own lane's newest gap. A series
# missing from this list still runs; it just goes at the back of each cycle.
BY_DEMAND = ["everyman", "indysunday", "quiptic", "cryptic", "independent"]
# Lanes run after every other lane is empty, not in the round-robin. Canberra's
# 1967-85 puzzles are London Times reprints whose originals Gale is filing (a
# match renames the reprint to times-N), so solving the reprint first buys the
# puzzle twice. Its 1986-95 Guardian reprints go last with it (owner 10-11).
# A Listener costs many times any other puzzle to solve, so every other paper goes before it (owner 12-30).
LAST = ["canberra", "listener"]


#: What row_hold says of a puzzle, where another tool tells these apart (pile_reasons.kinds_left).
QUIZ = "a quotation quiz, which takes no hints"
NUMERICAL = "numerical, parked"
NO_PREAMBLE = "awaits its preamble (puzzle_integrity.awaits_preamble)"
TOO_FEW_CLUES = "too few of its clues are held to solve it (puzzle_io.cold_solvable)"


def row_hold(row):
    """Why the index row alone keeps an unhinted puzzle out of the queue, None when it does not. backlog() leaves
    out exactly these, and print_backlog names them with this reason."""
    from puzzle_io import cold_solvable, quotation_quiz, takes_no_hints
    if not series.is_cryptic(row["series"]):
        return "not a cryptic series"
    if quotation_quiz(row):
        return QUIZ
    if takes_no_hints(row):
        return NUMERICAL
    if row.get("awaitsPreamble"):
        return NO_PREAMBLE
    if row.get("hasSolutions") or row.get("modelPartial") or cold_solvable(row):
        return None
    if row.get("writeupKeyed"):
        return ("keyed by a blog's write-up with a light still blank, which no model fills (provenance.writeup_keyed): "
                "compare the post and its comments, the reader may be right and the post wrong")
    return TOO_FEW_CLUES


def rejudged(rows, read=None):
    """`rows`, each unhinted one that row_hold keeps out read again off its file by the code as it is now. The index
    is built once, at the burn's start, and fresh_rows reads only files written since, so a hold ended by a change of
    CODE went on for the whole run (12-25: times-15043 and times-22214, "see instructions" in a sentence no longer a
    pointer to a preamble, waited on). They are under a hundred, off the row cache. `read(ids)`: {id: row}."""
    held = [r["id"] for r in rows if not r["annotated"] and row_hold(r)]
    if not held:
        return rows
    now = (read or rows_now)(held)
    return [now.get(r["id"], r) for r in rows]


def rows_now(ids):
    """{id: the index row of its file} for the `ids` with a file in the index's own tree."""
    import puzzle_paths
    with puzzle_paths.listed_once():
        files = [puzzle_paths.find_listed(i) for i in ids]
    tree = Path(INDEX).resolve().parent
    return {r["id"]: r for r in read_rows([f for f in files if f and tree in Path(f).resolve().parents])}


def hinted_unsolved(row):
    """Whether this index row is hinted whole but lacks an answer a solve may give, whoever left it blank: a model's
    solve, a blog's key, or an answer taken off since. Not one whose blank lights' clues we do not hold (`unsourced`)."""
    return bool(row.get("annotated") and not row.get("hasSolutions") and not row.get("unsourced") and not row_hold(row))


def retry_row(row):
    """Whether a solve of this index row is a second one: the puzzle is hinted whole, or in part round the light a
    model's solve left blank."""
    return bool(row.get("modelPartial") and row.get("unannotated")) or hinted_unsolved(row)


def hinted_retries(rows, read=None):
    """The ids of `rows` that are hinted whole but for an answer (hinted_unsolved), and whose file says a solve may be
    asked for that light (blank_lights_asked_again). The index calls such a puzzle annotated, so nothing else queues it.
    The solve ledger is the caller's to ask."""
    read = read or read_listed
    asked = {r["id"]: read(r["id"]) for r in rows if hinted_unsolved(r)}
    return {pid for pid, puzzle in asked.items() if puzzle and blank_lights_asked_again(puzzle)}


def backlog(rows, annotate_blocked=(), solve_blocked=(), only=(), index=None, known=frozenset(), copies=None, read=None, judged=None):
    """The burn's queue: every un-annotated row, round-robin across the series,
    newest first inside each one.

    Then the second solves (retry_row): a hinted puzzle with a light left blank, one hinted
    whole included (hinted_retries, which reads its file with `read`), unless the solve ledger holds it out.

    A row without all its answers is in it too, when a model can read enough
    of its clues to solve it cold (puzzle_io.cold_solvable) and that solve
    has not failed on these inputs: the burn solves it, then annotates it. The
    clues are the only thing a puzzle must come with; its answers are derived.
    A row that awaits its preamble (puzzle_integrity.awaits_preamble) is left
    out: its "see preamble" clue cannot be explained without one.
    A row the solve or annotate ledger (tools/failed_inputs.py) holds out is
    left out: selection is by date, so a puzzle that fails is otherwise the
    newest gap again at every checkpoint, bought from scratch each time.

    Newest first, and nothing else, inside a lane. Recency is the only property
    of a puzzle that predicts whether anyone will look for it: 79% of the site's
    search impressions land on the two most recent publication months. Measured
    demand must NOT be a key: impressions accumulate with age, so sorting by it
    walks the queue backwards. Not by number either: each paper numbers from its
    own 1, so a number sort is a series sort in disguise.

    Round-robin, not one flat date sort, because a flat sort runs the whole of
    the deepest paper's recent archive before the shallowest paper's newest gap.
    This way every series' newest gap is reached within the pool's first round.

    A book puzzle holds a `year` rather than a `date`, and a cyclops puzzle not
    yet dated off its neighbours holds neither, so puzzle_day() makes the key a
    day; undated sorts last inside its lane and never raises. only, when given,
    narrows the queue to those series keys. With the clue `index`, a row to be
    solved cold whose clues are a held puzzle's is left out (without_copies),
    but one of `known` (queued_already()), judged when it was queued. A dict
    passed as `copies` is given {id left out as a copy: the puzzle it copies}. With `judged` (burn_facts.Judged) no
    puzzle file is opened: a runner has read them."""
    annotate_blocked, solve_blocked, only = set(annotate_blocked), set(solve_blocked), set(only)
    blocked = annotate_blocked | solve_blocked
    again = ({p["id"] for p in rows if p["id"] not in blocked and p["id"] not in known and hinted_unsolved(p)
              and judged.says(p["id"], "again")} if judged is not None
             else hinted_retries([p for p in rows if p["id"] not in blocked and p["id"] not in known], read))
    todo = [p for p in rows
            if (not p["annotated"] or p["id"] in again) and p["id"] not in annotate_blocked and not row_hold(p)
            and (p.get("hasSolutions") or p.get("modelPartial") or p["id"] not in solve_blocked)
            and (not only or p["series"] in only)]
    import puzzle_paths
    with puzzle_paths.listed_once():   # it reads each cold solve's file: one listing a series, not one an id
        todo = without_copies(todo, rows, index, known=known, copies=copies, judged=judged)
    todo = without_reprint_twins(todo, copies)
    second = [p for p in todo if retry_row(p) and p["id"] not in solve_blocked]
    ids = {p["id"] for p in second}
    return (round_robin([p for p in todo if p["id"] not in ids]) + round_robin(second)
            + reannotate_tier(rows, annotate_blocked, only, {p["id"] for p in todo}))


def queued_now(rows, held_out=None, held=None):
    """backlog() off the index `rows` as they stand, for a caller that needs the
    queue's depth and not the run's plan (tools/extend_archive.py): the clues-only
    puzzles and the two failure ledgers as print_backlog takes them, without the
    holds that wait on a re-read or cost a pass over the corpus (scan requests,
    copies, clue_cutoff), so it can read a little deeper than the plan.
    held_out ({"annotate": ids, "solve": ids}) and held (clues-only rows) are for
    the tests."""
    if held_out is None:
        import failed_inputs
        held_out = failed_inputs.skipped_all(failed_inputs.load())
    if held is None:
        held = clues_only_rows({r["id"] for r in rows})
    return backlog(rows + held, held_out["annotate"], held_out["solve"],
                   os.environ.get("CT_SERIES", "").split())


def without_copies(todo, rows, index=None, read=None, known=frozenset(), copies=None, judged=None):
    """`todo` less the puzzles of puzzles/ whose cold solve would be paid for and
    then refused: they have no answers and their clues are a held puzzle's
    (clues_only.copy_of, as clues_only_rows leaves out a clues-only record).
    book-19039 (26 of 32 clues are book-23195's) was solved cold, then refused
    at filing as a near-duplicate. The file stays, and where one of the two is a
    book it takes the other's answers (tools/carry_reprint_answers.py --unsolved,
    the nightly's solutions unit), which queues it as an answered puzzle.
    A match counts as the original when it holds answers or hints (or is not an
    index row), or is itself a cold solve in `todo` that sorts first (a newspaper id before a book's, which
    puzzle_write.unsolved_book_yields lets give way; then the smaller id): of two
    unsolved copies one is solved, the other then refused as the copy. A match
    that is unsolved and not queued (blocked, unreadable) holds no original.
    No `index`, no check, nor of an id in `known`. `read(id)` is the puzzle of an id, None where it has
    no file (a clues-only row, already judged by clues_only_rows). `judged`: a runner has looked them up (burn_facts.copies)."""
    if judged is not None:
        cold, kept = {p["id"] for p in todo if not p.get("hasSolutions") and not p.get("modelPartial")}, []
        for p in todo:
            pid = p["id"]
            of = judged.copy_of(pid, lambda other, pid=pid: other in cold and copy_rank(other) < copy_rank(pid)) \
                if pid in cold and pid not in known else None
            if of is None:
                kept.append(p)
            elif copies is not None:
                copies[pid] = of
        return kept
    if index is None:
        return todo
    import clues_only
    read = read or read_listed
    by_id = {r["id"]: r for r in rows}
    cold = {p["id"] for p in todo if not p.get("hasSolutions") and not p.get("modelPartial")}
    kept = []
    for p in todo:
        pid = p["id"]
        puzzle = read(pid) if pid in cold and pid not in known else None
        if puzzle is None:
            kept.append(p)
            continue

        def original(other, pid=pid):
            row = by_id.get(other)
            if row is None or row.get("hasSolutions") or row.get("annotated") or row.get("modelPartial"):
                return True
            return other in cold and copy_rank(other) < copy_rank(pid)
        copy = clues_only.copy_of(puzzle, index, original)
        if not copy:
            kept.append(p)
        elif copies is not None:
            copies[pid] = copy[0]
    return kept


def copy_rank(pid):
    """Which of two unsolved copies of one puzzle is solved: the smaller rank,
    a newspaper id before a book's, then the smaller id."""
    return (pid.startswith("book-"), pid)


def without_reprint_twins(todo, copies=None):
    """`todo` less each cold-solve row whose known reprint partner (clue_index.REPRINTS)
    is a cold solve in `todo` that ranks first (copy_rank): of a pair both unsolved
    only one is solved, and tools/carry_reprint_answers.py gives the other its
    answers when that one is filed (puzzle_worker.sh worker_carry), so the
    newspaper's copy is solved and the book's takes them. A row whose partner is
    not queued stays."""
    import clue_index
    cold = {p["id"] for p in todo if not p.get("hasSolutions") and not p.get("modelPartial")}
    partners = {}
    for pair in clue_index.REPRINTS:
        a, b = sorted(pair)
        partners.setdefault(a, set()).add(b)
        partners.setdefault(b, set()).add(a)
    kept = []
    for p in todo:
        pid = p["id"]
        first = min((o for o in partners.get(pid, ()) if o in cold), key=copy_rank, default=None)
        if pid not in cold or first is None or copy_rank(first) > copy_rank(pid):
            kept.append(p)
        elif copies is not None:
            copies[pid] = first
    return kept


def left_out(rows, queued, reasons):
    """{reason: [each unhinted puzzle of `rows` it keeps out of `queued`, with its own detail]}: every one, under the
    first of `reasons` that has it, [(reason, ids or {id: detail})] in order; row_hold's own reasons come first. One no
    reason has is under UNNAMED, a filter that does not say what it drops: until 12-25 eleven puzzles sat out so."""
    out = {}
    for r in rows:
        pid = r["id"]
        if r["annotated"] or pid in queued:
            continue
        why, detail = row_hold(r), None
        if why is None:
            why, got = next(((name, ids) for name, ids in reasons if pid in ids), (UNNAMED, ()))
            detail = got[pid] if isinstance(got, dict) else None
        out.setdefault(why, []).append(f"{pid} ({detail})" if detail else pid)
    return out


UNNAMED = "NO REASON NAMED (a filter of prereset_plan.backlog that left_out is not told of)"


def print_left_out(held):
    """left_out()'s lines, each with all its ids, on stderr (the burn's log)."""
    lines = [f"  left out, {why} ({len(ids)}): {' '.join(sorted(ids))}"
             for why, ids in sorted(held.items(), key=lambda kv: (-len(kv[1]), kv[0]))]
    print("\n".join(lines), file=sys.stderr)


def read_listed(pid):
    """The puzzle file of `pid` read, None when it is not held or not readable."""
    from puzzle_io import read_puzzle_file
    from puzzle_paths import find_listed
    path = find_listed(pid)
    try:
        return read_puzzle_file(path) if path else None
    except (OSError, SystemExit):
        return None


def reannotate_tier(rows, annotate_blocked=(), only=(), taken=()):
    """The LAST tier of the queue: the hinted puzzles holding a clue on the shape
    re-annotation list (tools/shape_queue.py), round-robin like the rest. They
    already show a hint, so every un-hinted puzzle and every partly hinted one
    goes ahead of them; newest_first keeps them behind, whatever order they
    come in. One that is no cryptic (`style`) is on the list for a clue it owes like any other, and is hinted like
    any other: round_robin puts it last."""
    import shape_queue
    from puzzle_io import takes_no_hints
    ids = shape_queue.puzzle_ids()
    return round_robin([p for p in rows if p["id"] in ids and p["annotated"] and p["id"] not in taken
                        and p["id"] not in annotate_blocked
                        and not p.get("awaitsPreamble") and not takes_no_hints(p)
                        and series.is_cryptic(p["series"])
                        and (not only or p["series"] in only)])


def misread_lights(puzzle):
    """The entry ids of `puzzle` whose held text is still in doubt: it looks cut short, or a neighbour's words are run into
    it. One a source_clue_wrong row corrects is not: the row is its printed reading, though the re-read asked with it stays
    open for as long as nobody reads that page (12-29: ten redos had waited on one since 12-04)."""
    import clue_cutoff
    return {*clue_cutoff.suspects(puzzle), *clue_cutoff.spliced_lights(puzzle)}


#: More clues in doubt than this and the puzzle waits whole for its re-read: a page read wrong, not a clue.
DOUBTS_MOST = 3


def doubt_holds(why):
    """Whether clue_cutoff.gate's finding on an answered puzzle keeps the whole puzzle waiting: no re-read can mend it
    ("*"), or more than DOUBTS_MOST clues are in doubt. One or two are not: the run withholds a clue it cannot
    annotate (annotate_prompt.md) and hints the rest, and a withheld clue is due again by itself once its text
    changes. Until 12-10 one was enough: 1,250 answered puzzles waited since 12-01, most for a sound clue
    ("e.g.", "Mr", "au revoir", a speck read as a closing dash)."""
    return "*" in why or len(why) > DOUBTS_MOST


def clue_doubts(requests, rows):
    """The unhinted puzzles with every answer whose open re-reads are all about a clue's text: hinted now
    (doubt_holds), not once the scan is read again."""
    other = {r["id"] for r in requests if not set(r["why"]) <= {"printedClue", "clueCutShort"}}
    asked = {r["id"] for r in requests} - other
    return {r["id"] for r in rows if r["id"] in asked and r.get("hasSolutions") and not r["annotated"]}


def queued_already():
    """The ids of $CT_PLAN_QUEUED (a file, one a line): what the burn's queue holds or runs already (a re-plan
    has them in a file of its own, replan). A re-plan's backlog only adds to that queue, so what it would say of these is thrown away, and the
    stages that open each puzzle's file leave them out: ~9,700 of them, minutes of a loaded machine
    (12-23). Empty at a burn's start, when all are judged."""
    path = os.environ.get("CT_PLAN_QUEUED")
    return frozenset(Path(path).read_text(encoding="utf-8").split()) if path else frozenset()


def stands_apart(puzzle, lights=misread_lights):
    """Whether `puzzle` is hinted in part, or owes a redo, and no clue it owes (nor a light linked to one) is in doubt."""
    import annotate_check
    due = annotate_check.to_write(puzzle, None)
    if not due:     # None: the run takes the whole puzzle
        return False
    import groups
    linked = {groups.entry_id(e): e.get("group") or () for e in puzzle["entries"]}
    linked.update({cid: item.get("group") or () for cid, _, _, item in groups.also_clues(puzzle["entries"])})
    return not {x for d in due for x in (d, *linked.get(d, ()))} & lights(puzzle)


def cut_holds(why, answered, apart):
    """Whether clue_cutoff.gate's finding `why` keeps a puzzle out of the queue. One that owes only clues not in doubt
    (`apart`: stands_apart) waits for no other clue, only when no re-read can mend it; an answered one, or a cold solve
    let go, waits on doubt_holds; any other on one clue."""
    import clue_cutoff
    if apart:
        return "*" in why and not clue_cutoff.is_splice(why["*"])
    return doubt_holds(why) if answered else True


def owes_apart(pid, lights=misread_lights, judged=None):
    """stands_apart of the puzzle `pid`, off its file or as a runner found it; False of one that does not read."""
    import puzzle_paths
    if judged is not None:
        return judged.says(pid, "apart")
    try:
        return stands_apart(json.loads(puzzle_paths.find_listed(pid).read_text(encoding="utf-8")), lights)
    except (AttributeError, KeyError, TypeError, OSError, ValueError, SystemExit):
        return False


def redo_apart(requests, rows, lights=misread_lights, known=frozenset(), judged=None):
    """The redo and partly hinted puzzles that need not wait for a re-read of their scan: a redo writes only the clues
    it owes, so it waits when one of those (or a light linked to it) is in doubt, not when another
    clue of the puzzle is. A re-read asked for any other reason (`requests`) may be about any clue,
    and holds its puzzle. 12-05: 16 of the 39 hints due a redo waited on a clue that was not theirs.

    Of the requested puzzles only those `rows` (fresh_rows) has a clue to hint in are read: backlog() takes a fully
    hinted puzzle off the redo list alone (reannotate_tier), whose puzzles are all read here, so no answer about
    another one changes the queue. Reading every one asked for was ~25,000 files that cannot be queued, minutes
    of a re-plan on a busy disk (12-23: each re-plan ran out its limit). Nor is one of `known` (queued_already()).
    `judged` (burn_facts.Judged): a runner has read them all, and none is opened."""
    import puzzle_paths
    import shape_queue
    held = {r["id"] for r in requests if not set(r["why"]) <= {"printedClue", "clueCutShort"}}
    out = set()
    # A partly hinted puzzle owes only its blank clues too (12-09: independent-2682 12A, whose hint a
    # reread of the answer dropped, sat blank behind a re-read of another clue): so a request's puzzle
    # is looked at as well. One with no hint at all is "None: the run takes the whole puzzle" below.
    owing = {r["id"] for r in rows if not r["annotated"]}
    with puzzle_paths.listed_once():   # each series listed once, not its year folders stat'd again an id
        for pid in (shape_queue.puzzle_ids() | ({r["id"] for r in requests} & owing)) - held - known:
            if owes_apart(pid, lights, judged):
                out.add(pid)
    return out


def round_robin(rows):
    """rows round-robin across their series, BY_DEMAND's first, newest first
    inside each series; undated last in its lane; LAST's lanes after all of it,
    and after those the puzzles that are not cryptics (`style`,
    tools/puzzle_style.py), newest first: the ladder has least to teach there."""
    from datetime import date
    straight = sorted((p for p in rows if p.get("style")),
                      key=lambda p: series.puzzle_day(p) or date.min, reverse=True)
    lanes = {}
    for p in rows:
        if p.get("style"):
            continue
        lanes.setdefault(p["series"], []).append(p)
    for lane in lanes.values():
        lane.sort(key=lambda p: series.puzzle_day(p) or date.min, reverse=True)
    cycle = sorted((s for s in lanes if s not in LAST),
                   key=lambda s: (BY_DEMAND.index(s) if s in BY_DEMAND else len(BY_DEMAND), s))
    return [lanes[s][i]
            for i in range(max((len(lanes[s]) for s in cycle), default=0))
            for s in cycle if i < len(lanes[s])] + [p for s in LAST for p in lanes.get(s, [])] + straight


def held_dir():
    """The clues_only/ of the tree INDEX belongs to: the queue reads one corpus."""
    return INDEX.parent.parent / "clues_only"


def _held_row(record):
    """The queue row for a held record a builder can promote, else None."""
    import clues_only
    if not clues_only.cold_solvable(record):
        return None
    row = {"id": record["id"], "series": record["series"],
           "annotated": False, "hasSolutions": False}
    row.update({k: record[k] for k in ("year", "date") if k in record})
    return row


def held_rows_cached(root, cache_path=None):
    """[row] for every promotable clues-only file under root (as _held_row),
    each file read only when its stat (mtime_ns, size) differs from the last
    call's, kept in ~/.cache: the queue re-read every held file (json parse
    of each, a few thousand) at every re-plan."""
    import clues_only
    key = hashlib.sha256(str(root).encode()).hexdigest()[:12]
    cache_path = Path(cache_path or Path.home() / ".cache" / f"ct-held-rows-{key}.json")
    # What builder() judges by: a change to clues_only.py (or its tree) re-reads all.
    code = [os.stat(clues_only.__file__).st_mtime_ns, os.stat(clues_only.__file__).st_size]
    try:
        saved = json.loads(cache_path.read_text(encoding="utf-8"))
        saved = saved["files"] if saved["code"] == code else {}
    except (OSError, ValueError, KeyError, TypeError):
        saved = {}
    kept, rows = {}, []
    for path in clues_only.files(root):
        try:
            st = path.stat()
        except FileNotFoundError:
            continue  # filed or removed since the listing
        hit = saved.get(str(path))
        if hit and hit[0] == st.st_mtime_ns and hit[1] == st.st_size:
            row = hit[2]
        else:
            record = clues_only.read_path(path)
            if record is None:
                continue
            row = _held_row(record)
        kept[str(path)] = [st.st_mtime_ns, st.st_size, row]
        if row:
            rows.append(row)
    if kept != saved:
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            json_merge.write_atomic(cache_path, json.dumps({"code": code, "files": kept}), sync=False)
        except OSError:
            pass
    return rows


def clues_only_rows(filed=(), cache_path=None, index=None):
    """An index-shaped row for each puzzle held as its clues alone that a
    builder can promote and a model may solve cold (clues_only.cold_solvable): unannotated, no answers, every
    clue readable, dated by its `year` or `date`. The index lists puzzles/
    alone, so without these the queue never sees them. An id in `filed` (the
    rows already read from puzzles/) is skipped: its puzzle file is the row,
    and a second row would queue it twice. Files are read through
    held_rows_cached(), so only those changed since the last call are parsed.
    With the clue `index` (puzzle_write.clue_index(), which the real queues
    pass), a puzzle whose clues are a held puzzle's is left out (clues_only.copy_of):
    its solve would be paid for and then refused at filing as a copy (book-11052
    and times-23059). It is judged here, not in the row cache: a puzzle filed
    since makes a copy of one that was not. The record stays in clues_only/.
    A row whose record is gone by then (filed or removed since the listing) is left out."""
    filed = set(filed)
    rows = [r for r in held_rows_cached(held_dir(), cache_path) if r["id"] not in filed]
    if index is None:
        return rows
    import clues_only
    stats = {r["id"]: _file_stat(clues_only.path_for(r["id"], held_dir())) for r in rows}
    copies = copies_on_record(stats, index)
    held = [(r, record) for r in rows if r["id"] not in copies and (record := clues_only.read(r["id"], held_dir()))]
    copies |= held_copies([record for _, record in held], index, stats=stats)
    return [r for r, _ in held if r["id"] not in copies]


def _file_stat(path):
    try:
        st = os.stat(path)
    except OSError:
        return None
    return [st.st_mtime_ns, st.st_size]


def _copies_kept(path):
    """(the file held_copies keeps what it finds in, the code it is good for, {id: what is kept})."""
    import clue_index
    import clues_only
    key = hashlib.sha256(str(held_dir()).encode()).hexdigest()[:12]
    path = Path(path or Path.home() / ".cache" / f"ct-held-copies-{key}.json")
    code = hashlib.sha1(b"".join(Path(m.__file__).read_bytes() for m in (clue_index, clues_only))).hexdigest()
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
        return path, code, saved["copies"] if saved["code"] == code else {}
    except (OSError, ValueError, KeyError, TypeError):
        return path, code, {}


def copies_on_record(stats, index, path=None):
    """The ids of `stats` ({id: _file_stat of its record}) that held_copies found to be copies, neither side changed
    since: the record is not opened. Opening all 1,100 was most of a minute on a busy disk, twice a plan."""
    content = getattr(index, "content", None)
    if content is None:
        return set()
    saved = _copies_kept(path)[2]
    return {pid for pid, stat in stats.items()
            if stat and (was := saved.get(pid)) and was[3:] == [stat] and was[2] and content(was[1]) == was[2]}


def held_copies(records, index, path=None, stats=None):
    """The ids of the clues-only `records` whose clues are a held puzzle's (clues_only.copy_of). A copy found is kept
    in ~/.cache with the content of both sides, and stands without a lookup while neither has changed: about 1,000 of
    the 1,100 records are copies, each one's clues ~30 random reads of the clue store, and a plan asks three times
    over. A record that is no copy is looked up every time, as a puzzle filed since may be its original. `stats`: the
    _file_stat of each record asked about, those copies_on_record answered for included, whose entries are kept."""
    import clues_only
    content, stats = getattr(index, "content", None), stats or {}
    if content is None:   # an index in memory: no reads to save
        return {r["id"] for r in records if clues_only.copy_of(r, index)}
    path, code, saved = _copies_kept(path)
    judged = {r["id"] for r in records}
    out, kept = set(), {pid: was for pid, was in saved.items() if pid in stats and pid not in judged}
    for record in records:
        pid = record["id"]
        sha = hashlib.sha1(json.dumps(record, sort_keys=True).encode()).hexdigest()
        was = saved.get(pid)
        if not (was and was[0] == sha and was[2] and content(was[1]) == was[2]):
            hit = clues_only.copy_of(record, index)
            was = hit and [sha, hit[0], content(hit[0])]
        if was:
            out.add(pid)
            kept[pid] = [*was[:3], stats.get(pid)]
    if kept != saved:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            json_merge.write_atomic(path, json.dumps({"code": code, "copies": kept}), sync=False)
        except OSError:
            pass   # the next plan looks them up again
    return out


def clues_only_rows_of(ids):
    """clues_only_rows() of `ids`, none of which puzzles/ holds: each one's own record is read, and the clue store is
    asked only when one of them is a clues-only puzzle, by its lookups alone (dry_index): the whole index lists the
    corpus and holds a row of each file, for the few queued ids the runner's facts lack."""
    import clues_only
    out = []
    for pid in ids:
        record = clues_only.read(pid, held_dir())
        row = record and _held_row(record)
        if row:
            from puzzle_write import dry_index
            if not clues_only.copy_of(record, dry_index()):
                out.append(row)
    return out


PUZZLE_NAME = re.compile(r"-[0-9].*\.json\Z")


def corpus_mtimes(tree):
    """(stem, path, mtime) for every puzzle file one year folder under each
    series folder of tree: the files puzzle_paths.puzzle_files() globs
    (*/*/*-[0-9]*.json), in one os.scandir walk. The re-plan stats all ~56k
    of them every hour; through pathlib's glob and a Path per file that was
    ~50 of its ~100 CPU seconds, and at nice 19 on a loaded host the whole
    re-plan ran past POOL_PLAN_SECS and was killed every hour (10-15: 610s,
    659s, 1110s), so the queue was never re-read."""
    out = []

    def dirs(path):
        try:
            with os.scandir(path) as it:
                return [e.path for e in it if e.is_dir()]
        except OSError:
            return []

    for year in (y for s in dirs(tree) for y in dirs(s)):
        try:
            with os.scandir(year) as it:
                for e in it:
                    if PUZZLE_NAME.search(e.name):
                        try:
                            out.append((e.name[:-5], e.path, e.stat().st_mtime))
                        except OSError:
                            continue
        except OSError:
            continue
    return sorted(out, key=lambda t: t[1])


FULL_WALK_SECS = int(os.environ.get("CT_PLAN_FULL_WALK_SECS", 6 * 3600))


def _git(tree, *args):
    """Stdout of git run in tree, or None when it fails."""
    import subprocess
    try:
        out = subprocess.run(["git", "-C", str(tree), *args], capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout if out.returncode == 0 else None


def plan_state_path(index_path):
    import hashlib
    import tempfile
    key = hashlib.sha1(str(Path(index_path).resolve()).encode()).hexdigest()[:12]
    return Path(tempfile.gettempdir()) / f"ct-plan-rows-{key}.json"


def changed_since(tree, old_head, gone=None):
    """Puzzle files git says changed between old_head and HEAD, as paths; None
    when git cannot say. The burn commits every puzzle it touches, and a sync
    brings the others' in as commits, so this is the incremental feed for
    fresh_rows: no walk of the corpus. A list passed as gone is filled with the
    ids of puzzle files deleted or renamed away (db3444b2d4 times-18148 ->
    times-18149) that no file in the tree carries any more."""
    def names(*flags):
        out = _git(tree, "diff", "--name-only", "--no-renames", *flags, "-z", "--relative",
                   f"{old_head}..HEAD", "--", ".")
        if out is None:
            return None
        return [n for n in out.decode("utf-8", "replace").split("\0") if PUZZLE_NAME.search(n)]
    changed = names()
    if changed is None:
        return None
    kept = [Path(tree) / n for n in changed if (Path(tree) / n).exists()]
    if gone is not None:
        for n in names("--diff-filter=D") or []:
            if not (Path(tree) / n).exists():
                gone.append(Path(n).stem)
        alive = {f.stem for f in kept}
        gone[:] = [i for i in gone if i not in alive]
    return kept


class PlanState(NamedTuple):
    """The last whole pass's rows (plan_state), brought up to HEAD by git alone."""
    rows: dict         # {id: row} of the files it found newer than the index
    stale: list        # the files changed since it, to be read again
    gone: set          # ids whose file was deleted or renamed away
    new_gone: bool     # whether any of `gone` went since it
    walked_at: float   # when the corpus was last walked


def plan_state(path, built, tree):
    """The PlanState saved at `path` for the index written at `built`, None when none stands: another index, a walk
    over FULL_WALK_SECS old, or a commit git cannot compare with."""
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
        if saved["built"] != built or time.time() - saved["walked_at"] >= FULL_WALK_SECS:
            return None
        dropped = []
        stale = changed_since(tree, saved["head"], dropped)
        if stale is None:
            return None
        left = [p for p in map(Path, saved.get("unread", ())) if p.exists()]   # what a pass out of time did not reach
        return PlanState(saved["rows"], list(dict.fromkeys([*stale, *left])), set(saved.get("dropped", ())) | set(dropped),
                         bool(dropped), saved["walked_at"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


CHUNK = 2000  # puzzles per cached_map call, to bound its memory


def read_rows(files):
    """The index row of each puzzle file, off the row cache. In chunks: a stale index (every file newer than it) is
    the whole corpus, and one cached_map over it held every blob and row at once."""
    if not files:
        return []
    import index_build
    import row_cache
    out = []
    for i in range(0, len(files), CHUNK):
        out += row_cache.cached_map("fetch_puzzle", index_build.index_row, files[i:i + CHUNK],
                                    roots={"index_row_deps"}, deps=index_build.index_row_deps)
    return out


#: Files read between two looks at the deadline by a pass that keeps what it has read (rows_in_time). A pass over more
#: than CHUNK files goes by CHUNK: a part this small looks each of its files up by itself (row_cache.FEW).
READ_PART = 100


class FactsCame(BaseException):
    """The runner's file is at hand: this reading of the puzzles at home is of no more use. No step's own handler
    of failures takes it for one."""


#: Called between parts of a long reading; read_changed sets it to what raises FactsCame.
_give_way = lambda: None


def facts_came(every=60):
    """A check raising FactsCame once the runner's file is at hand, looked for at most every `every` seconds."""
    import burn_facts
    looked = [time.time()]

    def check():
        if time.time() - looked[0] >= every:
            looked[0] = time.time()
            if burn_facts.at_hand(burn_facts.START_S):
                raise FactsCame
    return check


def rows_in_time(files, read, keep=lambda rows, left: None):
    """(the rows read(part) gives for `files`, a part at a time, the files the deadline left unread). At least one
    part is asked for, so a pass always gets further than the last. keep(the rows so far, the files left) between two
    parts: a pass that is killed has kept them."""
    import budget
    out, size = [], READ_PART if len(files) <= CHUNK else CHUNK
    for i in range(0, len(files), size):
        if i:
            keep(out, files[i:])
            _give_way()
        if i and budget.spent():
            return out, files[i:]
        try:
            out += read(files[i:i + size])
        except budget.Stopped:   # the rows it made are in the row cache
            return out, files[i:]
    return out, []


def rows_on_record(rows, index_path=None, state_path=None):
    """fresh_rows() with no puzzle file read: the index's `rows` with those the last pass kept."""
    index_path = Path(INDEX if index_path is None else index_path)
    try:
        saved = plan_state(Path(state_path) if state_path else plan_state_path(index_path), index_path.stat().st_mtime,
                           index_path.parent)
    except OSError:
        return rows
    if saved is None:
        return rows
    kept = {i: r for i, r in saved.rows.items() if i not in saved.gone}
    return [kept.pop(r["id"], r) for r in rows if r["id"] not in saved.gone] + list(kept.values())


def fresh_rows(rows, index_path=None, files=None, row_of=None, state_path=None, unread=None, look=True, found=None):
    """The index's rows, each puzzle file written since the index was rebuilt
    read again (index_build.index_row), and a file the index lacks added.

    A pass that meets its deadline (tools/budget.py) keeps the rows it read, and the next reads only the others. It
    stops there, or, given a set as `unread`, puts in it the ids it did not reach and answers with the rows on record
    for those: the caller must not take such a row for the puzzle as it now is. With look=False it reads none of them and
    names them all (replan: read_changed has read what it could).

    The burn rebuilds the index once, as it starts, and a run lasts days. Its
    re-plan reads the backlog again so that what was filed or repaired since
    joins the queue, but off that index it saw neither: 10-14 sundaytough-2,
    filed five hours into a run, was not in it, and quiptic-71/166/230/321,
    repaired after the run's annotations failed on them, still read as the
    rows that failed. Every puzzle the run annotated read as un-annotated
    too, so the re-plan could not re-admit any id it had held. A stat of the
    corpus is under a second; only the files newer than the index are read.
    The corpus is the tree the index belongs to, as held_dir()'s is: INDEX
    read at call time, so a test that points it at a scratch index does not
    re-read the whole live corpus (CI 10-15 hung on it, cold row cache).
    `found(rows)` is given the rows read so far each time before they are kept, for a caller that must hear of each once
    however the pass ends. files and row_of are for the tests."""
    index_path = Path(INDEX if index_path is None else index_path)
    try:
        built = Path(index_path).stat().st_mtime
    except OSError:
        return rows
    known = {r["id"] for r in rows}
    saved_rows, state, walked_at = {}, None, time.time()
    # Ids whose puzzle file is gone (deleted or renamed): dropped from the rows,
    # and kept in the plan state so incremental re-plans keep them out until the
    # next full walk. A stale index row for one was queued, launched and failed
    # "no puzzle times-18148" as an alert.
    gone, new_gone = set(), False
    if files is None:
        # Incremental: the rows read at the last re-plan, and the commit they
        # were read at. Only what git says changed since is read again; the
        # corpus is walked (57k stats, 100s on a loaded host) at the first
        # re-plan and then every FULL_WALK_SECS, to catch what no commit shows.
        tree = index_path.parent
        state = Path(state_path) if state_path else plan_state_path(index_path)
        head = (_git(tree, "rev-parse", "HEAD") or b"").decode().strip()
        saved = plan_state(state, built, tree)
        if saved is not None:
            saved_rows, stale, gone, new_gone, walked_at = saved
        else:
            walk = corpus_mtimes(tree)
            stale = [Path(path) for stem, path, mtime in walk
                     if stem not in known or mtime > built]
            gone = known - {stem for stem, path, mtime in walk}
            new_gone = bool(gone)
    else:
        stale = []
        gone = known - {Path(f).stem for f in files}
        for f in files:
            try:
                if Path(f).stem not in known or Path(f).stat().st_mtime > built:
                    stale.append(f)
            except OSError:
                continue
    gone -= {Path(f).stem for f in stale}  # re-filed or moved under the same id: back
    if not stale and not saved_rows and not gone:
        return rows
    by_id = {i: r for i, r in saved_rows.items() if i not in gone}
    listed_before = state is not None and saved is not None

    def keep(fresh, left):
        if found is not None:
            found(fresh)
        by_id.update({r["id"]: r for r in fresh if not series.unlisted(r["series"])})
        if state is not None and (stale or not saved_rows or new_gone) and head:
            try:
                json_merge.write_atomic(state, json.dumps({"built": built, "head": head, "walked_at": walked_at,
                                                          "rows": by_id, "dropped": sorted(gone),
                                                          "unread": [str(f) for f in left]}), sync=False)
            except OSError:
                pass
    if look:
        fresh, left = rows_in_time(stale, read_rows if row_of is None else lambda part: [row_of(f) for f in part], keep)
        keep(fresh, left)
    else:
        left = stale
        if not listed_before:   # the walk that found them is kept
            keep([], left)
    if left:
        if unread is None:
            import budget
            budget.stop(f"{len(left)} of {len(stale)} changed puzzle files not read; the rest next run")
        unread.update(Path(f).stem for f in left)
    out = [by_id.pop(r["id"], r) for r in rows if r["id"] not in gone]
    return out + list(by_id.values())


def read_changed(joined, index_path=None, state_path=None, row_of=None, read=None, queued=None, joining=None,
                 give_way=lambda: None):
    """_read_changed, given up once `give_way` raises FactsCame: the rows read by then are kept, and the next re-plan,
    cheap by the runner's file and due at once (`joined`), takes in what there is. A pass out of time makes one due at
    once too: the next look starts as it ends."""
    import budget
    global _give_way
    _give_way = give_way
    try:
        return _read_changed(joined, index_path, state_path, row_of, read, queued, joining)
    except FactsCame:
        Path(joined).touch()
        print(f"changed puzzles: the runner's file is at hand, so the reading here stops; peak {_peak_mb()} MB", file=sys.stderr)
        return 0
    except budget.Stopped:
        Path(joined).touch()
        raise
    finally:
        _give_way = lambda: None


def _read_changed(joined, index_path, state_path, row_of, read, queued, joining):
    """Read the puzzle files changed since the last pass, for as long as CT_DEADLINE gives, and keep their rows for the
    next re-plan. The burn starts it after each re-plan as a process of its own, which a reload does not stop: inside
    the plan the reading came first and took all the time there was between two reloads, so for hours no plan got as far
    as the backlog and no new puzzle joined the queue (12-27). `joined`: a file made when a row read may put a puzzle in
    the queue, or files are left to read, which makes the next re-plan due sooner. row_of and read (rejudged's) are for the tests.

    `joining`, with `queued` (a file of the ids the burn has already): the changed puzzles the burn's queue takes, for
    it to put there at once (joining_ids). Each is judged once, by this pass or, when that was stopped, the next, off
    the list JOINING_due: one the backlog leaves out is the whole re-plan's to look at again. So a pass that finds
    nothing new reads no backlog (640 MB, twice in ten minutes, 2026-12-27). A row goes on that list before it is kept:
    once kept it is no news to the next pass, and a pass stopped in between, by the runner's file or its time, left its
    new puzzles to the whole re-plan (2026-12-28)."""
    index_path = Path(INDEX if index_path is None else index_path)
    state = Path(state_path) if state_path else plan_state_path(index_path)
    import index_store
    listed, unread = index_store.listed_rows(index_path), set()

    def may_queue(row):
        return row is not None and not row["annotated"] and not row_hold(row)
    before = {r["id"]: r for r in rows_on_record(listed, index_path, state)}
    owed = Path(f"{joining}_due")

    def owe(ids):
        """Put `ids` on JOINING_due; all that is on it now."""
        due = set(owed.read_text(encoding="utf-8").split()) if owed.exists() else set()
        if not due.issuperset(ids):
            due.update(ids)
            json_merge.write_atomic(owed, "".join(f"{i}\n" for i in sorted(due)), sync=False)
        return due

    def found(read_now):
        owe([r["id"] for r in read_now if may_queue(r) and not may_queue(before.get(r["id"]))])
    rows = fresh_rows(listed, index_path, row_of=row_of, state_path=state, unread=unread, found=found if joining else None)
    if not unread:   # and what a hold in the code kept out, by the code as it is now
        now = {r["id"]: r for r in rejudged(rows, read)}
        moved = {r["id"]: now[r["id"]] for r in rows if now[r["id"]] != r}
        if moved:
            keep_rows(state, moved)
            rows = list(now.values())
    new = [r["id"] for r in rows if may_queue(r) and r["id"] not in unread and not may_queue(before.get(r["id"]))]
    if unread or (new and not joining):   # some left: the next plan starts the next look
        Path(joined).touch()
    print(f"changed puzzles: {len(unread)} still to read, {len(new)} may join the queue; peak {_peak_mb()} MB", file=sys.stderr)
    if joining:
        os.environ.pop("CT_DEADLINE", None)   # that was the reading's: what is read is of no use until it joins
        have = frozenset(Path(queued).read_text(encoding="utf-8").split())
        due = owe(new)   # with those that only the code held back, which are no news to `found`
        changed = {r["id"] for r in rows if r["id"] in due and may_queue(r)} - unread - have
        ids = joining_ids(rows, changed, have) if changed else []
        if ids:
            waits = Path(joining).read_text(encoding="utf-8").split() if Path(joining).exists() else []
            json_merge.write_atomic(Path(joining), "".join(f"{i}\n" for i in dict.fromkeys([*waits, *ids])), sync=False)
        json_merge.write_atomic(owed, "".join(f"{i}\n" for i in sorted(due & unread)), sync=False)
        print(f"changed puzzles: {len(ids)} of the {len(changed)} not queued join it now; peak {_peak_mb()} MB", file=sys.stderr)
    return 0


def joining_ids(rows, changed, have):
    """Those of `changed` the backlog holds, in its order. All that plan_backlog leaves out is left out, by the same
    code, but every other puzzle it could queue is given as one it knows, so only the files of `changed` are opened: a
    whole backlog on a busy disk takes longer than the re-plan has, and until one ended nothing filed since joined
    (2026-12-27: about 500 puzzles over an afternoon). Not in the re-plan, which a reload stops."""
    import failed_inputs
    import shape_queue
    with shape_queue.steady():
        blocked = failed_inputs.skipped_all(failed_inputs.load())
        known = have | ({r["id"] for r in queueable(rows)} - changed)
        ids, _ = plan_backlog(" ".join(blocked["annotate"]), " ".join(blocked["solve"]), rows, known)
    return [i for i in dict.fromkeys(ids) if i in changed]


def keep_rows(state, rows):
    """Put `rows` ({id: row}) in the plan state at `state`; nothing where none is held."""
    try:
        saved = json.loads(state.read_text(encoding="utf-8"))
        saved["rows"].update(rows)
        json_merge.write_atomic(state, json.dumps(saved), sync=False)
    except (OSError, ValueError, KeyError):
        pass


#: How long a row fresh_rows_of read is used again while its file is the same. It ends so that what else a row holds
#: (the repair queue, blog facts) is no older; a row of the whole pass's state is used for as long as that stands.
READ_AGAIN_SECS = 3600
#: A file written this shortly before its row was read is read again: a second write could leave its stat alike.
RACY_SECS = 2


def read_rows_kept(files, kept_path, built, row_of=None):
    """The rows of `files`, each read once an hour while its file stands: kept in `kept_path` for the next process.
    A pick of the cloud's puzzles asks for the same thousand every few minutes, and reading them afresh took minutes
    of small reads on a busy disk. A lost or unreadable file costs reads, nothing more."""
    now = time.time()
    try:
        held = json.loads(kept_path.read_text(encoding="utf-8"))
        kept = {f: r for f, r in held["rows"].items() if 0 <= now - r[0] < READ_AGAIN_SECS} if held["built"] == built else {}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        kept = {}
    sigs = {}
    for f in files:
        st = os.stat(f)
        sigs[str(f)] = [st.st_mtime_ns, st.st_size, st.st_ino]
    due = [f for f in files if kept.get(str(f), [0, None])[1] != sigs[str(f)]]
    read = dict(zip(map(str, due), map(row_of, due) if row_of else read_rows(due), strict=True))
    new = {f: [now, sigs[f], r] for f, r in read.items() if now - sigs[f][0] / 1e9 > RACY_SECS}
    if new:
        import shim_record
        shim_record.save()   # the shims hashed for these rows, which the next reader would hash again
        json_merge.write_atomic(kept_path, json.dumps({"built": built, "rows": {**kept, **new}}), sync=False)
    return [read[str(f)] if str(f) in read else kept[str(f)][2] for f in files]


def fresh_rows_of(ids, index_path=None, row_of=None, state_path=None):
    """{id: row} for `ids`: what fresh_rows(index_rows()) has for them, for the cost of those ids. It reads the state
    the last whole pass left and writes none: what git says changed since is read again here if it is one of `ids`
    (read_rows_kept). With no state that stands, each id's own file is stat'd where the whole pass walks the corpus."""
    import puzzle_paths
    index_path = Path(INDEX if index_path is None else index_path)
    try:
        built = index_path.stat().st_mtime
    except OSError:
        return {}
    ids = dict.fromkeys(ids)
    rows, tree = index_rows_of(ids, index_path), index_path.parent
    state = Path(state_path) if state_path else plan_state_path(index_path)
    saved = plan_state(state, built, tree)
    if saved is not None:
        rows.update((i, saved.rows[i]) for i in ids if i in saved.rows)
        stale = [f for f in saved.stale if f.stem in ids]
        rows = {i: r for i, r in rows.items() if i not in saved.gone}   # one filed again is in `stale`
    else:
        stale = []
        for i in ids:
            listing = puzzle_paths.folder_listing(puzzle_paths.series_folder(i))
            if i not in listing:
                rows.pop(i, None)
            elif listing[i] and (i not in rows or listing[i].stat().st_mtime > built):
                stale.append(listing[i])
    rows.update((r["id"], r) for r in read_rows_kept(stale, state.with_suffix(".read.json"), built, row_of)
                if not series.unlisted(r["series"]))
    return rows


def prune_redo_list():
    """Ghost rows (already fixed, or a convention series) neither block tails nor hide hints.
    Run by --backlog (once per burn launch) and by every --cover-first re-plan, so the 30-minute
    stamp is honoured during a long burn."""
    try:
        import prune_shape_queue
        if (n := prune_shape_queue.auto()) is not None:
            print(f"  shape redo list: pruned {n} settled rows", file=sys.stderr)
    except Exception as e:
        print(f"  shape redo list prune failed: {e}", file=sys.stderr)


CUT_SHORT_LOG = Path(os.environ.get("CT_CUT_SHORT_LOG") or Path.home() / ".cache" / "cut_short_clues.jsonl")


def single_instance_lock():
    """One --backlog at a time on this box: it peaks over a gigabyte, and two at
    once (the burn's and a hand run) swapped it on 11-14. A second one waits
    here for the first to finish, then plans from the state that left (the
    burn's caller bounds the wait with timeout, and reads an empty answer as
    an empty queue). Returns the open file; the lock lasts as long as it does."""
    import fcntl
    d = Path.home() / ".cache"
    d.mkdir(parents=True, exist_ok=True)
    fh = (d / "prereset_plan_backlog.lock").open("w")  # kept open: the lock
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("  --backlog already running; waiting for it", file=sys.stderr)
        fcntl.flock(fh, fcntl.LOCK_EX)
    return fh


GATE_MEMO_SECS = 3600  # a full gate pass at least this often: catches what no commit shows


def _gate_stamp():
    """What the gate's verdicts depend on besides the puzzle files: its code
    and data files, by size and mtime."""
    out = []
    for n in ("clue_cutoff.py", "fetch_puzzle.py", "puzzle_io.py", "source_rows.py", "validate_annotations.py", "provenance.py",
              "data/lexicon.tsv", "data/reread_unfixable.json"):
        try:
            st = (Path(__file__).resolve().parent / n).stat()
            out.append([n, st.st_size, st.st_mtime_ns])
        except OSError:
            out.append([n, None, None])
    return out


def memo_gate(clue_cutoff, ids):
    """clue_cutoff.gate(ids), skipping the ids that passed clean at the last
    pass whose files git says are unchanged since: each re-plan of a days-long
    burn reran the gate over ~31k puzzles (git ls-files, row-cache scan) for
    a handful of commits. State in ~/.cache, keyed on git HEAD and the gate's
    code/data stamp; a full pass every GATE_MEMO_SECS. Flagged ids are always
    gated again (the gate's own side effects, once per reading, stay its).
    What passed stays on record whether or not `ids` names it."""
    state = Path.home() / ".cache" / "ct-gate-clean.json"
    tree = Path(INDEX).parent
    head = (_git(tree, "rev-parse", "HEAD") or b"").decode().strip()
    stamp, now = _gate_stamp(), time.time()
    clean, began = set(), now
    try:
        saved = json.loads(state.read_text(encoding="utf-8"))
        if head and saved["stamp"] == stamp and now - saved["at"] < GATE_MEMO_SECS:
            out = _git(tree, "diff", "--name-only", "-z", "--relative", f"{saved['head']}..HEAD", "--", ".")
            if out is not None:  # None: git cannot say, so a full pass
                changed = {Path(n).stem for n in out.decode("utf-8", "replace").split("\0") if n}
                clean, began = set(saved["clean"]) - changed, saved["at"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    todo = [i for i in ids if i not in clean]
    print(f"  backlog: clue cut-short gate over {len(todo)} of {len(ids)} ids "
          f"({len(ids) - len(todo)} passed at the last pass)", file=sys.stderr, flush=True)
    flagged = clue_cutoff.gate(todo, log=CUT_SHORT_LOG) if todo else {}
    keep = [i for i in ids if i not in flagged]
    try:
        state.parent.mkdir(parents=True, exist_ok=True)
        state.write_text(json.dumps({"head": head, "stamp": stamp, "at": began,
                                     "clean": sorted((clean - set(flagged)).union(keep))}), encoding="utf-8")
    except OSError:
        pass
    return flagged


def _progress(what, since):
    """One line on stderr (the burn's log) saying a plan step is done and how
    long it took: the pre-wave plan runs for many minutes on a cold cache and
    printed nothing between its start and its queue, which read as a stall."""
    print(f"  backlog: {what} ({time.time() - since:.0f}s)", file=sys.stderr, flush=True)
    _give_way()


def print_backlog(annotate_blocked, solve_blocked):
    """The queue's ids on stdout, from the index (fresh_rows: each file written
    since it was built read again); its head and how many of it
    are to be solved first on stderr, which is the burn's log. A puzzle whose
    scan is queued for an OCR re-read (scan_queue.open_requests) is left out
    like an annotate-blocked one: its clue may be misread, and the re-read
    decides. Not a cold solve that is let go (cold_let_go), a redo of other clues (redo_apart), nor an answered puzzle with only a clue or two in doubt
    (clue_doubts, doubt_holds). $CT_SERIES, a space-separated list of series keys, narrows it to
    those papers. Clues-only puzzles join it as clues_only_rows()."""
    began = time.time()
    try:
        index = json.loads(INDEX.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SystemExit(f"prereset_plan: {INDEX} is missing; run "
                         "python3 tools/fetch_puzzle.py --reindex-from-deploy")
    _progress(f"index read, {len(index['puzzles'])} rows", began)
    rows = fresh_rows(index["puzzles"])
    del index  # ~130 MB of objects, not needed again
    rows = rejudged(rows)
    _progress(f"{len(rows)} rows, those written since the index re-read", began)
    print(" ".join(plan_backlog(annotate_blocked, solve_blocked, rows, queued_already(), began)[0]))
    return 0


def plan_backlog(annotate_blocked, solve_blocked, rows, known=frozenset(), began=None, judged=None):
    """(the ids of print_backlog's queue in order, the clues-only rows beside `rows`), off the `rows` in hand. `known`:
    the ids queued already (queued_already). `judged` (burn_facts.Judged): what a runner found in the puzzle files, `rows`
    being its rows of those that may be queued: then none is opened here, nor the clue index."""
    import clue_cutoff
    import failed_inputs
    import scan_queue
    began = time.time() if began is None else began
    requests = scan_queue.open_requests()
    doubts = clue_doubts(requests, rows)
    # Judged below without redo_apart: an answered puzzle by its doubts, one lacking answers by the cold hold.
    unsolvable = set(solve_blocked.split())
    settled = doubts | {r["id"] for r in rows if not r["annotated"] and cold_start_row(r, unsolvable)}
    apart = redo_apart(requests, rows, known=known | settled, judged=judged)
    rereads = {r["id"] for r in requests} - apart - doubts
    if requests:
        print(f"  {len(rereads)} OCR'd puzzles wait on a re-read of their scan, left out until it lands; {len(doubts)} "
              "answered ones with only a clue in doubt do not", file=sys.stderr)
    whole = {r["id"] for r in rows if r.get("hasSolutions") and not r["annotated"]}
    _progress("redos of a clue no re-read is about told apart", began)
    held_index = None
    if judged is None:
        from puzzle_write import clue_index
        held_index = clue_index(edits=False)   # for edited files git stats all ~110k: over 4 minutes of a re-plan on a busy disk
        held = clues_only_rows({r["id"] for r in rows}, index=held_index)
    else:
        held = judged.held()
    # A listed puzzle whose solution reread is still due is put off, not solved and hinted on answers the checker
    # will not overrule; it joins the queue by itself once its edition is read. Hand requests stay.
    # Asked of the puzzles that could be queued alone: each listed one's file is read, and most listed are hinted.
    could = queueable(rows)
    waiting = best_effort("solution reread wait", lambda: reread_waiting(could, requested(rows), change=judged and judged.may_change), set(), 0.4)
    if waiting:
        print(f"  {sum(1 for r in could if r['id'] in waiting and not r['annotated'])} unhinted puzzles wait on "
              f"their solution reread, left out until it lands; the newest page read the "
              f"ledgers here know of was read {newest_read(scan_queue.sources())}", file=sys.stderr)
    rereads |= waiting
    # Cold solves are held (cold_hold): only the hand requests and the puzzles solutions_wanted lets go lack answers here.
    best_effort("cold release", lambda: refresh_release(rows + held, answered=judged and judged.answered), None, 0.4)
    cold = cold_hold(rows + held, requested(rows + held), solve_blocked.split())
    if cold:
        print(f"  {len(cold)} puzzles lack answers and wait for their solution (cold solves are held), left out",
              file=sys.stderr)
    # A cold solve let go waits on no reread of its clues or solution (cold_let_go).
    free = cold_let_go(rows + held, cold, solve_blocked.split())
    if free & rereads:
        print(f"  {len(free & rereads)} puzzles let go to a cold solve have a reread asked and do not wait for it", file=sys.stderr)
    # Clues being corrected by hand from the page are wrong until their row is deleted: neither hinted nor solved.
    by_hand = scan_queue.by_hand(scan_queue.BY_HAND)
    if by_hand:
        print(f"  {len(by_hand)} puzzles wait for a hand correction of their clues, left out", file=sys.stderr)
    rereads = (rereads - free) | cold | by_hand
    copies, only = {}, os.environ.get("CT_SERIES", "").split()
    todo = backlog(rows + held, annotate_blocked.split() + sorted(rereads), solve_blocked.split(),
                   only, index=held_index, known=known, copies=copies, judged=judged)
    _progress(f"queue of {len(todo)} ordered, {len(held)} held clues-only", began)
    for p in todo[:5]:
        when = (f"{p['year']:<10}" if "year" in p
                else f"{p['date']:<10}" if "date" in p else "  undated  ")
        print(f"  {when}  {p['id']}", file=sys.stderr)
    if len(todo) > 5:
        print(f"  ... and {len(todo) - 5} older", file=sys.stderr)
    print(f"  {sum(1 for p in todo if not p.get('hasSolutions'))} of them lack answers "
          "and are solved cold first", file=sys.stderr)
    queued = {p["id"] for p in todo}
    # A cold clue_cutoff row cache (new code, a grown queue) is ~31k puzzle
    # reads: best_effort stores the rows made and goes on with only the
    # reread_unfixable holds, the next re-plan finishing the rest.
    ids = sorted(queued - known)  # one the queue holds already passed as it joined
    cut = best_effort("clue cut-short gate", lambda: memo_gate(clue_cutoff, ids) if judged is None else
                      clue_cutoff.gate(ids, log=CUT_SHORT_LOG, judged=judged.cut()),
                      clue_cutoff.held_only(ids), 0.5)
    cut = {pid: why for pid, why in cut.items()
           if cut_holds(why, pid in whole or pid in free, pid in apart or owes_apart(pid, judged=judged))}
    if cut:
        todo = [p for p in todo if p["id"] not in cut]
        queued -= set(cut)
        print(f"  {len(cut)} puzzles hold a clue cut short or garbled (tools/clue_cutoff.py), left out until "
              "their source is read again", file=sys.stderr)
    failed = set(annotate_blocked.split()) - set(full := failed_inputs.full_held())
    print_left_out((judged.left() if judged is not None else {}) | left_out(rows + held, queued | known, [
        ("not one of $CT_SERIES", {r["id"] for r in rows + held if only and r["series"] not in only}),
        ("held from hints too by tools/data/cold_hold.tsv (`all`)", set(full)),
        ("clues being corrected by hand (scan_queue.BY_HAND)", set(by_hand)),
        ("lacks answers, its solution is being looked for (tools/data/cold_hold.tsv)", cold),
        ("its hinting failed on these inputs (tools/failed_inputs.py)", failed),
        ("waits on its solution reread", waiting),
        ("waits on a re-read of its scan", rereads),
        ("its solve failed on these inputs (tools/failed_inputs.py)", set(solve_blocked.split())),
        ("its clues are another held puzzle's: a book and a newspaper share answers nightly (tools/carry_reprint_answers.py), "
         "two newspapers need a clue_index.REPRINTS row", copies),
        ("a clue cut short or garbled (tools/clue_cutoff.py)",
         {pid: why.get("*") or "in doubt: " + ", ".join(sorted(why)) for pid, why in cut.items()})]))
    print(f"  {sum(1 for r in held if r['id'] in queued)} of those are held clues-only; "
          "their solve derives the grid", file=sys.stderr)
    _progress("clue cut-short gate done, queue final", began)
    return [p["id"] for p in todo], held


def queueable(rows):
    """The `rows` backlog() may queue, whatever holds them: those with a clue to hint, those owed a second solve, and
    those on the redo list."""
    import shape_queue
    redo = shape_queue.puzzle_ids()
    return [r for r in rows if not r["annotated"] or r.get("modelPartial") or hinted_unsolved(r) or r["id"] in redo]


def blank_lights_asked_again(puzzle):
    """puzzle_io.blank_lights_asked_again: whether a solve may be asked for the blank lights."""
    import puzzle_io
    return puzzle_io.blank_lights_asked_again(puzzle)


def unsolved(pid):
    """Whether the puzzle's file lacks an answer to any entry: the burn solves
    it cold before annotating it. A puzzle held clues-only has no answer yet."""
    import clues_only
    from puzzle_io import read_puzzle_file, withheld_stands
    from puzzle_paths import find, resolve_puzzle
    # A filed puzzle wins over a clues-only copy of the same id (a stale reading).
    if not find(pid) and clues_only.find(pid, held_dir()):
        return True
    return solve_owed(read_puzzle_file(resolve_puzzle(pid)))


def solve_owed(puzzle):
    """unsolved() of a puzzle in hand: False too for one with blank lights that is hinted
    round them, so a bag may take it (clue_bag.due_clues)."""
    # A model's partial solve whose retry the solve ledger holds out (tools/failed_inputs.py)
    # is hinted round its blank lights, not solved again: one retry for the same inputs.
    if provenance.model_partial(puzzle):
        import failed_inputs
        return failed_inputs.retry_owed(puzzle)
    return blank_lights_asked_again(puzzle)


def newest_first(queue, rows):
    """The queue's ids round-robin newest first (round_robin), whatever order
    they came in; ids the index lacks keep their order at the back."""
    import shape_queue
    by_id = {r["id"]: r for r in rows}
    relist = shape_queue.puzzle_ids()
    # The re-annotation tier stays behind everything un-hinted, whatever the
    # dates: it is sorted apart and appended, never mixed into the round-robin.
    # A puzzle with a hint missing is un-hinted first, wherever it is listed.
    last = [i for i in queue if i in relist and i in by_id and by_id[i]["annotated"]]
    held = set(last)
    return ([r["id"] for r in round_robin([by_id[i] for i in queue if i in by_id and i not in held])]
            + [r["id"] for r in round_robin([by_id[i] for i in last])]
            + [i for i in queue if i not in by_id])


# A series is small, and hinting finishes it before the big dailies, when the
# coverage ledger knows of fewer than "known" of its puzzles, or failing that
# when fewer than "filed" of them are on file (owner 10-12: "Finishing some of
# the smaller puzzles fully might be more useful than getting all the times").
SMALL_SERIES = {"known": 500, "filed": 1500}
# A series this much hinted (hinted / filed) is nearly done, and goes ahead of
# the small ones whatever its size (owner 10-13: "Like the quiptic says 90%
# hinted maybe that's a better set to complete", nation at 65% having taken
# all day).
NEARLY_DONE = 0.85


def small_series(days=None):
    """The nearly-done and small series with puzzles left to hint, in the
    order hinting finishes them: those at least NEARLY_DONE hinted first, then
    those under SMALL_SERIES["known"], then those under SMALL_SERIES["filed"],
    each tier by fewest unhinted (filed - hinted) first.
    Counted off the newest day of tools/data/progress.json (days, else read).
    LAST's lanes stay last: their reasons hold whatever a series' size."""
    import progress
    days = progress.load() if days is None else days
    row = days[max(days)] if days else {}
    ranked = []
    for name, counts in row.items():
        known, filed, left = counts[progress.KNOWN], counts[progress.FILED], \
            counts[progress.FILED] - counts[progress.HINTED]
        tier = (0 if filed and counts[progress.HINTED] >= NEARLY_DONE * filed
                else 1 if known is not None and known < SMALL_SERIES["known"]
                else 2 if filed < SMALL_SERIES["filed"] else None)
        if tier is not None and left > 0 and name not in LAST:
            ranked.append((tier, left, name))
    return [name for *_, name in sorted(ranked)]


# A series with fewer unhinted puzzles than this (and at least one) is finished
# off ahead of everything but the lockout cut-offs and hand requests (owner
# 10-22: "Can we finish off series who has less than 200 unhinted puzzles
# first?").
FINISH_OFF = 200


def finish_off_series(days=None):
    """The series with 0 < unhinted (filed - hinted) < FINISH_OFF on the newest
    day of tools/data/progress.json (days, else read), fewest left first, name
    breaking ties. LAST's lanes stay out, as in small_series."""
    import progress
    days = progress.load() if days is None else days
    row = days[max(days)] if days else {}
    ranked = sorted((counts[progress.FILED] - counts[progress.HINTED], name)
                    for name, counts in row.items() if name not in LAST)
    return [name for left, name in ranked if 0 < left < FINISH_OFF]


# The series whose newest puzzles go first in the daily queue, right after the
# lockout cut-offs and hand requests: series -> how many of its newest answered
# puzzles. Search traffic lands on a paper's latest puzzles, and the Metro's
# bring far more clicks per page than the rest. The one place both the burn
# (head_of_queue) and the nightly's picker (daily_update.sh) read.
PRIORITY_SERIES = {"metro": 30}


def priority_ids(rows, series_window=None):
    """The ids of the newest answered puzzles of each PRIORITY_SERIES (series_window,
    else PRIORITY_SERIES) among the index rows, annotated ones included so the
    window is a fixed set that annotating does not slide; the series in
    listed order, newest first inside each. A puzzle that is not a cryptic
    (`style`) is left out."""
    window = PRIORITY_SERIES if series_window is None else series_window
    out = []
    for name, count in window.items():
        mine = [r for r in rows if r.get("series") == name and r.get("hasSolutions")
                and not r.get("style") and series.puzzle_day(r) is not None]
        mine.sort(key=lambda r: (series.puzzle_day(r), r["id"]), reverse=True)
        out += [r["id"] for r in mine[:count]]
    return out


def priority_first(queue, pinned, rows, tried=(), priority=None):
    """pinned, then the queue's puzzles in priority_ids(rows), newest first,
    leaving out those a failure is on record for (tried). `priority`: those ids, when `rows` are not the whole index's."""
    inq, taken = set(queue), set(pinned)
    return pinned + [pid for pid in (priority_ids(rows) if priority is None else priority)
                     if pid in inq and pid not in taken and pid not in tried]


def tried_before():
    """Ids the annotate or solve ledger (tools/failed_inputs.py, the one backlog()
    is given) holds out on the puzzle as it is now."""
    import failed_inputs
    data = failed_inputs.load()
    return set(failed_inputs.skipped(data, "annotate")) | set(failed_inputs.skipped(data, "solve"))


def small_first(queue, pinned, rows, small):
    """pinned, then the queue's puzzles in the series of small (small_series),
    series by series in that order, queue order inside each."""
    series_of = {r["id"]: r["series"] for r in rows}
    taken = set(pinned)
    return pinned + [pid for name in small for pid in queue
                     if series_of.get(pid) == name and pid not in taken]


REQUESTS = Path(os.environ.get("BURN_REQUESTS") or REPO / "tools" / "data" / "burn_requests.json")


def requested(rows, path=None):
    """The hand-request list (tools/data/burn_requests.json, puzzle ids the owner wants
    hinted first, e.g. rebus puzzles) minus the puzzles now fully annotated: an id
    drops out once the index shows its puzzle annotated with no clue missing."""
    try:
        ids = json.loads(Path(path or REQUESTS).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    by_id = {r["id"]: r for r in rows}
    return [i for i in dict.fromkeys(ids)
            if not (by_id.get(i, {}).get("annotated") and not by_id[i].get("unannotated"))]


def cold_start_row(row, solve_blocked=()):
    """Whether the burn's run for this index row would begin with a cold solve: the puzzle lacks answers.
    A model's partial solve whose retry the solve ledger holds out is hinted round its blank lights, not
    solved again (unsolved()), so it is no cold start. Nor is one whose only blank lights are clues we do not
    hold (`unsourced`)."""
    if row.get("hasSolutions") or row.get("unsourced"):
        return False
    return not (row.get("modelPartial") and row["id"] in set(solve_blocked))


def kept_fill(pid):
    """Whether a withdrawn run's fill waits for `pid` (tools/kept_fill.py, as tools/puzzle_worker.sh asks it):
    its next run starts from that fill, so it is no cold solve and the hold does not keep it."""
    import kept_fill as fills
    return fills.kept(pid)


def cold_hold(rows, asked=(), solve_blocked=()):
    """The ids of `rows` the burn does not start a cold solve for. Owner 12-10: "hold cold solving and help
    prioritize getting the solutions we need and only cold solve when a solution isn't there". Every puzzle
    without all its answers (a clues-only one, a partly keyed one, a model's partial solve) waits, except the hand
    requests (`asked`), a puzzle already solved by a run that withdrew (kept_fill) and the puzzles
    solutions_wanted.released lets go (every one its hold list, tools/data/cold_hold.tsv, does not hold today);
    runs already in flight finish. One gate for the start-of-run queue (print_backlog), the in-run re-plan
    (waiting_ids), the launch (--cold-held) and the nightly picker (daily_update.sh)."""
    import solutions_wanted
    asked = set(asked)
    # kept_fill last: it looks on the disk, and only the few thousand rows that lack answers need it.
    def unfilled(pid):
        _give_way()   # this pass over a few thousand puzzle files is the longest
        return not kept_fill(pid)

    held = [r for r in rows if r["id"] not in asked and cold_start_row(r, solve_blocked) and unfilled(r["id"])]
    let_go = solutions_wanted.released(held)
    return {r["id"] for r in held if r["id"] not in let_go}


def cold_let_go(rows, cold, solve_blocked=()):
    """The ids of `rows` that lack answers and that cold_hold (its result, `cold`) lets go. They wait on no reread either:
    owner 12-15, "If you've looked hard and haven't found a solution we can cold solve", and "Are you actively looking for
    solution? If you aren't how is waiting helpful". The clue rereads run ~120 a day against 16,000 asked, so 1,343 puzzles
    waited on one for months; a later reread still corrects the clue, and its hint is then due again."""
    return {r["id"] for r in rows if r["id"] not in cold and cold_start_row(r, solve_blocked)}


def held_rows():
    """The index rows (and promotable clues-only ones) that lack answers and are no hand request: what the
    hold keeps waiting before any release (solutions_wanted)."""
    import failed_inputs
    from puzzle_write import clue_index
    rows = fresh_rows(index_rows(INDEX))
    rows = rows + clues_only_rows({r["id"] for r in rows}, index=clue_index())
    solve = failed_inputs.skipped_all(failed_inputs.load(), holds=False)["solve"]
    asked = set(requested(rows))
    return [r for r in rows if r["id"] not in asked and cold_start_row(r, solve)]


RELEASE_EVERY = 6 * 3600


def refresh_release(rows, now=None, answered=None):
    """Re-evaluate the held rows' release (solutions_wanted.refresh) when the last evaluation is older than
    RELEASE_EVERY or was made under other rules (solutions_wanted.rules_sig: a changed solutions_wanted.py or
    tools/data/cold_hold.tsv, or a new day, so a hold's end date is crossed at the next start, not up to 6 hours on);
    the burn's run start and the nightly call it. A failure leaves the last state standing. `rows` may be a function
    giving them, called only when there is an evaluation to make. `answered`: solutions_wanted.refresh's."""
    import solutions_wanted
    now = time.time() if now is None else now
    last = solutions_wanted._load()
    if now - (last.get("at") or 0) < RELEASE_EVERY and last.get("sig") == solutions_wanted.rules_sig():
        return
    try:
        rows = rows() if callable(rows) else rows
        asked = set(requested(rows))
        held = [r for r in rows if cold_start_row(r) and r["id"] not in asked]
        if not held:  # nothing to judge: never write an empty state over the last one
            return
        solutions_wanted.refresh(held, answered=answered)
    except Exception as err:  # the last evaluation stands
        print(f"cold release refresh failed ({err}); the last evaluation stands", file=sys.stderr)


def cold_held_id(pid):
    """Whether the burn must not start a cold solve of `pid` now (pool_launch's last look): it lacks answers
    (unsolved(), the burn's own test) and is no hand request. A check that fails holds: a broken gate must
    not begin a solve."""
    try:
        return pid not in set(requested([])) and not kept_fill(pid) and unsolved(pid)
    except Exception as err:
        print(f"{pid}: cold-hold check failed ({err}); held", file=sys.stderr)
        return True


def cold_rows(given, rows=None):
    """The rows the hold judges `given` by: the index's and those of files written since (fresh_rows_of), and a
    promotable clues-only record's (clues_only_rows). For those ids alone: a pass over all 110,000 for a few hundred
    queued ones took minutes and 550 MB, in the cloud's pick, the re-plan and the launch gate at once (12-24). `rows`: fresh_rows_of(given), when read."""
    rows = fresh_rows_of(given) if rows is None else rows
    held = clues_only_rows_of([i for i in dict.fromkeys(given) if i not in rows])
    return list(rows.values()) + held


def solve_held_out(rows):
    """The ids of `rows` whose solve the ledger holds out, for cold_start_row, which asks it of a model's partial
    solve alone: the others' records are not judged."""
    import failed_inputs
    partial = [r["id"] for r in rows if r.get("modelPartial")]
    return failed_inputs.failed(failed_inputs.load(), "solve", partial) if partial else []


def cold_held_many(given, rows=None, asked=None, unknown=None, solve=None):
    """The ids of `given` the burn starts no cold solve of now, in one pass (the launch's window, where
    --cold-held asked one id per python start). The same gate as the re-plan's (cold_hold, release included),
    less the hand requests. An id no row names is judged on its own file (cold_held_id, which fails closed)."""
    given = list(dict.fromkeys(given))
    rows = cold_rows(given) if rows is None else rows
    asked = set(requested([]) if asked is None else asked)
    unknown = cold_held_id if unknown is None else unknown
    known = {r["id"] for r in rows}
    wanted = set(given)
    held = cold_hold([r for r in rows if r["id"] in wanted], (), solve_held_out(rows) if solve is None else solve) - asked
    return [i for i in given if i in held or (i not in known and i not in asked and unknown(i))]


def newest_read(sources):
    """When the last page the ledgers of `sources` name was read ("never" for none): a reread made since is not known
    here, and its puzzle goes on waiting."""
    return max((row.get("readAt") or "" for _, _, row in sources.values()), default="") or "never"


def held_puzzle(pid):
    """Puzzle `pid`'s file, or None when there is none to read."""
    import puzzle_paths
    try:
        return json.loads(puzzle_paths.find_listed(pid).read_text(encoding="utf-8"))
    except (AttributeError, OSError, ValueError):
        return None


def reread_can_change(puzzle):
    """Whether a solution reread may change an answer of `puzzle`: it holds one the paper's printed solution gave. A
    model's own solve, a write-up's answer and one a person read off the print (solutions.hand) stand whatever the
    reread says, and so does an answer the puzzle's accepted hints prove (hint_proved), so a puzzle of only those
    waits for nothing."""
    import provenance
    return bool(set(provenance.printed_answers(puzzle)) - set(provenance.hand_lights(puzzle))
                - set(provenance.writeup_answers(puzzle)) - hint_proved(puzzle))


def hint_proved(puzzle):
    """The lights whose answer the puzzle's own accepted hints prove: the clue gives it twice over, by its wordplay (the
    checker accepts no other answer) or by two definitions, or at least every other letter of it is a letter of such an
    answer. Another puzzle's solution grid, or a word misread off the right one, passes neither."""
    from groups import cells, entry_id

    def twice(note):
        return bool(note.get("wordplay")) or len(note.get("definitions") or ()) > 1
    entries = puzzle.get("entries") or []
    proved = {i for e in entries if twice(e.get("annotation") or {}) for i in e.get("group") or [entry_id(e)]}
    if not proved:
        return set()
    letters = {(cell, e["direction"]) for e in entries if entry_id(e) in proved for cell in cells(e)}
    across = {"across": "down", "down": "across"}
    checked = {entry_id(e) for e in entries if entry_id(e) not in proved
               and sum((cell, across[e["direction"]]) in letters for cell in cells(e)) >= max(2, e["length"] // 2)}
    return proved | checked


def reread_waiting(rows, asked=(), sources=None, read=held_puzzle, change=None):
    """The ids of `rows` put off while their solution reread is still due: listed by a registered fix reason (tools/reasons,
    tools/data/wrong_answers_unsure.json, solution_far_lag.json) and their source edition's ledger row not read since its
    REREAD stamp (fix_reasons.waiting, off scan_queue.sources(): the cached slim rows, never the filed.jsonl). The
    hinting a model would do on answers the checker will not overrule is wasted. Not deleted, not parked: the id is back
    in the next plan once the edition has been read after the fix. The hand requests (`asked`) are never put off, nor is
    a puzzle no answer of which the reread may change (reread_can_change, off its file: `read`; or change(id), which says so)."""
    import fix_reasons
    import scan_queue
    held = scan_queue.sources() if sources is None else sources
    asked = set(asked)
    out = set()
    for r in rows:
        pid = r["id"]
        if pid in held and pid not in asked and fix_reasons.waiting(pid, held[pid][2]):
            if change(pid) if change else (puzzle := read(pid)) is None or reread_can_change(puzzle):
                out.add(pid)
    return out


def requested_first(queue, pinned, want):
    """pinned, then the queue's puzzles named in want (the request list), in the
    list's order."""
    taken, inq = set(pinned), set(queue)
    return pinned + [i for i in want if i in inq and i not in taken]


RECENT_DAYS = 365
# Pinned only by the tests, so its older fixtures (dated 2026 against a real
# clock) are not all "recent"; None means the real date.
TODAY = None


def recent_first(queue, pinned, rows, today=None):
    """pinned, then the queue's never-annotated puzzles dated within RECENT_DAYS
    of today (owner 10-20: "puzzles newer than a year should go first"), newest
    first (queue is already newest first). A hinted puzzle is redo work, which
    redo_first pins ahead of this tier. Returns (order, count added)."""
    today = today or TODAY or dt.date.today()
    by_id = {r["id"]: r for r in rows}
    taken = set(pinned)
    new = []
    for pid in queue:
        row = by_id.get(pid)
        if pid in taken or row is None or row.get("annotated"):
            continue
        day = series.puzzle_day(row)
        if day is None or not 0 <= (today - day).days <= RECENT_DAYS:
            continue
        new.append(pid)
    return pinned + new, len(new)


def partly_hinted(rows):
    """{id: clues it lacks} for the puzzles that have hints and lack some (the
    index's `unannotated`). A run annotates only those clues, so each costs a
    fraction of a puzzle. Dropped 10-04 (fddc75119c), back at the front 10-15."""
    return {r["id"]: r["unannotated"] for r in rows if r.get("unannotated")}


def partly_first(queue, pinned, rows):
    """pinned, then the queue's partly hinted puzzles, fewest clues missing
    first, queue order among equals."""
    missing = partly_hinted(rows)
    taken = set(pinned)
    return pinned + sorted((pid for pid in queue if pid in missing and pid not in taken),
                           key=lambda pid: missing[pid])


def tails_first(queue, pinned, rows):
    """pinned, then the queue's bag-eligible tails (clue_bag.row_is_tail, the
    flagged-clue redo count included) in queue order, ahead of the partly
    hinted and the nearly-done/small-series stages. A bag forms only when its leader is a tail, so tails at the
    head are bagged and run together instead of each paying a session's fixed
    cost; resumes, lockout cut-offs, hand requests and the redo puzzles
    (redo_first) stay ahead in `pinned`."""
    import clue_bag
    by_id = {r["id"]: r for r in rows}
    taken = set(pinned)
    return pinned + [pid for pid in queue
                     if pid not in taken and clue_bag.row_is_tail(by_id.get(pid))]


def redo_first(queue, pinned, rows):
    """pinned, then the queue's redo puzzles in queue order: hinted (the index's
    `annotated`) with a live row on the shape re-annotation list
    (shape_queue.puzzle_ids), tails or not. Owner 12-04 ("How long until they
    are all redone? Can you prioritize them?"): lockout cut-offs and hand
    requests, then these, then everything else. Not a puzzle that is not a
    cryptic (`style`): the caller leaves those out of queue."""
    import shape_queue
    relist = shape_queue.puzzle_ids()
    by_id = {r["id"]: r for r in rows}
    taken = set(pinned)
    return pinned + [pid for pid in queue
                     if pid not in taken and pid in relist and by_id.get(pid, {}).get("annotated")]


def cold_row(row, kept=False):
    """True when `row` is an index row lacking solutions (a cold solve or a
    clues-only puzzle) and not `kept` at the front by a lockout or request.
    A partial blog key (`partial`, provenance.partial_lights) is not cold: all
    but a light or two are answered, and the solve fills only those."""
    return (bool(row) and not kept and not row.get("hasSolutions")
            and (not row.get("partial") or bool(row.get("modelPartial"))))


def head_of_queue(queue, pinned, rows, wanted=(), tagged=(), small=(), asked=(), finish=(), tried=(), pending=(), mostly=(), judged=None):
    """(the queue newest first, the ids that go ahead of it in order): pinned
    (cut off by a lockout), then the hand requests (asked, requested()), then
    the redo puzzles (redo_first; owner 12-04), then
    the newest answered puzzles of the PRIORITY_SERIES (priority_first), then
    the series to finish off (finish, finish_off_series(); owner 10-22: "Can we
    finish off series who has less than 200 unhinted puzzles first?"), then the
    recent tier (recent_first), then the bag-eligible tails (tails_first), then the partly hinted (partly_first), then the nearly-done and small series' puzzles
    (small_first), then
    /showcase/'s wanted, then each series' No 1,
    then each series' oldest few, then the notable-tagged; each set in queue
    order but the oldest, which go oldest first. The whole queue is re-sorted,
    so ids the caller appended (puzzles made eligible mid-run) take their
    date's place rather than the back. A puzzle that is not a cryptic
    (`style`) is pinned only by a lockout: round_robin keeps it last.
    The cold solves go behind every answered puzzle in this order: the recent ones (recent_first) as before, then those in
    `mostly` (solutions_wanted.mostly_ids: released with most of their answers already filed, so only the few blank lights
    are solved), then the rest in their order. A cold solve in `pending` (reread_pending(): another machine is about to
    file its printed answers) goes after the others, a `mostly` one excepted. A second solve (retry_row, none of `tried`)
    goes after every one of them. `judged` (burn_facts.Judged) has the lists made of the whole index, which `rows` is not then."""
    queue = newest_first(queue, rows)
    straight = {r["id"] for r in rows if r.get("style")}
    # The re-annotation tier is pinned by nothing but a lockout: promote(),
    # first_issues() and oldest_per_series() choose from `cryptic` only.
    import shape_queue
    relist = shape_queue.puzzle_ids()
    by_id = {r["id"]: r for r in rows}
    cryptic = [pid for pid in queue if pid not in straight
               and not (pid in relist and by_id.get(pid, {}).get("annotated"))]
    front = list(pinned)
    pinned = requested_first(queue, list(pinned), list(asked))
    asked_n = len(pinned) - len(set(pinned) - set(asked)) if asked else 0
    asked_end = len(pinned)
    # owner 12-04: the hinted puzzles with a live redo row go right behind the
    # cut-offs and requests, tails or not (a redo puzzle with many clues due
    # is no bag tail and used to wait behind every new puzzle).
    pinned = redo_first([pid for pid in queue if pid not in straight], pinned, rows)
    redo_end = len(pinned)
    pinned = priority_first(queue, pinned, rows, tried, judged and judged.whole["priority"])
    priority_end = len(pinned)
    # owner 10-22: "don't add the ones that we tried before or see unlikely to
    # work": only an answered puzzle with no annotate or solve failure on record
    # is lifted; the rest stay where the ordering below puts them.
    liftable = [pid for pid in cryptic if pid not in tried
                and by_id.get(pid, {}).get("hasSolutions")]
    pinned = small_first(liftable, pinned, rows, finish)
    base = len(pinned)
    pinned, recent_new = recent_first(
        [pid for pid in queue if pid not in straight], pinned, rows)
    cut = len(pinned)
    pinned = tails_first([pid for pid in queue if pid not in straight], pinned, rows)
    tails = len(pinned) - cut
    pinned = partly_first(cryptic, pinned, rows)
    partly = len(pinned) - cut - tails
    pinned = small_first(cryptic, pinned, rows, small)
    marks = [len(pinned)]
    pinned = promote(cryptic, pinned, wanted)
    marks.append(len(pinned))
    pinned = first_issues(cryptic, pinned)
    pinned = oldest_per_series(cryptic, pinned, rows, oldest=judged and judged.whole["oldest"])
    marks.append(len(pinned))
    pinned = promote(cryptic, pinned, tagged)
    marks.append(len(pinned))
    # Answered puzzles first (owner 10-21: "Should we do the ones with
    # solutions first"): one stable partition of the pins. Cold solves and
    # clues-only ones (cold solves fail ~86%) leave the head for the back of
    # the whole queue; lockout cut-offs and hand requests stay at the front.
    keep = set(front) | set(asked)
    cold = {pid for pid in pinned if pid not in keep and pid in by_id
            and not by_id[pid].get("hasSolutions")
            and (not by_id[pid].get("partial") or by_id[pid].get("modelPartial"))}
    kept = lambda n: sum(1 for pid in pinned[:n] if pid not in cold)
    stages = [kept(m) for m in marks]
    tails_k = kept(cut + tails) - kept(cut)
    partly_k = kept(cut + tails + partly) - kept(cut + tails)
    new_k = sum(1 for pid in pinned[base:base + recent_new] if pid not in cold)
    redo_k = sum(1 for pid in pinned[asked_end:redo_end] if pid not in cold)
    finish_k = sum(1 for pid in pinned[priority_end:base] if pid not in cold)
    priority_k = sum(1 for pid in pinned[redo_end:priority_end] if pid not in cold)
    recent_ids = set(pinned[base:base + recent_new])
    deferred = [pid for pid in pinned if pid in cold]
    pinned = [pid for pid in pinned if pid not in cold]
    # The round-robin rest gets the same partition: every cold or clues-only
    # puzzle goes behind every answered one, the formerly pinned ones first
    # (in pin order), then the rest in round-robin order.
    cold_rest = [pid for pid in queue if cold_row(by_id.get(pid), pid in keep) and pid not in cold]
    gone = cold | set(cold_rest)
    tail = deferred + cold_rest
    pending, mostly = set(pending), set(mostly)
    recent_t = [p for p in tail if p in recent_ids]
    mostly_t = [p for p in tail if p in mostly and p not in recent_ids]
    rest_t = [p for p in tail if p not in recent_ids and p not in mostly]
    tail = ([p for p in recent_t if p not in pending] + mostly_t + [p for p in rest_t if p not in pending]
            + [p for p in recent_t + rest_t if p in pending])
    again = {p for p in tail if retry_row(by_id[p]) and p not in tried}
    tail = [p for p in tail if p not in again] + [p for p in tail if p in again]
    queue = [pid for pid in queue if pid not in gone] + tail
    stages += [partly_k, asked_n, tails_k, new_k, redo_k, finish_k, priority_k]
    return queue, pinned, stages


#: The seconds best_effort always gives. The puzzles filed or repaired in the last hour are a few hundred
#: rows, seconds to make; with the soft deadline just past, 223 of 104,885 missing cost a re-plan its whole
#: showcase (12-23). The kill is minutes after the deadline, and an order is in hand by then (_early).
LEAST_EFFORT = 40

#: A queue of at most this many is about what the cloud takes at one filling (docs/cloud-workers.md: 7 batches of 40),
#: so which of them /showcase/ would pick or the indicator cover wants first changes nothing. Both read the whole
#: corpus for it, 5 of the 7 minutes a re-plan of 136 puzzles took with the cloud waiting for it (12-26).
FEW = 300


def best_effort(what, fn, empty, share):
    """fn(), or `empty` when its row cache is too cold to fill within `share`
    of the time left to CT_DEADLINE (tools/budget.py), or LEAST_EFFORT seconds
    where that is more: the re-plan then goes without it, and the rows made are stored, so a later re-plan has them.
    The head of the queue (lockout pins, the partly hinted, the small series)
    is read off the index alone, so a cold cache never holds it back."""
    import budget
    whole, left = os.environ.get("CT_DEADLINE"), budget.left()
    if left is not None:
        os.environ["CT_DEADLINE"] = str(time.time() + max(left * share, LEAST_EFFORT))
    try:
        return fn()
    except budget.Stopped:
        print(f"{what}: its row cache is cold, so this re-plan goes without it; "
              "the rows made are kept for the next", file=sys.stderr)
        return empty
    except FileNotFoundError as err:
        # A push replaying its commits takes new puzzle files off the disk for a moment.
        print(f"{what}: {err.filename} went while it was read (a push was replaying commits), "
              "so this re-plan goes without it", file=sys.stderr)
        return empty
    finally:
        if whole is not None:
            os.environ["CT_DEADLINE"] = whole


def cover_first(pinned):
    """The ids on stdin, each once, in head_of_queue()'s order with the
    indicator cover behind its pins: exactly the ids given, which is what
    pool_replan checks before taking the order. /showcase/'s wanted and the
    cover are best_effort(): each gets a share of the time to CT_DEADLINE.
    Both read rows of the whole corpus, so the order is written to
    $CT_PLAN_EARLY (_early) before the first and again before the second: a
    planner stopped at the limit then leaves an order to take. Neither is
    asked where it would change nothing (order_queue).
    The summary goes to stderr, which is the burn's log."""
    # fresh_rows, as --backlog's: off the run-start index a puzzle that gained
    # answers since reads as cold and is deferred
    rows = fresh_rows(index_rows())
    from puzzle_write import clue_index
    rows = rows + clues_only_rows({r["id"] for r in rows}, index=clue_index(edits=False))
    given =list(dict.fromkeys(sys.stdin.read().split()))
    if not given:
        print("cover-first: no ids on stdin: no plan", file=sys.stderr)
        return 3
    whole = order_queue(given, pinned, rows, tagged_puzzles(), tried_before(), best_effort("reread pending", reread_pending, set(), 0.4))
    if whole is None:
        return 4
    print("\n".join(whole), flush=True)
    return 0


def lead_order(given, pinned, rows, wanted=(), tagged=(), tried=(), pending=(), judged=None):
    """head_of_queue()'s order of `given`, off the rows and the small lists beside them: no puzzle file is read."""
    from solutions_wanted import mostly_ids
    return head_of_queue(given, pinned, rows, wanted, tagged, small_series(), requested(rows), finish_off_series(), tried,
                         pending, mostly_ids(), judged)


def order_queue(given, pinned, rows, tagged=(), tried=(), pending=(), judged=None):
    """The ids `given` in cover_first()'s order, each once, None when it is no order at all (all_given). /showcase/'s
    picks and the indicator cover are asked for where they change what is next: not of a queue of FEW or less, nor when
    FEW puzzles go ahead of both, nor when no more than FEW answered ones are left for them to order. Both read rows of
    the whole corpus, and until 12-27 took up to 8 minutes of a re-plan and were stopped short, for a queue whose 697
    first puzzles they do not touch. `judged` (burn_facts.Judged): a runner has made both."""
    import indicator_cover
    small, finish, cut = small_series(), finish_off_series(), len(pinned)
    first = lead_order(given, pinned, rows, (), tagged, tried, pending, judged)
    _early(all_given(given, indicator_cover.order(first[0], {}, {}, first[1])[0]))
    rows_by, front = {r["id"]: r for r in rows}, set(first[1])
    ahead = first[2][0]
    behind = sum(1 for p in first[0] if not cold_row(rows_by.get(p), p in front)) - ahead
    few = len(given) <= FEW or ahead >= FEW or behind <= FEW
    wanted = set() if few else set(judged.whole["wanted"]) if judged is not None else best_effort("showcase", showcase_wanted, set(), 0.4)

    def lead(wanted):
        return lead_order(given, pinned, rows, wanted, tagged, tried, pending, judged)
    queue, pinned, n = lead(wanted) if wanted else first
    print(f"requested: {n[5]} queued puzzles on tools/data/burn_requests.json go first"
          + (f" ({', '.join(pinned[cut:cut + n[5]])})" if n[5] else ""), file=sys.stderr)
    print(f"redo: {n[8]} queued hinted puzzles with a live shape-list row go next "
          "(redone before any new hint)", file=sys.stderr)
    print(f"priority: {n[10]} queued puzzles of {', '.join(PRIORITY_SERIES) or 'none'} "
          f"(their newest answered) go first", file=sys.stderr)
    print(f"finish off: {n[9]} queued puzzles of {', '.join(finish) or 'none'} (under {FINISH_OFF} "
          f"unhinted each) go first", file=sys.stderr)
    print(f"recent: {n[7]} queued never-annotated puzzles dated in the last year go first",
          file=sys.stderr)
    cut += n[5] + n[7] + n[8] + n[9] + n[10]
    print(f"tails: {n[6]} queued puzzles with a few clues due go first (bagged)",
          file=sys.stderr)
    print(f"partly hinted: {n[4]} queued puzzles with some clues hinted go first",
          file=sys.stderr)
    print(f"nearly-done and small series: {n[0] - cut - n[6] - n[4]} queued puzzles of {', '.join(small) or 'none'} go first",
          file=sys.stderr)
    print(f"showcase: {n[1] - n[0]} queued puzzles /showcase/ wants go first",
          file=sys.stderr)
    print(f"tagged: {n[3] - n[2]} queued puzzles with a notable tag go first",
          file=sys.stderr)
    # Cold solves stay behind every answered puzzle: the cover
    # reorders only the answered part, the cold tail is appended as is.
    by_id, held = {r["id"]: r for r in rows}, set(pinned)
    cold_tail = [p for p in queue if cold_row(by_id.get(p), p in held)]
    gone = set(cold_tail)
    queue = [p for p in queue if p not in gone]
    print(f"answered first: {len(cold_tail)} cold or clues-only puzzles go behind "
          f"the other {len(queue)}", file=sys.stderr)
    uncovered = indicator_cover.order(queue, {}, {}, pinned)[0]
    _early(all_given(given, uncovered + cold_tail))
    ordered, picks, weight = (uncovered, [], {}) if few else indicator_cover.plan_judged(
        queue, pinned, judged.whole["unlinked"], judged.facts) if judged is not None else best_effort(
        "indicator cover", lambda: indicator_cover.plan(queue, pinned), (uncovered, [], {}), 1.0)
    reached = set().union(*(m for _, m in picks))
    head = ", ".join(f"{pid} ({len(m)})" for pid, m in picks[:4])
    print(f"indicator cover: {len(picks)} puzzles reach {len(reached)} of {len(weight)} "
          f"unlinked indicators" + (f"; next {head}" if picks else "")
          + (f" (not asked, nor /showcase/: of {len(given)} queued {ahead} go ahead of them, and {behind} are theirs to order)"
             if few else ""), file=sys.stderr)
    return all_given(given, ordered + cold_tail)


def replan(prefix, pinned):
    """The burn's re-plan (tools/prereset_backfill.sh pool_replan), all of it in this one process: until 12-27 it was
    four, each reading the index and the ledgers again, and a stalled disk made that ten minutes for 20 s of work.
    The files, as tools/burn_pool.py names them:

        in      the queue, read; written again at the end as what `out` is an order of
        held    what is queued or runs already; none at a start, when the queue is the backlog as just read
        early   an order of the queue as it was given, written first, off the rows on record: with it a planner may be
                stopped at any moment and the queue is still re-ordered. Written again once the backlog is read, with
                `in` and `new`, so from there a stopped planner has the new ids join too
        new, wait, out  what joins, what leaves, and the order, written last and together

    A step that fails or runs out of time costs its own part: no new id joins, or none leaves, or the order is the early
    one. No puzzle file is read for its row: one changed since read_changed last ran joins at a later plan. Exits 75
    when it is out of time with no order but the early one.

    What it asks of the puzzle files a GitHub runner has read (tools/burn_facts.py), so none is opened here but one
    changed here and not yet on master. Only with no such file at hand, or an old one, are they read here."""
    import contextlib

    import burn_facts
    import failed_inputs
    import index_store
    import puzzle_paths
    import shape_queue

    def file(name):
        return Path(f"{prefix}.{name}")
    given, stages, since = list(dict.fromkeys(file("in").read_text(encoding="utf-8").split())), [], time.time()
    if not given:
        print("re-plan: no ids given: no plan", file=sys.stderr)
        return 3

    @contextlib.contextmanager
    def stage(name):
        """Said as it ends, for a planner that is stopped after, and with the others at the end: the seconds it took and
        those it worked, the rest of which it waited for the machine."""
        began, worked = time.time(), time.process_time()
        yield
        stages.append(f"{name} {time.time() - began:.0f}s ({time.process_time() - worked:.0f}s work, {_peak_mb()} MB by then)")
        print(f"re-plan stage: {stages[-1]}", file=sys.stderr, flush=True)

    def attempt(what, fn, empty, share):
        try:
            return best_effort(what, fn, empty, share)
        except Exception as err:
            print(f"re-plan: {what} failed ({err!r}), so this re-plan goes without it", file=sys.stderr)
            return empty
    try:
        with shape_queue.steady(), puzzle_paths.listed_once():
            with stage("early order"):
                judged = attempt("the runner's file", burn_facts.at_hand, None, 0.4)
                # For the burn's line on this plan (pool_replan).
                file("by").write_text("home's own reading" if judged is None else "the runner's file", encoding="utf-8")
                if judged is None:
                    listed = index_store.listed_rows(INDEX)
                    on_record = rows_on_record(listed)
                else:
                    print(f"re-plan: by the runner's file of {judged.age() / 60:.0f} min ago: {len(judged.facts)} puzzles, "
                          "none of which is opened here", file=sys.stderr)
                    listed = on_record = judged.rows() + judged.held() + list(index_rows_of(judged.lacks(given)).values())
                tagged = notable_tags(listed)
                first = order_early(given, pinned, on_record, tagged, failed_inputs.last_skipped(), judged)
                json_merge.write_atomic(file("early"), "".join(f"{i}\n" for i in first), sync=False)
        os.environ.pop("CT_PLAN_EARLY", None)   # a later order holds other ids than `in` does until the end
        prune_redo_list()   # before the list is held again below
        with shape_queue.steady(), puzzle_paths.listed_once():
            unread, done = set(), set()
            with stage("changed puzzles listed"):
                if judged is not None:   # `given` is in `held` too, but at a start
                    mine = set(given) | (set(file("held").read_text(encoding="utf-8").split()) if file("held").exists() else set())
                    attempt("puzzles changed here", lambda: judged.settle(mine), None, 0.4)
                    done = attempt("finished puzzles", lambda: judged.finished(given), set(), 0.4) - set(pinned)
                else:
                    done = attempt("renamed puzzles", lambda: renamed_away(given), set(), 0.4) - set(pinned)
                if done:
                    print(f"re-plan: {len(done)} queued puzzles are hinted, renamed or gone, and leave the queue: "
                          f"{' '.join(sorted(done))}", file=sys.stderr)
                fresh = judged.rows() + list(attempt("queued puzzles the runner's file lacks", lambda: fresh_rows_of(
                    [i for i in judged.lacks(given) if i not in done]), {}, 0.4).values()) if judged is not None else attempt("changed puzzles", lambda: fresh_rows(listed, unread=unread, look=False), None, 0.4)
                rows = on_record if fresh is None else fresh
                if unread:
                    print(f"re-plan: {len(unread)} changed puzzles are not read yet and join at a later one", file=sys.stderr)
            with stage("failures on record"):
                blocked = attempt("failures on record", lambda: failed_inputs.skipped_all(failed_inputs.load()), None, 0.4)
            new, held = [], []
            with stage("backlog"):
                if blocked and fresh is not None and file("held").exists():
                    known = frozenset(file("held").read_text(encoding="utf-8").split())
                    ids, held = attempt("backlog", lambda: plan_backlog(
                        " ".join(blocked["annotate"]), " ".join(blocked["solve"]), rows, known, judged=judged), ([], []), 0.6)
                    new = [i for i in dict.fromkeys(ids) if i not in known and i not in unread]
            if judged is not None:
                held = judged.held()   # the queue holds such ones too, whatever became of the backlog
            given = list(dict.fromkeys([*given, *new]))
            if new:
                # `early` last: a planner stopped between the three leaves an order that is not of `in`, which is refused.
                first = order_early(given, pinned, rows + held, tagged, failed_inputs.last_skipped(), judged)
                for name, ids in (("new", new), ("in", given), ("early", first)):
                    json_merge.write_atomic(file(name), "".join(f"{i}\n" for i in ids), sync=False)
            with stage("waiting on a reread"):
                wait = attempt("waiting on a reread", lambda: leaving(
                    [i for i in given if i not in done], pinned, rows + held, judged and judged.may_change), [], 0.5)
            wait = [*wait, *(i for i in given if i in done)]
            gone = set(wait)
            given = [i for i in given if i not in gone]
            with stage("order"):
                tried = {i for ids in (blocked or {}).values() for i in ids}
                order = order_queue(given, pinned, rows + held, tagged, tried,
                                    attempt("reread pending", reread_pending, set(), 0.4), judged) if given else []
    finally:
        stages.append(f"peak {_peak_mb()} MB")
        print(f"re-plan stages: {', '.join(stages)}; {time.time() - since:.0f}s in all", file=sys.stderr, flush=True)
    if order is None:
        return 4
    file("early").unlink(missing_ok=True)   # an order of what `in` held until now
    for name, ids in (("new", new), ("wait", wait), ("in", given), ("out", order)):
        json_merge.write_atomic(file(name), "".join(f"{i}\n" for i in ids), sync=False)
    return 0


def renamed_away(ids):
    """Those of `ids` that tools/data/renamed_ids.json gives another id, with no file under the old one in HEAD: they cannot
    be solved, and as rows they made the renamed puzzle a copy of itself (12-27: seven Guardians, queued as canberra-8207..).
    HEAD is asked, not the tree: the burn's still had the old files, which its move to master had left behind."""
    import burn_facts
    import clues_only
    import puzzle_paths
    import renamed_ids
    now = renamed_ids.read(REPO / "tools" / "data" / "renamed_ids.json")
    ids = [i for i in ids if i in now]
    names = {i: Path(p).resolve().relative_to(REPO) for i in ids if (p := puzzle_paths.find_listed(i) or clues_only.find(i))}
    held = {i for i, blob in zip(names, burn_facts._blobs([f"HEAD:{n}" for n in names.values()]), strict=True) if blob}
    return set(ids) - held


def order_early(given, pinned, rows, tagged, tried, judged=None):
    """replan()'s first order, of exactly the ids `given`."""
    import indicator_cover
    queue, front, _ = lead_order(given, pinned, rows, (), tagged, tried, judged=judged)
    return all_given(given, indicator_cover.order(queue, {}, {}, front)[0])


def leaving(given, pinned, rows, change=None):
    """waiting_ids() of `given`, off the rows in hand; an id none of them names is looked at by itself (cold_rows)."""
    import failed_inputs
    wanted = set(given)
    rows = cold_rows(given, {r["id"]: r for r in rows if r["id"] in wanted})
    solve = solve_held_out(rows)
    cold = cold_hold(rows, (), solve)
    return waiting_ids(given, pinned, cold=cold, free=cold_let_go(rows, cold, solve), full=failed_inputs.full_held(given), change=change)


def _peak_mb():
    import resource
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024


def all_given(given, ordered):
    """`ordered` with exactly the ids given: one lost on the way (a truncated
    order) goes last rather than making pool_replan discard the whole plan, and
    an order short of half of them is no plan at all (None)."""
    seen = set(ordered)
    lost = [p for p in given if p not in seen]
    if lost:
        print(f"cover-first: {len(lost)} of {len(given)} ids lost in planning, put last",
              file=sys.stderr)
    return None if len(lost) * 2 > len(given) else ordered + lost


def _early(ordered):
    """Write `ordered` whole to $CT_PLAN_EARLY, when set: what pool_replan takes if this process is stopped."""
    path = os.environ.get("CT_PLAN_EARLY")
    if path and ordered:
        json_merge.write_atomic(path, "\n".join(ordered) + "\n", sync=False)


def waiting_ids(given, pinned=(), asked=None, sources=None, cold=(), free=(), full=(), read=held_puzzle, change=None):
    """The ids of `given` (in order, once each) the burn's re-plan takes off its queue: still waiting on a solution
    reread (reread_waiting), or `cold`: lacking answers while cold solves are held (cold_hold). A cold solve let go (`free`, cold_let_go) waits on no reread. The lockout
    cut-offs and resumed runs (`pinned`) and the hand requests (`asked`, else requested()) stay, but a hand request
    held from everything (`full`, failed_inputs.full_held) goes too, as backlog() leaves it out. The rereads
    return through --backlog once their edition has been read; a held cold solve when the hold lifts for it."""
    given = list(dict.fromkeys(given))
    asked = set(requested([]) if asked is None else asked) | set(pinned)
    gone = reread_waiting([{"id": i} for i in given], asked, sources, read, change) - set(free) | (set(cold) - asked) | (set(full) - set(pinned))
    return [i for i in given if i in gone]


REREAD_PENDING_MAX_AGE = 6 * 3600
REREAD_PENDING_WAIT = 5


def reread_pending(path=None, now=None):
    """The ids in reread_pending.txt on the media share (CT_REREAD_PENDING overrides the path): puzzles another
    machine is about to file printed answers for, so a cold solve of one is wasted. Empty when the file is
    missing, unreadable, over REREAD_PENDING_MAX_AGE old, or the share is down or does not answer within
    REREAD_PENDING_WAIT seconds (read in a thread: a hung CIFS mount cannot be interrupted). One read a pass."""
    import threading
    import downloads
    path = path or os.environ.get("CT_REREAD_PENDING")
    if not path:
        if downloads.share_unreachable():
            return set()
        path = str(downloads.page_folder(downloads.ROOT / "reread_pending.txt"))
    out = []

    def read():
        try:
            if (now or time.time()) - os.stat(path).st_mtime <= REREAD_PENDING_MAX_AGE:
                out.append(set(Path(path).read_text(encoding="utf-8").split()))
        except (OSError, ValueError):
            pass

    worker = threading.Thread(target=read, daemon=True)
    worker.start()
    worker.join(REREAD_PENDING_WAIT)
    return out[0] if out else set()


def media_held(pid):
    """Whether filing `pid`'s answers needs the media disk's blog posts while the disk is
    missing or its share does not answer: the burn takes other work and picks the puzzle up
    once the disk is back."""
    import corroborate
    import downloads
    return corroborate.needs_posts(pid) and (downloads.share_unreachable() or downloads.disk_missing())


#: The most files one second_look_ids call reads. Ids found to have nothing left to look at
#: are written to second_look.scanned_path(), so the next call goes on past them instead of
#: reading the same newest rows again: a sweep of every row takes a few dozen calls.
SECOND_LOOK_SCAN = 4000


def second_look_ids(limit, rows=None, scan=SECOND_LOOK_SCAN, skip=(), index_path=INDEX):
    """Up to `limit` ids for the second look's sweep of published puzzles
    (tools/second_look.py, puzzle_worker.sh worker_lane_job): a cold solve (the
    index's solutionsUnofficial), answered and annotated, whose file still has a
    cryptic or double-definition light not looked at, newest first. `skip` are ids
    the caller has in hand (in flight, failed). An id whose file has no such light
    is remembered (second_look.scanned_path()) and never read again; at most `scan`
    files are read a call. No index to read is an error, not an empty list."""
    return [pid for pid, _ in second_look_lights(limit, rows, scan, skip, index_path)]


def second_look_bags(count, size=None, rows=None, scan=SECOND_LOOK_SCAN, skip=(), index_path=INDEX):
    """Up to `count` bags of ids for the sweep, newest first, each filled until it
    holds `size` lights (second_look.BAG_LIGHTS) or the candidates run out: one
    `claude` call looks at a whole bag. The last bag may be short; a puzzle is
    never split, so a bag may run a few lights over."""
    import second_look
    size = size or second_look.BAG_LIGHTS
    bags, cur, held = [], [], 0
    for pid, n in second_look_lights(10 ** 9, rows, scan, skip, index_path, lights=count * size):
        cur.append(pid)
        held += n
        if held >= size:
            bags.append(cur)
            cur, held = [], 0
    if cur:
        bags.append(cur)
    return bags[:count]


def second_look_lights(limit, rows, scan, skip, index_path, lights=float("inf")):
    """[(id, definition lights left)], at most `limit` ids and until `lights` are
    held, for second_look_ids and second_look_bags."""
    import second_look
    from fetch_puzzle import resolve_puzzle
    from puzzle_io import read_puzzle_file
    if rows is None:
        import index_store
        try:
            rows = index_store.all_rows(index_path)
        except (OSError, ValueError):
            rows = []
        if not rows:
            raise SystemExit(f"prereset_plan: no puzzle index at {index_path} (missing, unreadable or empty): "
                             "the second look has no puzzles to pick from")
    try:
        done = set(second_look.scanned_path().read_text(encoding="utf-8").split())
    except OSError:
        done = set()
    import failed_inputs
    from puzzle_io import takes_no_hints
    skip = set(skip) | done | failed_inputs.full_held()
    rows = sorted((r for r in rows if r.get("annotated") and r.get("hasSolutions")
                   and r.get("solutionsUnofficial") and not takes_no_hints(r) and r["id"] not in skip),
                  key=lambda r: r.get("date") or "", reverse=True)
    out, empty, held = [], [], 0
    for r in rows[:scan]:
        if len(out) >= limit or held >= lights:
            break
        try:
            n = len(second_look.definition_lights(read_puzzle_file(resolve_puzzle(r["id"]))))
            if n:
                out.append((r["id"], n))
                held += n
            else:
                empty.append(r["id"])
        except (OSError, ValueError, KeyError, SystemExit):
            continue
    if empty:
        try:
            with open(second_look.scanned_path(), "a", encoding="utf-8") as f:
                f.write("\n".join(empty) + "\n")
        except OSError:
            pass
    return out


def plan_command():
    """--backlog, --waiting or --cover-first: the exit status."""
    if "--waiting" in sys.argv:  # ids on stdin -> those waiting on a reread; argv after it: ids that stay (pins)
        pins = sys.argv[sys.argv.index("--waiting") + 1:]
        given = sys.stdin.read().split()
        for pid in leaving(given, " ".join(pins).split(), fresh_rows_of(given).values()):
            print(pid)
        return 0
    if "--cover-first" in sys.argv:
        at = sys.argv.index("--cover-first")
        return cover_first(" ".join(sys.argv[at + 1:]).split())
    at = sys.argv.index("--backlog")
    args = sys.argv[at + 1:] + ["", ""]
    return print_backlog(args[0], args[1])


def nightly_annotate(limit, blocked, keyed_recent, today=None):
    """(fresh, older, keyed): the nightly's annotation queue (tools/daily_update.sh), over puzzles/index.json
    under the current directory, leaving out `blocked` (failed on their current inputs) and the puzzles that take
    no hints (puzzle_io.takes_no_hints). IDs, not numbers: an id is
    what every step names and what tools/puzzle_paths.py finds a file by, and two papers can share a number.

    fresh: dated in the last two days or in `keyed_recent` (tools/daily_units.py keyed --recent), newest first,
    never cut. older: at most `limit` of the rest: the priority series (priority_ids, the burn's order too), then
    the small series nearest to fully hinted (small_series, likewise), then a series' first puzzle, then a partly
    annotated one, which costs only its missing clues; a puzzle that is not a cryptic (`style`,
    tools/puzzle_style.py) goes last. This is not head_of_queue()'s order, and need not be. keyed: the
    keyed_recent puzzles in fresh only because their answers just landed."""
    import index_store
    from puzzle_io import takes_no_hints
    listed = index_store.listed_rows("puzzles/index.json")
    cutoff = (today or dt.date.today()) - dt.timedelta(days=2)
    todo = sorted(((series.puzzle_day(p) or dt.date.min, p["id"]) for p in listed
                   if not p["annotated"] and p.get("hasSolutions") and not takes_no_hints(p)
                   and not p.get("awaitsPreamble") and p["id"] not in blocked), reverse=True)
    fresh = [i for d, i in todo if d >= cutoff or i in keyed_recent]
    small = small_series()
    prio = priority_ids(listed)
    series_of = {p["id"]: p.get("series") for p in listed}
    straight = {p["id"] for p in listed if p.get("style")}
    partial = {p["id"]: p["unannotated"] for p in listed if p.get("unannotated")}

    def rank(i):
        return small.index(series_of[i]) if series_of[i] in small else len(small)

    older = sorted((i for _, i in todo if i not in fresh),
                   key=lambda i: (i in straight, prio.index(i) if i in prio else len(prio), rank(i),
                                  not series.is_first_issue(i), i not in partial, partial.get(i, 0)))
    return fresh, older[:limit], [i for d, i in todo if d < cutoff and i in keyed_recent]


def nightly_solve(limit, tried, today=None):
    """At most `limit` answerless puzzles for the nightly to solve and annotate, over puzzles/index.json and
    clues_only/ under the current directory (the same tree), leaving out `tried` (failed on their current inputs).

    A puzzle with too little clue text is not queued, only named on stderr: a grid nobody can read is not a solve
    a model can fail, the fix is fetching the clues again, and queued it would be the newest answerless puzzle every
    night. The line is puzzle_io.cold_solvable, which the burn's queue shares. A puzzle keyed from a blog's
    write-up is neither queued nor named: its blank light is the blog parser's to mend. A partial key
    (solutions.partial, the lights the blog left out on purpose) is queued, and the solve fills only those lights.

    Order: the last two days first (a prize puzzle withholds its key for a week), then the small series
    (small_series), then a series' first puzzle, newest first. Puzzles held as their clues alone
    (tools/clues_only.py) are solved here too, those a builder can promote; dateless reprints, they go last within
    their series' place. A puzzle that is not a cryptic (`style`) goes behind those, and a second solve (retry_row) last
    of all; one hinted whole is offered only if a solve may be asked for its blank light (hinted_retries, as backlog)."""
    import clues_only
    import index_store
    from puzzle_write import clue_index
    from puzzle_io import cold_solvable, takes_no_hints
    listed = index_store.listed_rows("puzzles/index.json")
    unsolved_ids = {p["id"] for p in listed if not p.get("hasSolutions") and not takes_no_hints(p)}
    readable = {}  # id -> (present, total), only for puzzles the index flags
    unsolvable = set()
    for p in listed:
        if p["id"] in unsolved_ids and not cold_solvable(p):
            unsolvable.add(p["id"])
            if not p.get("writeupKeyed"):
                readable[p["id"]] = (p["clues"]["present"], p["clues"]["total"])
    if readable:
        print("not queued for a cold solve, too little clue text to read: "
              + ", ".join(f"{i} ({readable[i][0]}/{readable[i][1]} clues)"
                          for i in sorted(readable)), file=sys.stderr)
    small = small_series()
    # Cold solves are held (cold_hold, the burn's own gate): only the hand requests and the puzzles
    # solutions_wanted.released lets go are offered.
    by_id = {p["id"]: p for p in listed}
    records = held_rows_cached(Path("clues_only"))

    def is_copy(pid):
        # Clues that are a held puzzle's: its solve would be refused at filing. The question reads the clue index of
        # the whole corpus off the disk, so it is asked of the few the order below reaches, not of every record held.
        return clues_only.copy_of(clues_only.read(pid, Path("clues_only")), clue_index()) is not None

    unsolved_rows = [by_id[i] for i in unsolved_ids]
    asked = set(requested([]))
    # re-evaluates the release when the last evaluation is RELEASE_EVERY old
    refresh_release(lambda: [r for r in unsolved_rows + [c for c in records if not is_copy(c["id"])]
                             if r["id"] not in asked])
    tried = set(tried) | cold_hold(unsolved_rows + records, asked)
    cutoff = (today or dt.date.today()) - dt.timedelta(days=2)
    straight = {p["id"] for p in listed if p.get("style")}
    second = {p["id"] for p in listed if retry_row(p)}
    tried |= {p["id"] for p in listed if p.get("annotated") and p["id"] in second} - hinted_retries(listed)

    def key(name, day, pid):
        return (pid not in second, pid not in straight, day >= cutoff, -(small.index(name) if name in small else len(small)),
                series.is_first_issue(pid), day, pid)

    todo = sorted([(key(p.get("series"), series.puzzle_day(p) or dt.date.min, p["id"]), False)
                   for p in listed
                   if p["id"] in unsolved_ids and p["id"] not in unsolvable
                   and not p.get("awaitsPreamble")
                   and p["id"] not in tried]
                  + [(key(r.get("series"), dt.date.min, r["id"]), True) for r in records
                     if r["id"] not in tried], reverse=True)
    chosen = []
    for (*_, pid), clues_alone in todo:
        if len(chosen) == limit:
            break
        if not (clues_alone and is_copy(pid)):
            chosen.append(pid)
    return chosen


def nightly_pick(argv):
    """`annotate MAX BLOCKED KEYED_RECENT` prints three lines (fresh, older, keyed); `solve MAX BLOCKED` prints
    one. The id lists are space- or newline-separated."""
    if argv[0] == "annotate":
        limit, blocked, keyed = argv[1:]
        for ids in nightly_annotate(int(limit), set(blocked.split()), set(keyed.split())):
            print(" ".join(ids))
    else:
        limit, tried = argv[1:]
        print(" ".join(nightly_solve(int(limit), set(tried.split()))))
    return 0


def in_time(command):
    """command()'s exit status, 75 for one that met its deadline outside best_effort. budget.stop's own status is 0,
    a pass whose next run goes on where it stopped; a plan stopped there has printed nothing, and an empty answer with
    status 0 read as a plan that had lost every id it was given (12-27: 1,831 of 1,831)."""
    import budget
    try:
        return command()
    except budget.Stopped:
        return 75


def main():
    if "--nightly-pick" in sys.argv:
        return nightly_pick(sys.argv[sys.argv.index("--nightly-pick") + 1:])
    if "--second-look" in sys.argv:
        at = sys.argv.index("--second-look")
        # --second-look N [ID ...]: the ids after N are skipped (in flight, failed)
        if "--bags" in sys.argv:
            # --bags: N bags of ids, one a line, each of about BAG_LIGHTS lights
            rest = [a for a in sys.argv[at + 2:] if a != "--bags"]
            for bag in second_look_bags(int(sys.argv[at + 1]), skip=rest):
                print(" ".join(bag))
            return 0
        print(" ".join(second_look_ids(int(sys.argv[at + 1]) if at + 1 < len(sys.argv) else 20,
                                       skip=sys.argv[at + 2:])))
        return 0
    if "--replan" in sys.argv:   # --replan PREFIX ["PINNED"]
        import puzzle_paths
        puzzle_paths.hold_snapshot()
        prefix, *pins = sys.argv[sys.argv.index("--replan") + 1:]
        return in_time(lambda: replan(prefix, " ".join(pins).split()))
    if "--read-changed" in sys.argv:   # --read-changed JOINED [QUEUED JOINING]
        import puzzle_paths
        puzzle_paths.hold_snapshot()
        with puzzle_paths.listed_once():
            joined, *more = sys.argv[sys.argv.index("--read-changed") + 1:]
            return in_time(lambda: read_changed(joined, **dict(zip(("queued", "joining"), more, strict=False)),
                                                give_way=facts_came()))
    if "--cover-first" in sys.argv or "--backlog" in sys.argv or "--waiting" in sys.argv:
        # one plan lists the corpus once: each row map asks the same listing
        import puzzle_paths
        import shape_queue
        puzzle_paths.hold_snapshot()
        _lock = single_instance_lock() if "--backlog" in sys.argv else None  # held until the process exits
        if "--waiting" not in sys.argv:
            prune_redo_list()
        # ... and holds the redo list as it then is: it is asked after each queued puzzle, and each
        # ask stats every shard (249: over two minutes of a re-plan's ten, 12-23). So with the folders.
        with shape_queue.steady(), puzzle_paths.listed_once():
            return in_time(plan_command)
    if "--cold-held-many" in sys.argv:  # ids on stdin -> those the burn starts no cold solve of now
        for pid in cold_held_many(sys.stdin.read().split()):
            print(pid)
        return 0
    if "--cold-held" in sys.argv:  # exit 0: the burn starts no cold solve of this id now
        return 0 if cold_held_id(sys.argv[sys.argv.index("--cold-held") + 1]) else 1
    if "--rush" in sys.argv:
        rest = sys.argv[sys.argv.index("--rush") + 1:]
        return burn_pace.set_rush(rest[0] if rest and not rest[0].startswith("-") else None)
    if "--resets" in sys.argv:
        return burn_pace.show_resets()
    if "--resets-left" in sys.argv:
        rest = sys.argv[sys.argv.index("--resets-left") + 1:]
        return burn_pace.set_resets_left(rest[0] if rest else None)
    if "--refresh-bridge-mean" in sys.argv:
        rest = sys.argv[sys.argv.index("--refresh-bridge-mean") + 1:]
        return burn_pace.refresh_bridge_mean(rest[0] if rest else gitio.live_checkout(REPO))
    if "--refresh-spend" in sys.argv:
        return burn_pace.refresh_spend()
    if "--fill-by" in sys.argv:
        rest = sys.argv[sys.argv.index("--fill-by") + 1:]
        return burn_pace.set_fill_by(rest[0] if rest else "")
    if "--natural-only" in sys.argv:
        rest = sys.argv[sys.argv.index("--natural-only") + 1:]
        return burn_pace.set_natural_only(rest[0] if rest and not rest[0].startswith("-") else None)
    if "--weekly" in sys.argv:  # the only mode now; kept for old callers
        return 0
    if "--media-held" in sys.argv:
        return 0 if media_held(sys.argv[sys.argv.index("--media-held") + 1]) else 1
    if "--unsolved" in sys.argv:
        return 0 if unsolved(sys.argv[sys.argv.index("--unsolved") + 1]) else 1
    if "--why" in sys.argv:  # the cap behind the last width, for the burn's pause line
        try:
            home = gitio.live_checkout(REPO)
            print(json.loads((home / mem_gate.BURN_STATE).read_text()).get("why") or "")
        except (OSError, ValueError):
            print("")
        return 0
    if "--deadline" in sys.argv:  # EPOCH as the burn's log prints it, on the machine's own clock
        print(time.strftime("%a %H:%M", time.localtime(int(sys.argv[sys.argv.index("--deadline") + 1]))))
        return 0
    if "--width" in sys.argv:
        at = sys.argv.index("--width")
        w, pace = burn_pace.widths(sys.argv[at + 1] if at + 1 < len(sys.argv) else None,
                         0 if "--may-pause" in sys.argv else 1)
        print(w if pace is None else f"{w} {pace}")
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    sys.exit(main())
