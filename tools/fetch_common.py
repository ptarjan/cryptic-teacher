"""What the daily site fetchers share, written once.

The command line, the --latest exit code, filing one puzzle over what is held,
the walk along a run of numbers or dates, and the nightly re-ask for answers.
Each fetcher keeps only what differs: how one puzzle is fetched and read
(convert), where it is held, what its source's floor is, and what "answers
arrived" means for one puzzle. Pacing and retries per host are
tools/http_fetch.py's.

The fetchers hand their own functions in, rather than this module importing
them, so the names a test patches on a fetcher (fetch_number, puzzle_files,
reindex) are still the ones called here. fetch_puzzle.py imports this module,
so its helpers are imported where they are used.

What is NOT here, and why. Finding the newest: every paper has its own idea of
it (the Guardian fills gaps across five series, the Globe asks a date picker,
Metro has one URL). Metro's Wayback walk counts captures, not keys. The
Telegraph's --holes walk stops on a wall-clock budget and exits by why its
puzzles failed. The Times feed's walk is a search along a chain of ids. Each
convert() reads a different source format.
"""

import time
import urllib.error
from datetime import date, timedelta

import provenance

# ---------- the command line ----------


def command_line(argv, doc, latest, commands, otherwise):
    """argv[0] picks what runs; nothing, -h or --help prints `doc`.

    `latest()` returns --latest's exit code. Each of `commands` (name ->
    function of the arguments after it) and `otherwise` (the whole argv: a date,
    or nothing this fetcher knows) exits 0 unless it raises."""
    if not argv or argv[0] in ("-h", "--help"):
        print(doc)
        return 0
    if argv[0] == "--latest":
        return latest()
    if argv[0] in commands:
        commands[argv[0]](argv[1:])
    else:
        otherwise(argv)
    return 0


def count(rest, default):
    """The N of `--backfill [N]` and its like."""
    return int(rest[0]) if rest else default


def report_latest(puzzle):
    """The --latest contract the workflow and daily_update.sh read: exit 3 for
    nothing new, else the new puzzle's id on its own line.

    No reindex: recording one puzzle must not cost a whole-corpus pass (it ran a
    daily unit past its limit). The filers do not reindex; the index is
    untracked and rebuilt when the next unit's tree starts (ct_generated)."""
    if not puzzle:
        return 3
    print(puzzle["id"])
    return 0


# ---------- one puzzle ----------


def span(text):
    """"3-9" -> (3, 9), "7" -> (7, 7): the 1-based cell spans Crossword Compiler
    XML, the Observer and the Telegraph bucket write."""
    lo, _, hi = str(text).partition("-")
    return int(lo), int(hi or lo)


def save(puzzle, path, generator, note=""):
    """File a fetched puzzle at `path`, carrying our annotations across from the
    file already there, and say which it was (then `note`). Returns the puzzle."""
    from puzzle_write import merge_annotations, write_puzzle_file
    from puzzle_io import read_puzzle_file
    is_new = not path.exists()
    if not is_new:
        merge_annotations(puzzle, read_puzzle_file(path))
    write_puzzle_file(path, puzzle, generator=generator)
    print(("fetched " if is_new else "refreshed ") + puzzle["id"] + note)
    return puzzle


# ---------- walking a run of numbers or dates ----------


def numbers_in(files, series):
    """Every number of `series` among `files`, read off the file names
    ("cyclops-412.json" is 412), sorted."""
    prefix = f"{series}-"
    return sorted(int(p.stem[len(prefix):]) for p in files
                  if p.stem.startswith(prefix) and p.stem[len(prefix):].isdigit())


def older(oldest, count, floor=1):
    """The `count` numbers below `oldest`, newest first, never below `floor`."""
    return range(oldest - 1, max(oldest - 1 - count, floor - 1), -1)


def days_back(n, end=None, fmt="%y%m%d"):
    """The `n` days ending at `end` (today), newest first, as date keys."""
    end = end or date.today()
    return [(end - timedelta(days=i)).strftime(fmt) for i in range(n)]


def walk(keys, held, fetch, what="backfill", finish=None, stop_statuses=(), pause=1,
         summary=None, explain=None):
    """Fetch each key (a puzzle number, or a feed's date) in turn, reporting what
    fails without stopping. Returns how many arrived.

    `held(key)` true means it is on disk and nothing is asked; a feed that only
    says what a day holds once asked passes None, and its `fetch(key)` returns
    False for one there is nothing to file from. A paper's numbers are
    sequential but not gapless, so a 404 is normal. An HTTP status in
    `stop_statuses` is not: the fetch has already backed off through its own
    retries, so recording a gap would bake a lie into the archive, and the walk
    stops instead. `finish` runs once at the end, stopped or not, if anything
    arrived (it rebuilds the index, and nothing new leaves that as it was). `pause`
    seconds after each key asked for, 0 where tools/http_fetch.py paces the
    host. `explain(key, err)` may give its own line for a failure it knows, and
    `summary` the closing line.
    """
    fetched = skipped = missing = 0
    for key in keys:
        if held and held(key):
            skipped += 1
            continue
        try:
            if fetch(key) is False:
                skipped += 1
            else:
                fetched += 1
        except urllib.error.HTTPError as err:
            if err.code in stop_statuses:
                print(f"STOPPING at {key}: HTTP {err.code} after every retry — "
                      f"{fetched} fetched before it started refusing")
                if finish and fetched:
                    finish()
                raise
            print(f"skip {key}: HTTP {err.code}")
            missing += 1
        except Exception as err:  # one bad puzzle is reported, not the walk's end
            line = explain(key, err) if explain else None
            print(line or f"skip {key}: {type(err).__name__}: {err}")
            missing += 1
        if pause:
            time.sleep(pause)
    if finish and fetched:
        finish()
    if summary is None:
        summary = (what + " " if what else "") + (
            "done: {fetched} fetched, {skipped} already present, {missing} unavailable")
    print(summary.format(fetched=fetched, skipped=skipped, missing=missing))
    return fetched


# ---------- answers that arrive later ----------


def needs_answers(puzzle):
    """Is this puzzle still waiting for its paper's answers? Yes if an entry has
    none, and yes if the answers are only our own fill (any solution detail
    means a model or a blog filled them, not the paper's own feed). A model
    fill puts a letter in every square, so the first test alone would walk
    straight past the one puzzle whose answers are a guess."""
    from puzzle_io import puzzle_is_solved
    return not puzzle_is_solved(puzzle) or bool(provenance.solution_detail(puzzle))


def pending_numbers(series, files, view, unanswered):
    """The numbers of held `series` puzzles worth re-asking: `unanswered(puzzle)`,
    and young enough that an answer may still come (still_worth_refreshing,
    where the cutoff and the reasoning live)."""
    from fetch_puzzle import still_worth_refreshing
    out = []
    for path in files(series):
        p = view(path)
        if p.get("series") == series and unanswered(p) and still_worth_refreshing(p):
            out.append(p["number"])
    return out


def refresh(pending, one, label=lambda item: item):
    """Re-ask the source for each pending puzzle's answers, one polite second
    apart. `one(item)` returns True when the answers arrived (and were
    written). One puzzle's failure is reported and the next is asked.
    Returns (filled, failed): the caller decides from these whether the index
    needs rebuilding."""
    filled = failed = 0
    for item in pending:
        try:
            if one(item):
                filled += 1
        except Exception as err:  # one bad puzzle is reported, then the next is checked
            print(f"refresh {label(item)} failed: {type(err).__name__}: {err}")
            failed += 1
        time.sleep(1)
    print(f"refresh-unsolved: {filled}/{len(pending)} puzzle(s) gained solutions")
    return filled, failed
