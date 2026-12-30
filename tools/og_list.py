#!/usr/bin/env python3
"""Prune the puzzle cards no puzzle gets, then print the ones to draw.

  python3 tools/og_list.py LIMIT   # make_og_card.py --prune, then --stale --limit LIMIT

One process for both steps, so the corpus-wide eligible() list is worked out
once instead of twice. It depends
only on the puzzle files and the index, neither of which pruning touches.
What prune() reports goes to stderr: stdout is the list make_og.sh loops over.

Both lists are what make_og_card.eligible() and card_key() say, but each
puzzle's share of them (has it an annotation, does pick() find a clue to draw,
its card key: the hash of the HTML its card is drawn from) comes off
tools/row_cache.py, made again only for a puzzle
whose file, blog facts or drawing code moved. Worked out afresh, they read and
score every one of the ~50k puzzle files, which was most of the deploy's card
step even when no card needed drawing. A row is keyed, beyond row_cache's
code reach and the tools/data files that code names (clue_types.json,
books.json: row_cache.data_files), on make_og_card._salt(): the template and
the app.js tables it draws from.

Not on all of tools/data, as it was: annotate and blog-facts commits touch a
sidecar there (blog_disagree.json, setter_error.json, the lexicons) many times
a day, none of which a card reads, and each one worked all ~17k rows out again
(~45s of the deploy). tests/test_og_card_key.py holds that line.

An edit to the drawing code works every row out again (a minute or so, no
drawing), but a card is redrawn only if its HTML came out different.
"""
import contextlib
import functools
import os
import sys
import time

import puzzle_io
import make_og_card
import puzzle_paths
import row_cache


@functools.cache
def _blog_hashes():
    return puzzle_io.blog_fact_hashes()


#: The key of a row whose puzzle's card could not be planned or built.
UNPLANNED = "unplanned"


def blog_deps(path, row):
    if row[1] == UNPLANNED:
        return time.time_ns()   # never equal: made, and warned about, every run
    return _blog_hashes().get(path.stem)


def annotated_row(path):
    """Whether the puzzle has any annotation: what puts it among ours."""
    return any(e.get("annotation") for e in puzzle_io.read_puzzle_file(path)["entries"])


def card_row(path):
    """(whether pick() finds a clue to draw, the card key or None).

    The puzzle is read once and pick()'s clue handed on: the key used to read
    it again for pick() and a third time to build, and that read (the
    annotation view of every clue) was ~75% of the row (13ms of 17ms).

    One puzzle whose card cannot be made takes the site card, with a warning on
    the run: twice one thumbnail stopped every deploy."""
    try:
        puz = make_og_card.load(path.stem, path)
        wanted = make_og_card.pick(path.stem, puz)[0]
        return bool(wanted), make_og_card.card_key(path.stem, wanted, puz) if wanted else None
    except (Exception, SystemExit) as err:
        why = f"{type(err).__name__}: {err}".replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        print(f"::warning::og card for {path.stem} failed, it takes the site card: {why}",
              file=sys.stderr, flush=True)
        return False, UNPLANNED


def took(what, since):
    """One phase's seconds on stderr, for the deploy log."""
    print(f"og_list: {what} by {time.monotonic() - since:.1f}s", file=sys.stderr, flush=True)


def _wanted():
    """(salt, by_id, wanted): the puzzles whose card row is asked for."""
    salt = make_og_card._salt().hexdigest()
    files = puzzle_paths.puzzle_files()
    by_id = {f.stem: f for f in files}
    marks = row_cache.cached_map("og_list", annotated_row, files)
    ours = sorted(f.stem for f, has in zip(files, marks) if has)
    taken = set(ours)
    wanted = make_og_card.recent(
        ours + [b for b in make_og_card.blog_card_ids() if b not in taken and b in by_id])
    return salt, by_id, wanted


def _card_rows(ids, by_id, salt):
    """The rows; past OG_ROWS_S seconds (a push's deploy sets it), those an edit to the drawing code left to make again are
    the older code's. It took such a deploy 107 to 480 s to make all, to draw OG_LIMIT cards: what they change shows a few
    deploys later. A puzzle with no row, or one of other content, always gets its own."""
    secs = os.environ.get("OG_ROWS_S", "").strip()
    return row_cache.cached_map("og_list", card_row, [by_id[p] for p in ids], salt=salt, deps=blog_deps,
                                stale_ok=True, stale_s=float(secs) if secs else None)


def main(argv):
    started = time.monotonic()
    limit = int(argv[0])
    salt, by_id, wanted = _wanted()
    rows = _card_rows(wanted, by_id, salt)
    keys = {p: key for p, (ok, key) in zip(wanted, rows) if ok}
    eligible = [p for p in wanted if p in keys]
    make_og_card.eligible = lambda: eligible
    make_og_card.card_key = lambda pid: keys[pid]
    took(f"the rows of {len(wanted)} card(s)", started)
    with contextlib.redirect_stdout(sys.stderr):
        make_og_card.prune()
        took("the prune", started)
        adopted = make_og_card.adopt_legacy()
        if adopted:
            print(f"og_list: took {adopted} card(s) drawn under the old key as current")
        took("the legacy adopt", started)
    for i, pid in enumerate(make_og_card.stale()):
        if i >= limit:
            break
        print(pid)
    took("the stale list", started)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
