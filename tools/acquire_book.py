#!/usr/bin/env python3
"""Take a book from an archive.org identifier to filed puzzles with NO model.

    python3 tools/acquire_book.py newpenguinbkguar0000perk
    python3 tools/acquire_book.py <id> --file --puzzle-dir puzzles

Every step of turning a book's OCR into puzzle JSON is arithmetic, and this
is the arithmetic. What comes out the far end is
a filed, UNSOLVED puzzle -- grid and clue list, no answers -- which the
nightly cold-solve queue picks up on its own. The only thing left for a human
is to read the report and spot-check what it flagged.

FIVE STAGES, all CPU. Each one reports what it could not do rather than
guessing, because a wrong puzzle costs far more to find later than a missing
one costs now.

  1. TEXT. The item's OCR text layer, cheapest route first: an explicit
     --text, then a file left by an earlier tools/fetch_ia_book.py run, then
     archive.org's public <id>_djvu.txt, and finally — for a lending item,
     which is what every book on the acquire list is — a borrow, read and
     return through tools/fetch_ia_book.py. The borrow is not duplicated
     here: fetch_ia_book.borrowed() is a context manager that takes the loan
     and RETURNS IT on every path out of the block, including an exception
     or a Ctrl-C, because these are one-hour single-copy loans and a missed
     return locks the book for the next hour. One loan at a time, one book.
     Pass --no-borrow for a run that must stay entirely public.

     Borrowing is what makes the whole pipeline CPU end to end. It is also
     the one stage that can fail for a reason retrying will fix, so the
     three stop conditions are reported apart rather than as one "no text":
     "no-credentials" (no archive.org login is configured — the report says
     which file to create), "borrow-refused" (archive.org would not lend it,
     carrying its own reason verbatim, which after tools/fetch_ia_book.py's
     availability check distinguishes "all copies checked out, retry later"
     from "this item needs no loan"), and "text-not-public" (there is no
     text layer to get at all, for anyone). Any of them exits non-zero, so an
     unattended run cannot report success having acquired nothing.

     "lending-limit" is reported apart from "borrow-refused" and exits
     EXIT_LENDING_LIMIT (3) rather than 1, because it is the one refusal that
     is not about this book: archive.org has throttled the ACCOUNT, so the
     next identifier and every identifier after it gets the same answer. A
     driver looping over a book list must stop on 3. It is not a concurrency
     cap and returning loans need not clear it — see THE LENDING LIMIT in
     tools/fetch_ia_book.py.

     "not-lendable" exits EXIT_NOT_LENDABLE (4): archive.org lends no copy of
     the book and will not let this account read it, so no retry changes
     anything. It is written to tools/data/book_reads.json with its reason
     (book_queue.record_not_lendable), which drops it from the queue; a driver
     moves on to the next book.
  2. SPLIT. tools/parse_penguin_book.py cuts the book into puzzles and reads
     each one's setter, number and clue list.
  3. GEOMETRY. tools/light_spec.py turns one clue list into a light spec,
     tools/grid_verdict.py throws out the specs that cannot be a 15x15
     before any search happens, tools/reconstruct_grid.py derives the grid,
     and grid_verdict judges the fills that come back.
  4. FILE. tools/file_penguin_puzzle.py --unsolved, called in process, writes
     the puzzle. One whose search did not settle on one grid (none, several,
     out of budget: often a scan that lost the clue numbers) is filed as its
     clues alone through tools/clues_only.py; its answers derive the grid. DEFAULT IS A SCRATCH DIRECTORY, not the corpus: filing is
     the one irreversible stage, so it takes --file and an explicit
     --puzzle-dir to touch puzzles/.
  5. REPORT. One JSON row per puzzle: lights recovered, status, the
     measurements behind the status, and the reason for every refusal.
  6. KEY (with --file). A book that prints its answers as a typeset list has
     them filed on its puzzles at once (tools/book_keys.py): no model solves
     a puzzle the book answers. A book whose key is grid pictures files nothing.

WHY THE LIGHT COUNT IS THE HEADLINE NUMBER, not the clue numbers. Clue
numbers OCR badly and are recoverable: the reconstructor takes a list with
holes in it. Whole missing clues are not recoverable by anything, because the
grid that gets derived is then the grid of a DIFFERENT, looser puzzle, and it
comes back looking clean. A 15x15 prints at least 24 lights and the known-good
set prints 26-32, so 11-23 lights means reconstruction is impossible no matter
how tidy the numbering looks. That gate is in tools/grid_verdict.py with every
other threshold and the corpus measurement that set it.

THE SEARCH IS BOUNDED TWICE, by node count and by wall clock, because a
single pathological clue list will otherwise eat the run. A puzzle that hits
either bound is reported as budget-exhausted, which is a statement about this
machine and not about the puzzle, and is deliberately not folded into either
the successes or the failures.

THE GATE. tests/test_acquire_book.py reproduces the ten-puzzle vol-5 control
and fails if a single grid or a single NODE COUNT moves. The search is
deterministic, so a node count is a fingerprint of the spec that went in: it
catches a parser change that a grid comparison would sleep through.
"""
from __future__ import annotations

import argparse
import json
import os
import signal
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import book_queue
import grid_verdict
import ocr_clues
from light_spec import build_spec, coverage
from parse_penguin_book import (
    NoPuzzleRegion, build_quality_report, parse_book)
from reconstruct_grid import conventions_broken, reconstruct
import clues_only
from series import BOOK_SERIES, book_number, puzzle_id
from clues_only import entries_from_grid
import downloads

TOOLS = Path(__file__).resolve().parent


UA = {"User-Agent": "Mozilla/5.0 (cryptic-teacher; personal educational use)"}
PUBLIC_TEXT_URL = "https://archive.org/download/{id}/{id}_djvu.txt"
METADATA_URL = "https://archive.org/metadata/{id}"
# Where tools/fetch_ia_book.py leaves what a human borrowed earlier.
FETCHED_TEXT_DIR = book_queue.TEXT_DIR
# Durable, not /tmp: the nightly restart empties /tmp, and tools/coverage.py
# reads each book's report.json here for why its unfiled puzzles are unfiled.
DEFAULT_OUT = downloads.IA_ACQUIRE

# Stage 1 refused because the ACCOUNT is throttled, not because this book is
# unavailable. Its own exit code so a driver can tell "this book failed" from
# "every remaining book will fail" without parsing a message.
EXIT_LENDING_LIMIT = 3
# Stage 1 refused because archive.org lends this book to no one
# (fetch_ia_book.NotLendable). Recorded in book_queue's ledger, which drops it
# from the queue, so a driver moves on to the next book instead of alerting.
EXIT_NOT_LENDABLE = 4
# Stage 2 found no puzzle region in the text (parse_penguin_book.NoPuzzleRegion).
# Recorded as a `no_puzzles` row in book_reads.json, so it is read as of today
# and not due again until a reader change; a driver moves on to the next book.
EXIT_NO_PUZZLES = 5

NODE_BUDGET = 8_000_000   # the budget the vol-5 control was measured under
WALL_SECONDS = 240        # per puzzle, enforced inside the worker
SOLUTION_LIMIT = 40
# Searches in flight on the desktop at once (tools/ocr_remote.py): it has 28
# threads, and the OCR full pass holds 20 sessions of two.


# ------------------------------------------------------------------ stage 1

def fetch_text(identifier, override=None, allow_borrow=True, max_pages=None):
    """(path, how, status) for the item's OCR text. status is None when there
    is text, and otherwise names which stop this was, since they want
    different things from whoever reads the run: "no-credentials" is fixed by
    creating a file, "borrow-refused" often by waiting an hour, and
    "text-not-public" by nothing at all.

    CHEAPEST ROUTE FIRST, so archive.org is asked for a loan only when the
    free routes are genuinely exhausted: --text, then an earlier run's cached
    text, then the public <id>_djvu.txt, then a borrow. A lending item's text
    layer is never publicly served -- <id>_djvu.txt stays HTTP 401 even for
    someone holding a loan, which tools/fetch_ia_book.py documents in detail
    -- so for those the borrow is not an optimisation, it is the only route.
    """
    if override:
        p = Path(override)
        if not p.exists():
            return None, f"--text {p} does not exist", "text-not-public"
        return p, f"--text {p}", None

    cached = FETCHED_TEXT_DIR / f"{identifier}.txt"
    if cached.exists() and cached.stat().st_size > 0:
        return cached, (f"{cached}, left by an earlier borrow (no loan taken "
                        f"this run)"), None

    url = PUBLIC_TEXT_URL.format(id=identifier)
    body = None
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read()
    except urllib.error.HTTPError as err:
        why = _not_public(identifier, url, f"HTTP {err.code}")
    except urllib.error.URLError as err:
        return None, f"{url} could not be reached: {err.reason}", "text-not-public"
    else:
        if not body.strip():
            body, why = None, _not_public(identifier, url, "an empty body")

    if body is not None:
        DEFAULT_OUT.mkdir(parents=True, exist_ok=True)
        out = DEFAULT_OUT / f"{identifier}.txt"
        out.write_bytes(body)
        return out, f"{url} (public text layer, {len(body)} bytes)", None

    kind, _ = item_restriction(identifier)
    if kind == "lending":
        if not allow_borrow:
            return None, f"{why}; --no-borrow was given, so no loan was taken", \
                "text-not-public"
        return borrow_text(identifier, max_pages)
    return None, why, "text-not-public"


def item_restriction(identifier):
    """(kind, detail) for why archive.org serves no public text: "lending",
    "missing", "public-no-ocr", or "unknown" when the metadata call itself
    failed. Kept separate from the message because stage 1 has to ACT on the
    answer — a lending item is the one case there is a route around."""
    try:
        req = urllib.request.Request(METADATA_URL.format(id=identifier), headers=UA)
        with urllib.request.urlopen(req, timeout=30) as r:
            meta = json.loads(r.read()).get("metadata", {})
    except Exception as err:
        return "unknown", f"; archive.org's metadata could not be read ({err})"
    if not meta:
        return "missing", "; archive.org has no item with that identifier"
    if meta.get("access-restricted-item") in ("true", True):
        return "lending", ("; this is a lending item — archive.org serves no "
                           "public text layer for one, and a loan does not "
                           "unlock <id>_djvu.txt either, so the text has to "
                           "come from the BookReader page OCR behind a loan")
    return "public-no-ocr", ("; the item is public but has no _djvu.txt, so it "
                             "was never OCR'd")


def _not_public(identifier, url, what):
    """Say WHY the text is unavailable, naming the restriction if there is
    one. "404" sends someone to check their spelling; "this is a lending
    item" says which route is left."""
    _, detail = item_restriction(identifier)
    return f"{url} returned {what}{detail}"


def borrow_text(identifier, max_pages=None):
    """(path, how, status) — stage 1 for a lending item: borrow it, read its
    page OCR, return the loan, and leave the text where the cache above will
    find it so a second run never borrows the same book twice.

    THE LOAN IS RETURNED BY THE SHAPE OF THE CODE, not by remembering to.
    fetch_ia_book.borrowed() is a context manager whose finally clause hands
    the loan back on every exit — success, exception, or KeyboardInterrupt —
    and this function adds no path that escapes it. One identifier, one loan,
    held for exactly as long as the read takes.

    fetch_ia_book is imported HERE rather than at module scope on purpose: it
    needs the third-party `requests`, and tests/test_acquire_book.py imports
    this module on a runner that has no third-party packages at all. A
    missing dependency must cost the borrow route, not every caller of the
    file.
    """
    try:
        import fetch_ia_book as ia
    except ModuleNotFoundError as err:
        return None, (f"borrowing {identifier} needs the `requests` package, "
                      f"which is not installed here ({err}). Install it, or "
                      f"run tools/fetch_ia_book.py elsewhere and pass the "
                      f"result to --text"), "no-borrow-dependency"

    creds_path = Path(os.environ.get("IA_CREDS", ia.DEFAULT_CREDS)).expanduser()
    try:
        ia.load_credentials(creds_path)
    except SystemExit as err:
        # load_credentials already names the exact path and the exact file
        # shape to create. Quoting it beats writing that sentence twice and
        # letting the two drift.
        return None, (f"{identifier} is a lending item, so acquiring it needs "
                      f"an archive.org login, and there isn't one: {err}"), \
            "no-credentials"

    try:
        with ia.borrowed(identifier) as session:
            text = ia.fetch_full_text(session, identifier, max_pages)
    except ia.LendingLimitReached as err:
        # Caught ahead of SystemExit, which it subclasses. Folded into
        # "borrow-refused", the same account-level refusal would be reported
        # once per book while acquiring nothing.
        return None, str(err), "lending-limit"
    except ia.NotLendable as err:
        # Also a SystemExit, and the one refusal about the book for good.
        return None, str(err), "not-lendable"
    except SystemExit as err:
        # Carries archive.org's real condition verbatim — including "all
        # copies checked out, retry later", which is a retry, not a defeat.
        return None, str(err), "borrow-refused"

    if not text.strip():
        return None, (f"the loan for {identifier} succeeded but every page "
                      f"came back empty — the item has no text layer even "
                      f"behind a loan"), "text-not-public"

    FETCHED_TEXT_DIR.mkdir(parents=True, exist_ok=True)
    if max_pages is None:
        out = book_queue.save_text(identifier, text, FETCHED_TEXT_DIR)
        note = f", cached at {out}"
    else:
        # A sample must never land under the whole-book name: the cache check
        # at the top of fetch_text would find it on the next run and acquire
        # a fraction of a book without anything looking wrong.
        out = FETCHED_TEXT_DIR / f"{identifier}.sample-{max_pages}p.txt"
        note = (f", written to {out} as a SAMPLE of the first {max_pages} "
                f"pages — not the book, and not cached as one")
        out.write_text(text, encoding="utf-8")
    return out, (f"borrowed from archive.org, {len(text)} chars of page OCR "
                 f"read, loan returned{note}"), None


# ------------------------------------------------------------------ stage 3

class _Timeout(Exception):
    pass


def _reconstruct_one(job):
    """One puzzle's geometry, in its own process under both budgets."""
    across, down = job["across"], job["down"]
    triples = ([(lg[0], "across", lg[1]) for lg in across]
               + [(lg[0], "down", lg[1]) for lg in down])
    found, info, error, timed_out = [], {"nodes": 0, "truncated": False}, None, False
    started = time.time()

    def _alarm(signum, frame):
        raise _Timeout()

    # Windows (the desktop, tools/ocr_remote.py) has no SIGALRM: there the
    # node budget is the bound.
    alarm = getattr(signal, "SIGALRM", None)
    if alarm is not None:
        signal.signal(alarm, _alarm)
        signal.alarm(WALL_SECONDS)
    try:
        found, info = reconstruct(triples, cols=15, rows=15, limit=SOLUTION_LIMIT,
                                  symmetry=True, max_nodes=NODE_BUDGET,
                                  fallback=False)
    except _Timeout:
        timed_out = True
    except Exception as err:
        # A spec reconstruct refuses (numbers that do not increase even after
        # repair, say) is a parse failure, not a crash of the run.
        error = f"{type(err).__name__}: {err}"
    finally:
        if alarm is not None:
            signal.alarm(0)

    grids = [tuple(g) for g in found]
    if error is not None:
        status, detail = "unparseable", {"reasons": [
            f"tools/reconstruct_grid.py refused this light spec — {error}"]}
    else:
        status, detail = grid_verdict.verdict(
            grids, truncated=bool(info["truncated"]) or timed_out)
    return {"book_number": job["book_number"], "status": status, "detail": detail,
            "grids": [list(g) for g in grids], "nodes": info["nodes"],
            "truncated": bool(info["truncated"]) or timed_out,
            "wall_clock_exhausted": timed_out, "error": error,
            "elapsed_sec": round(time.time() - started, 2),
            "conventions_broken": [conventions_broken(g) for g in grids]}


def _searched(jobs, local_jobs):
    """Each job's _reconstruct_one result, as each lands. With OCR_REMOTE
    set (tools/ocr_remote.py) up to ocr_remote.SEARCH_SLOTS searches run on the desktop,
    each slot over its own ssh session; a slot with no desktop (unset, off,
    unreachable, or Paul gaming on it) hands its search to the local pool of
    local_jobs processes and tries the desktop again RETRY seconds later."""
    import threading
    from concurrent.futures import ThreadPoolExecutor, as_completed

    import ocr_remote
    with ProcessPoolExecutor(max_workers=local_jobs) as pool:
        if not ocr_remote.hosts():
            yield from (f.result() for f in as_completed(
                [pool.submit(_reconstruct_one, j) for j in jobs]))
            return
        slot, opened = threading.local(), []

        def one(job):
            s = getattr(slot, "s", None)
            if s is None and time.monotonic() >= getattr(slot, "retry", 0.0) \
                    and not ocr_remote.desktop_busy.busy(ocr_remote.hosts()):
                s = slot.s = ocr_remote.connect()
                opened.append(s)
                if s is None:
                    slot.retry = time.monotonic() + ocr_remote.RETRY
            if s is not None:
                try:
                    got = s.reconstruct(job)
                    if "status" in got:
                        return got
                    print(f"  #{job['book_number']}: desktop search failed "
                          f"({got['error']}), searching here", file=sys.stderr)
                except ocr_remote.Unavailable as e:
                    print(f"  desktop lost ({e}), searching here", file=sys.stderr)
                    s.close()
                    slot.s, slot.retry = None, time.monotonic() + ocr_remote.RETRY
            return pool.submit(_reconstruct_one, job).result()

        with ThreadPoolExecutor(max_workers=ocr_remote.SEARCH_SLOTS) as threads:
            try:
                yield from (f.result() for f in as_completed(
                    [threads.submit(one, j) for j in jobs]))
            finally:
                for s in filter(None, opened):
                    s.close()


# ------------------------------------------------------------------ stage 4

def file_unsolved(puzzle_meta, grid, across, down, identifier, out_dir):
    """(path, problems). Reuses tools/file_penguin_puzzle.py's own guard, in
    process, so everything it knows about these books -- the id, the
    book's year, the absent solution detail, how a linked group is stored -- is
    applied here too instead of being restated and drifting.

    `identifier` is the archive.org item THIS RUN read, and it is the ONLY
    thing that names the book: tools/data/books.json turns it into the index
    the number is built from, the title and source.url alike, so the text
    read and the book a puzzle cites cannot disagree.
    """
    import puzzle_integrity
    from fetch_puzzle import write_puzzle_file
    from file_penguin_puzzle import build as build_penguin

    entries, problems = entries_from_grid(grid, across, down)
    if problems:
        return None, problems
    record = {"book_number": puzzle_meta["book_number"],
              "setter": puzzle_meta.get("setter"),
              "puzzle": {"dimensions": {"cols": len(grid[0]), "rows": len(grid)},
                          "entries": entries}}
    try:
        built = build_penguin(record, identifier, "unsolved", unsolved=True)
        if puzzle_meta.get("preamble"):
            built["preamble"] = puzzle_meta["preamble"]
    except SystemExit as err:
        # file_penguin_puzzle refuses rather than guesses, which is right; a
        # refusal is this puzzle's problem and not the run's, so it is caught,
        # named, and the other puzzles carry on.
        return None, [f"tools/file_penguin_puzzle.py refused it: {err}"]
    except Exception as err:
        return None, [f"tools/file_penguin_puzzle.py raised "
                      f"{type(err).__name__}: {err}"]
    out_dir.mkdir(parents=True, exist_ok=True)
    # Named in out_dir; when out_dir is the corpus, write_puzzle_file files it
    # under its series and year folder instead and returns that path.
    try:
        path = write_puzzle_file(out_dir / f"{built['id']}.json", built,
                                 generator="tools/acquire_book.py")
    except puzzle_integrity.RefusedWrite as err:
        return None, [str(err)]
    return path, []


def file_clues_only(puzzle_meta, across, down, identifier, clues_dir, held=None):
    """(path, problems): the puzzle held as its clues alone (tools/clues_only
    .py), for one whose grid the search did not settle. The nightly solve
    answers it and the answers derive the grid. The id, title and year come
    from tools/file_penguin_puzzle.py, as for a grid puzzle."""
    import puzzle_integrity
    from file_penguin_puzzle import build as build_penguin
    try:
        meta = build_penguin({"book_number": puzzle_meta["book_number"],
                              "setter": puzzle_meta.get("setter"),
                              "puzzle": {"dimensions": {"cols": 15, "rows": 15},
                                         "entries": []}},
                             identifier, "unsolved", unsolved=True)
    except SystemExit as err:
        return None, [f"tools/file_penguin_puzzle.py refused it: {err}"]
    record, problems = clues_only.from_book(meta, across, down, "tools/acquire_book.py",
                                            preamble=puzzle_meta.get("preamble"))
    if problems:
        return None, problems
    if held:   # a correction: each clue the text reads as held keeps its held form
        record["clues"] = clues_only.keep_held(held, record["clues"])
    try:
        return clues_only.write(record, clues_dir), []
    except puzzle_integrity.RefusedWrite as err:
        return None, [str(err)]


def is_jigsaw(p):
    """A Method: jigsaw: the parser read one flat clue list under the
    instruction (parse_penguin_book.jigsaw_method). A leaf only guessed a
    jigsaw (no Across heading, no Method: line) is not one: it is screened
    as any other, and rejected for its missing across/down split."""
    return p.get("mode") == "jigsaw" and bool(p.get("preamble")) and bool(p.get("clues"))


#: Fewer clues than this under a Method: line is a split that lost the list.
JIGSAW_MIN_CLUES = 12


def file_jigsaw(p, identifier, clues_dir, write=True):
    """The report row for a Method: jigsaw, held clues-only as `unplaced` with
    `cluesUnplaced` (clues_only.from_jigsaw) when `write`. Each clue is
    finished as every book clue is (ocr_clues.alone) and refused as every OCR
    filer refuses one (ocr_clues.unfit): no record is written with a clue
    unfit to file."""
    import puzzle_integrity
    from file_penguin_puzzle import build as build_penguin
    bn = p["book_number"]
    clues, reasons = [], []
    for i, c in enumerate(p["clues"], 1):
        text = ocr_clues.alone(c.get("clue"), f"{i}-jigsaw", c.get("enumeration"))
        clues.append((text, c.get("enumeration")))
        why = ocr_clues.unfit(text, c.get("enumeration"))
        if why:
            reasons.append(f"clue {i}: {why}")
    if len(clues) < JIGSAW_MIN_CLUES:
        reasons.insert(0, f"only {len(clues)} clues read under its Method: line")
    row = {"book_number": bn, "setter": p.get("setter"), "jigsaw": True,
           "lights_recovered": len(clues), "reasons": reasons}
    if reasons:
        row["status"] = "rejected-before-search"
        return row
    row["status"] = "held-clues-only-jigsaw"
    if not write:
        row["filing"] = "not attempted (--file not given)"
        return row
    try:
        meta = build_penguin({"book_number": bn, "setter": p.get("setter"),
                              "puzzle": {"dimensions": {"cols": 15, "rows": 15}, "entries": []}},
                             identifier, "unsolved", unsolved=True)
    except SystemExit as err:
        row.update(filing="refused clues-only", filing_problems=[f"tools/file_penguin_puzzle.py refused it: {err}"])
        return row
    record, problems = clues_only.from_jigsaw(meta, clues, p["preamble"], "tools/acquire_book.py")
    if not problems:
        try:
            row["filed"] = str(clues_only.write(record, clues_dir))
            row["filing"] = "filed clues-only jigsaw"
            return row
        except puzzle_integrity.RefusedWrite as err:
            problems = [str(err)]
    row.update(filing="refused clues-only", filing_problems=problems)
    return row


def reprint_of(pid, across, down, index=None):
    """The held puzzle a book leaf reprints, or None: the id sharing at least
    clue_index.THRESHOLD of its clues (clue_index.matches; a listed reprint
    pair does not count). Such a leaf is not filed as `pid`: a Times
    anthology's page is the daily Times puzzle printed again, so it becomes
    one more reading of that puzzle (book_queue.save_reprint)."""
    if index is None:
        from fetch_puzzle import clue_index
        index = clue_index()
    hits = index.matches(pid, leaf_keys(across, down))
    return hits[0][0] if hits else None


def leaf_keys(across, down):
    """The clue_index keys of a leaf's printed clues."""
    from clue_index import clue_keys
    texts = [((light[3] if len(light) > 3 else None) or {}).get("clue")
             for light in list(across) + list(down)]
    return clue_keys({"entries": [{"clue": t} for t in texts if t]})


# ------------------------------------------------------------------- driver

def filed_positions(identifier, puzzle_dir):
    """{position: first Across clue} of identifier's puzzles under puzzle_dir."""
    books = json.loads((TOOLS / "data" / "books.json")
                       .read_text(encoding="utf-8"))["books"]
    index = next((b["book_index"] for b in books
                  if b["identifier"] == identifier), None)
    if index is None:
        return {}
    held = {}
    for path in Path(puzzle_dir).rglob("book-*.json"):
        number = path.stem.split("-", 1)[1]
        if number.isdigit() and int(number) // book_queue.POSITIONS_PER_VOLUME == index:
            entries = json.loads(path.read_text(encoding="utf-8")).get("entries") or []
            held[int(number) % book_queue.POSITIONS_PER_VOLUME] = first_clue(
                [(e.get("clue") or {}).get("text") for e in entries
                 if e.get("direction") == "across"])
    return held


def first_clue(texts):
    """A puzzle's first Across clue, folded for comparison, or None: finished
    as a filed clue is (ocr_clues.alone), so a leaf's text as read and the
    filed copy of it compare alike."""
    text = next((t for t in texts if t), None)
    return " ".join(ocr_clues.alone(text, "-across", None).lower().split())[:40] if text else None


def _squash(text):
    import re
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def number_puzzles(read, held, taken=(), reprint=lambda position: False):
    """{position: number} for the puzzles of a read: the number each is to be
    filed or corrected under.

    `read` is {position: [clue text]} as this split reads the book; `held` is
    {number: [clue text]} of the puzzles the corpus already holds of it, filed
    or clues-only; `taken` are numbers that name no held puzzle but are not
    free (renamed away, twinned), and `reprint(position)` says whether the
    read puzzle is a held puzzle printed again (it is then kept at its own
    position, which is saved as a reading of that puzzle, never filed).

    A split can move (a clue page the reader missed is found, so every later
    position is one more): the position is then not the number. A held puzzle
    keeps its number, so each read puzzle is matched to the held one it shares
    most clue words with (more than half of its clue openings, one to one,
    best first); a held puzzle too damaged to match is paired with the puzzle
    at its own position when that has no match; the rest keep their position
    when its number is free, and take the next number nothing holds, above
    every position and held number, when it is not."""
    held_text = {n: "|".join(_squash(t) for t in texts) for n, texts in held.items()}
    scores = []
    for pos, texts in read.items():
        keys = [k[:20] for t in texts if (k := _squash(t))]
        for num, blob in held_text.items():
            hits = sum(k in blob for k in keys)
            if keys and 2 * hits > len(keys):
                scores.append((-hits / len(keys), abs(pos - num), pos, num))
    out, used = {}, set()
    for _, _, pos, num in sorted(scores):
        if pos not in out and num not in used:
            out[pos] = num
            used.add(num)
    for num in sorted(held):
        if num not in used and num in read and num not in out:
            out[num] = num
            used.add(num)
    top = max([*read, *held, *taken], default=0)
    for pos in sorted(read):
        if pos in out:
            continue
        free = pos not in held and pos not in used and (pos not in taken or reprint(pos))
        if free:
            out[pos] = pos
        else:
            top += 1
            out[pos] = top
        used.add(out[pos])
    return out


def _light_texts(p):
    """The clue texts of a parsed puzzle, as filed: one list, both directions."""
    if p.get("mode") == "jigsaw":
        return [c.get("clue") for c in p.get("clues") or []]
    across, down, _, _ = build_spec(p)
    clues, _ = clues_only.lights_from_spec(across, down)
    return [(light.get("clue") or {}).get("text") for d in ("across", "down") for light in clues.get(d, [])]


def renumber(identifier, puzzles, puzzle_dir, clues_dir):
    """Set each parsed puzzle's book_number to the number it is held under, or
    to a number nothing holds (number_puzzles); returns how many moved. Done
    before anything is filed, corrected or reported, so every later step that
    keys a puzzle by its book number keeps a held puzzle's id on that puzzle."""
    books = json.loads((TOOLS / "data" / "books.json").read_text(encoding="utf-8"))["books"]
    index = next((b["book_index"] for b in books if b["identifier"] == identifier), None)
    if index is None:
        return 0
    per = book_queue.POSITIONS_PER_VOLUME
    held = {}
    for path in Path(puzzle_dir).rglob("book-*.json"):
        number = path.stem.split("-", 1)[1]
        if number.isdigit() and int(number) // per == index:
            rec = json.loads(path.read_text(encoding="utf-8"))
            held[int(number) % per] = [(e.get("clue") or {}).get("text") if isinstance(e.get("clue"), dict)
                                       else e.get("clue") for e in rec.get("entries") or []]
    for path in clues_only.files(clues_dir):
        number = path.stem.split("-", 1)[1]
        if number.isdigit() and int(number) // per == index and int(number) % per not in held:
            rec = json.loads(path.read_text(encoding="utf-8"))
            held[int(number) % per] = [(l.get("clue") or {}).get("text")
                                       for ls in (rec.get("clues") or {}).values() for l in ls]
    taken = set()
    for name in ("renamed_ids.json", "book_twins.json"):
        for key in json.loads((TOOLS / "data" / name).read_text(encoding="utf-8")):
            number = key.split("-", 1)[-1]
            if key.startswith("book-") and number.isdigit() and int(number) // per == index:
                taken.add(int(number) % per)
    by_pos = {p["book_number"]: p for p in puzzles}
    read = {pos: _light_texts(p) for pos, p in by_pos.items()}

    def reprint(pos):
        p = by_pos[pos]
        if p.get("mode") == "jigsaw":
            return False
        across, down, _, _ = build_spec(p)
        return bool(reprint_of(puzzle_id(BOOK_SERIES, book_number(identifier, pos)), across, down))

    numbers = number_puzzles(read, held, taken, reprint if taken else (lambda pos: False))
    moved = 0
    for pos, p in by_pos.items():
        p["position"] = pos
        if numbers[pos] != pos:
            moved += 1
            print(f"  #{pos} is numbered {numbers[pos]}", file=sys.stderr)
        p["book_number"] = numbers[pos]
    return moved


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    # The identifier is the whole answer to "which book is this". It names the
    # item this run reads AND the row in tools/data/books.json that says what
    # the book is, so a --series and a --volume beside it could only ever be a
    # second opinion about the text already on the page.
    ap.add_argument("identifier", help="archive.org item id, as registered in "
                                       "tools/data/books.json")
    ap.add_argument("--text", help="an OCR .txt already on disk, instead of fetching")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT,
                    help=f"where the report and any filed puzzles go (default {DEFAULT_OUT})")
    ap.add_argument("--puzzle-dir", type=Path,
                    help="where to file puzzles (default <out>/<identifier>/puzzles, "
                         "a scratch directory; pass puzzles/ to file for real)")
    ap.add_argument("--file", action="store_true",
                    help="actually write puzzle files; without it stages 1-3 and "
                         "5 run and nothing is written but the report")
    ap.add_argument("--no-borrow", action="store_true",
                    help="never take a loan: public routes only, and a lending "
                         "item stops the run instead of being borrowed")
    ap.add_argument("--max-pages", type=int,
                    help="when borrowing, read only the first N pages. A "
                         "SAMPLE for checking the route end to end; it is not "
                         "the whole book and is not cached as one")
    ap.add_argument("--jobs", type=int, default=4, help="parallel reconstructions here")
    ap.add_argument("--text-only", action="store_true",
                    help="stop after stage 1: get the text onto disk (borrowing "
                         "if need be, the loan returned) and read nothing")
    ap.add_argument("--corrections-only", action="store_true",
                    help="only correct the held clues-only puzzles whose clue list "
                         "no grid can hold (correct_held), then stop: no search, no new filing")
    ap.add_argument("--limit", type=int, help="only the first N puzzles, for a smoke run")
    ap.add_argument("--only", type=int, nargs="*",
                    help="only these book numbers, for checking a known result")
    return ap


def stop_without_text(args, report_path, how, status):
    """Stage 1 found no text: write the report, say why, return the exit code."""
    report = {"identifier": args.identifier, "stage": "text",
              "status": status, "reason": how, "puzzles": []}
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=1), encoding="utf-8")
    # The reason IS the message. Whoever reads this run is reading this
    # line, not a log somewhere, and the three stops want three different
    # things done about them.
    print(f"{args.identifier}: {status} — {how}", file=sys.stderr)
    print(f"report -> {report_path}")
    if status == "not-lendable":
        book_queue.record_not_lendable(args.identifier, how)
        return EXIT_NOT_LENDABLE
    return EXIT_LENDING_LIMIT if status == "lending-limit" else 1


def select_unfiled(args, puzzles, puzzle_dir):
    """Drop the leaves the corpus already holds; return (puzzles still to read, report rows, held positions)."""
    # A leaf the corpus already holds is not read again: re-reading a book is
    # how a reader change reaches it, and the filed copy may carry answers.
    held = filed_positions(args.identifier, puzzle_dir) if args.file else {}
    # A filed puzzle is also known by its clues, so a reader that splits the
    # book differently cannot file it a second time under another position.
    held_clues = {c: n for n, c in held.items() if c}
    seen_as = {p["book_number"]: held_clues.get(
        first_clue([c.get("clue") for c in p.get("across") or []])) for p in puzzles}
    # A position whose filed puzzle this split puts somewhere else.
    moved_off = {s for n, s in seen_as.items() if s is not None and s != n}
    fresh, rows = [], {}
    for p in puzzles:
        bn, seen = p["book_number"], seen_as[p["book_number"]]
        if seen is not None and seen != bn:
            print(f"  #{bn} is filed as #{seen}: the split moved", file=sys.stderr)
            rows[bn] = {"book_number": bn, "status": "split-moved", "filed_as": seen}
        elif seen is None and bn in moved_off:
            print(f"  #{bn} is not filed: #{bn}'s id holds another puzzle of "
                  f"this book (the split moved)", file=sys.stderr)
            rows[bn] = {"book_number": bn, "status": "id-taken"}
        if bn not in held and seen is None:
            fresh.append(p)
    if held:
        print(f"skip: {len(puzzles) - len(fresh)} already filed, {len(fresh)} to read")
    return fresh, rows, held


def correct_held(args, puzzles, clues_dir):
    """Correct this book's held clues-only puzzles from the whole split.

    A held puzzle whose clue list no grid can hold, or that holds a run-in
    clue number (clues_only.corrects), is replaced by the reading of THE SAME
    PUZZLE: its own position's when that shares its clues, else the position
    the split moved it to. A reading that is another puzzle's is never used.
    Returns the number corrected."""
    index = next((b["book_index"] for b in json.loads(
        (TOOLS / "data" / "books.json").read_text(encoding="utf-8"))["books"]
        if b["identifier"] == args.identifier), None)
    if index is None:
        return 0
    specs = {}
    for p in puzzles:
        if not is_jigsaw(p):
            specs[p["book_number"]] = (p, *build_spec(p)[:2])
    done = 0
    for path in clues_only.files(clues_dir):
        number = path.stem.split("-", 1)[1]
        if not (number.isdigit() and int(number) // book_queue.POSITIONS_PER_VOLUME == index):
            continue
        held = json.loads(path.read_text(encoding="utf-8"))
        bn = int(number) % book_queue.POSITIONS_PER_VOLUME
        for at in [bn] + [k for k in specs if k != bn]:
            if at not in specs:
                continue
            p, across, down = specs[at]
            near = [clues_only.lights_from_spec(a, d)[0] for k in (at - 1, at + 1) if k in specs
                    for _, a, d in [specs[k]]]
            if clues_only.corrects(held, across, down, near):
                got, problems = file_clues_only({"book_number": bn, "setter": p.get("setter")},
                                                across, down, args.identifier, clues_dir, held=held)
                if got:
                    done += 1
                    print(f"  #{bn} corrected from position {at}")
                break
    return done


def clues_only_dir(puzzle_dir, work):
    import puzzle_paths
    # Clues-only puzzles go beside the puzzles: the corpus's clues_only/ when
    # filing for real, the scratch tree's otherwise.
    return (None if puzzle_paths.in_corpus(puzzle_dir / "x.json")
            else work / "clues_only")


def screen_puzzles(args, puzzles, quality, rows, clues_dir):
    """Stage 3a: screen each leaf before any search is paid for; return (search jobs, clues-only filed)."""
    clues_filed = 0
    jobs = []
    # The leaves of this read headed for filing, by their clues: a scan that
    # holds one page twice yields one puzzle at two positions, and the second
    # is the first read again, not a puzzle the corpus lacks.
    from clue_index import ClueIndex
    this_read = ClueIndex()
    for p in puzzles:
        bn = p["book_number"]
        pid = puzzle_id(BOOK_SERIES, book_number(args.identifier, bn))
        if is_jigsaw(p):
            # One flat list under "Method:": no across/down split for the
            # screen or the search to read, so it is held as its clues.
            rows[bn] = file_jigsaw(p, args.identifier, clues_dir, write=args.file)
            clues_filed += 1 if rows[bn].get("filed") else 0
            continue
        across, down, notes, damage = build_spec(p)
        copy = reprint_of(pid, across, down) if args.file else None
        if copy:
            path = book_queue.save_reprint(copy, args.identifier, bn, across, down)
            print(f"  #{bn} reprints {copy}: kept as a reading of it at {path}",
                  file=sys.stderr)
            rows[bn] = {"book_number": bn, "status": "reprint", "reprint_of": copy}
            continue
        twin = reprint_of(pid, across, down, this_read)
        if twin:
            print(f"  #{bn} is {twin} read again: not filed", file=sys.stderr)
            rows[bn] = {"book_number": bn, "status": "duplicate-in-read", "same_as": twin}
            continue
        reasons = list(damage) + grid_verdict.screen_spec(across, down)
        q = quality.get(bn, {})
        if q.get("confidence") == "low":
            reasons.append("the quality pass rated this leaf's OCR confidence low")
        # Both keys are None, not {}, on a puzzle with no across/down split at
        # all — the two Araucaria jigsaw specials print one flat list under a
        # "Method:" heading. That is a real shape in this book, not a bug.
        blank = ((q.get("across") or {}).get("empty_text", 0)
                 + (q.get("down") or {}).get("empty_text", 0))
        if blank:
            reasons.append(f"{blank} clue(s) have no text at all")
        # The check every OCR filer makes before it writes: a clue with text
        # not its own or a word OCR made up would be filed blank, and no
        # puzzle with a blank clue is filed.
        unfit = [(f"{lg[0]}-{side}", why) for side, lights in (("across", across), ("down", down))
                 for lg in lights if (pr := lg[3] if len(lg) > 3 else None) and not pr.get("synthesised")
                 and (why := ocr_clues.unfit(pr.get("clue"), pr.get("enumeration")))]
        if unfit:
            reasons.append(f"{len(unfit)} clue(s) unfit to file (ocr_clues.unfit), "
                           f"first {unfit[0][0]}: {unfit[0][1]}")
        rows[bn] = {"book_number": bn, "setter": p.get("setter"),
                    "lights_recovered": len(across) + len(down),
                    "number_coverage": round(coverage(across, down), 3),
                    "parsing_notes": notes, "reasons": reasons,
                    "warnings": grid_verdict.spec_warnings(across, down),
                    "light_spec": {
                        "across": [[lg[0], lg[1], lg[2]] for lg in across],
                        "down": [[lg[0], lg[1], lg[2]] for lg in down]}}
        if reasons:
            rows[bn]["status"] = "rejected-before-search"
        elif args.file and clues_only.find(
                puzzle_id(BOOK_SERIES, book_number(args.identifier, bn)), clues_dir):
            # Held clues-only already: its answers will place it, so the
            # search (most of a re-read's wall clock) is not paid again; the
            # clues are re-filed from this reading, so a parser fix reaches them.
            rows[bn]["status"] = "held-clues-only"
            this_read.add_keys(pid, leaf_keys(across, down))
            path, problems = file_clues_only({"book_number": bn, "setter": p.get("setter"),
                                              "preamble": p.get("preamble")},
                                             across, down, args.identifier, clues_dir)
            rows[bn]["filed"] = str(path) if path else None
            rows[bn]["filing"] = "re-filed clues-only" if path else "refused clues-only"
            if problems:
                rows[bn]["filing_problems"] = problems
            clues_filed += 1 if path else 0
        else:
            this_read.add_keys(pid, leaf_keys(across, down))
            jobs.append({"book_number": bn, "across": across, "down": down,
                         "preamble": p.get("preamble")})
    print(f"screen: {len(jobs)} to search, {len(puzzles) - len(jobs)} rejected "
          f"or held clues-only")
    return jobs, clues_filed


def file_row(args, jobs, counts, clues_dir, puzzle_dir, bn, row):
    """Stage 4 for one searched puzzle; 1 when it was filed with a grid."""
    row["filed"] = None
    if not args.file:
        row["filing"] = "not attempted (--file not given)"
        return 0
    spec = next(j for j in jobs if j["book_number"] == bn)
    meta = {"book_number": bn, "setter": row["setter"], "preamble": spec.get("preamble")}
    if row["status"] != "exact-unique":
        # Only the clues are mandatory: a search that did not settle on
        # one grid leaves the answers to settle it.
        if row["status"] == "unparseable":
            return 0
        path, problems = file_clues_only(meta, spec["across"], spec["down"],
                                         args.identifier, clues_dir)
        if path is None:
            row["filing"] = "refused clues-only"
            row["filing_problems"] = problems
        else:
            row["filed"] = str(path)
            row["filing"] = "filed clues-only"
            counts["clues"] += 1
        return 0
    path, problems = file_unsolved(meta, tuple(row["grids"][0]),
                                    spec["across"], spec["down"],
                                    args.identifier, puzzle_dir)
    if path is None:
        row["filing"] = "refused"
        row["filing_problems"] = problems
        return 0
    row["filed"] = str(path)
    row["filing"] = "filed unsolved"
    return 1


def save_report(args, report_path, rows, jobs, counts, how, split_count, started):
    """report.json as it stands. Written as each search lands, so a run
    killed by its bound leaves every unlanded search marked cut-short."""
    ordered = [dict(rows[k], status=rows[k].get("status", "cut-short"))
               for k in sorted(rows)]
    report = {"identifier": args.identifier,
              "text_source": how, "puzzles_found": split_count,
              "searched": len(jobs), "filed": counts["filed"], "filed_clues_only": counts["clues"],
              "elapsed_sec": round(time.time() - started, 1),
              "thresholds": grid_verdict.THRESHOLDS,
              "discarded_rules": grid_verdict.DISCARDED,
              "puzzles": ordered}
    report_path.write_text(json.dumps(report, indent=1), encoding="utf-8")
    return ordered


def search_and_file(args, report_path, rows, jobs, counts, how, split_count, clues_dir, puzzle_dir):
    """Stages 3b and 4: search the jobs, filing each puzzle as its search lands; return save()."""
    started = time.time()

    def save():
        return save_report(args, report_path, rows, jobs, counts, how, split_count, started)

    save()
    if jobs:
        for done, r in enumerate(_searched(jobs, args.jobs), 1):
            row = rows[r["book_number"]]
            row.update({k: r[k] for k in
                        ("status", "nodes", "truncated", "wall_clock_exhausted",
                         "elapsed_sec", "conventions_broken")})
            row["verdict_detail"] = r["detail"]
            row["grids"] = r["grids"]
            print(f"  [{done}/{len(jobs)}] #{r['book_number']} "
                  f"lights={row['lights_recovered']} -> {r['status']} "
                  f"nodes={r['nodes']} t={r['elapsed_sec']}s", flush=True)
            # ---- stage 4, as each search lands: a run killed by its
            # timeout keeps every puzzle it had already derived.
            counts["filed"] += file_row(args, jobs, counts, clues_dir, puzzle_dir, r["book_number"], row)
            save()
    return save


def report_run(args, report_path, rows, puzzles, counts, held, split_count, save):
    """Stage 5: record the read, rewrite the report, print the tally."""
    for row in rows.values():
        row.setdefault("grids", [])
        row.setdefault("filed", None)

    # ---- stage 5
    if args.file and args.max_pages is None and not (args.only or args.limit):
        book_queue.record_read(args.identifier, split_count, counts["filed"] + len(held))
    ordered = save()

    from collections import Counter
    tally = Counter(r["status"] for r in ordered)
    print(f"\n{args.identifier}: {len(puzzles)} puzzles, {counts['filed']} filed with a grid, "
          f"{counts['clues']} clues-only")
    for status, n in tally.most_common():
        print(f"  {n:>3}  {status}")
    unique = [r for r in ordered if r["status"] == "exact-unique"]
    if unique:
        print("  exact-unique: " + ", ".join(f"#{r['book_number']}" for r in unique))
    print(f"report -> {report_path}")


def file_keys(args, puzzle_dir, text_path, clues_dir=None):
    """Stage 6: the book's printed answer key, where its text layer holds one as a list.

    Every filed puzzle of the book (this run's and earlier ones) the key matches takes the answers as
    the book prints them, so no model solves a puzzle the book answers (tools/book_keys.py). A book that
    prints its solutions as grid pictures has no list and files nothing here."""
    if not args.file or args.max_pages is not None or args.only or args.limit:
        return
    import book_keys
    got = book_keys.file_book(args.identifier, write=True, root=puzzle_dir,
                              text=Path(text_path).read_text(encoding="utf-8", errors="replace"))
    if got["keys"]:
        print(f"answer keys: {got['keys']} read, {len(got['done'])} puzzles answered as the book prints them, "
              f"{len(got['left'])} left")
        # a record the book holds as clues alone that copies a held Telegraph puzzle: that puzzle takes the key
        # (only when filing into the corpus: the originals are the corpus's, a scratch run must not write them)
        copies = book_keys.file_originals(
            args.identifier, write=True, puzzle_root=puzzle_dir,
            text=Path(text_path).read_text(encoding="utf-8", errors="replace")) if clues_dir is None else {"done": []}
        if copies["done"]:
            print(f"answer keys: {len(copies['done'])} held {book_keys.ORIGIN_SERIES} originals of the book's "
                  f"copies answered as the book prints them")


def main(argv=None):
    ap = build_parser()
    args = ap.parse_args(argv)

    # The folder is made only when something is written into it (the stop
    # report below, or the report after stage 2). Made up front, a run that
    # stopped at --text-only or found no puzzle region left an empty folder
    # that looked like a failed download (bwb_W9-CSK-409, 2026-10-07).
    work = args.out / args.identifier
    puzzle_dir = args.puzzle_dir or (work / "puzzles")
    report_path = work / "report.json"

    # ---- stage 1
    text_path, how, status = fetch_text(args.identifier, args.text,
                                         allow_borrow=not args.no_borrow,
                                         max_pages=args.max_pages)
    if text_path is None:
        return stop_without_text(args, report_path, how, status)
    print(f"text: {how}")
    if args.text_only:
        return 0

    # ---- stage 2
    try:
        puzzles = parse_book(text_path)
    except NoPuzzleRegion as err:
        book_queue.record_no_puzzles(args.identifier, str(err))
        print(f"{args.identifier}: no-puzzles — {err}", file=sys.stderr)
        return EXIT_NO_PUZZLES
    if args.corrections_only:
        print(f"corrected: {correct_held(args, puzzles, clues_only_dir(puzzle_dir, work))}")
        return 0
    quality_rows = build_quality_report(puzzles)["puzzles"]
    # The split can move; a held puzzle keeps its number (number_puzzles).
    renumber(args.identifier, puzzles, puzzle_dir, clues_only_dir(puzzle_dir, work))
    quality = {p["book_number"]: q for p, q in zip(puzzles, quality_rows)}
    if args.only:
        puzzles = [p for p in puzzles if p["book_number"] in set(args.only)]
    if args.limit:
        puzzles = puzzles[:args.limit]
    print(f"split: {len(puzzles)} puzzles")
    work.mkdir(parents=True, exist_ok=True)
    split_count = len(puzzles)
    puzzles, rows, held = select_unfiled(args, puzzles, puzzle_dir)

    clues_dir = clues_only_dir(puzzle_dir, work)
    jobs, clues_filed = screen_puzzles(args, puzzles, quality, rows, clues_dir)
    counts = {"filed": 0, "clues": clues_filed}
    save = search_and_file(args, report_path, rows, jobs, counts, how, split_count, clues_dir, puzzle_dir)
    report_run(args, report_path, rows, puzzles, counts, held, split_count, save)
    file_keys(args, puzzle_dir, text_path, clues_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
