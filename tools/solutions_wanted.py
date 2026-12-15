#!/usr/bin/env python3
"""Where the printed solution of each held (cold-solve-held) puzzle is, and when a held puzzle is let go.

Owner 12-10: hold cold solving, help get the solutions we need, cold solve only when a solution is not
there. prereset_plan.cold_hold keeps every answerless puzzle waiting; this module says which of them stop
waiting (released), the one function the burn (cold_hold) and the nightly picker (daily_update.sh) share.

Each held puzzle gets the edition that prints its solution (its paper's lag: solution_serving.host_dates;
the Canberra Times' "Solution" article from Trove's index) and a status:

  a  the solution page is not downloaded (Gale: not laid out; Trove: no solution article in the index)
  b  downloaded, never read (no ledger row for that edition)
  c  read, and the puzzle still has no answers (the reader took none: #cryptic-desktop diagnoses)
  n  no source exists, each puzzle checked and listed with its reason in NO_SOURCE (a tsv). Never inferred: a
     missing fetch, an untitled Gale page or a year Gale lacks says nothing about blogs, books or other archives.
  u  no source found yet and none ruled out (blog-keyed series, books, TLS, a Gale gap): held like an "a".

Release rule (released):
  * a recent puzzle (fetch_puzzle.still_worth_refreshing: inside the 90-day refresh window) is always
    cold-solvable: a prize puzzle's key is not printed yet, so no solution exists.
  * n: released at once.
  * c: released when the edition was read, no reread of it is pending (a registered fix reason or an open
    request keeps it waiting: `pending`), it has stood in c for C_DAYS (7) and it is past C_NOT_BEFORE
    (12-17, a week after the hold began: #cryptic-desktop's reader fixes land first). A puzzle of COLD_HOLD
    (tools/data/cold_hold.tsv: id, tab, why) counts as pending inside refresh(), whoever calls it, and
    released() never lets a listed c puzzle go even if the state recorded it released earlier. The list holds
    the c puzzles whose printed solution may still be found: "recover:" ones have their solution grid being
    recovered from the scans, "recheck:" ones wait for the scan recheck's report. No hold is open-ended (owner
    12-15): a line stops holding on the end date of its why's prefix, HOLD_ENDS ("recheck:" 2026-12-17,
    "recover:" 2026-12-22; any other prefix HOLD_END_DEFAULT, the earlier), with nobody deleting lines, and
    refresh() and released() both read the date (held_list(today)); after it the rule above applies. Deleting
    lines (grep -v 'recheck:' tools/data/cold_hold.tsv) still drops a set sooner. The list stops nothing else:
    status n, hand requests (burn_requests.json), a recent puzzle and a puzzle that gains answers are as before.
    A c puzzle whose filed puzzle already holds at least MOSTLY (80%) of its answers is released at once, past
    C_DAYS, C_NOT_BEFORE, the list and a pending reread: its printed solution was found and read, only a few
    lights are missing. refresh() counts the answers from the puzzle file (answered_count: the index's `partial`
    is unreliable for a scan-filed puzzle, which has blanks but lists none) and records the ids under the
    state's "mostly"; released() reads that. The solve then keeps the filed answers and asks only for the blank
    lights (solve_packet.py gives each as "printed answer ... your fill must agree"; apply_solution.check_printed
    refuses a fill that changes one).
  * b: released after B_DAYS (14) in b: nobody has read the downloaded page by then.
  * a, u: released after A_DAYS (14) in a or u: the fetch has had that long (a fetch that finds no issue or no
    crossword turns the host into n at once).
  Days are counted from the day the puzzle was first seen in its current status (a status change, a
  fetch landing or a reread, starts the count again), kept in state_path(). refresh() re-evaluates; the burn's
  run start and the nightly call it, and released() only reads what it left, so a launch guard is cheap.
  refresh() writes the live state only from a tree that is no sparse checkout and holds puzzles/index.json
  with rows (require_full_corpus): the burn's own tree, ~/.cryptic-teacher/prereset_backfill, not the main
  checkout (no index there: it saw 159 clues-only puzzles and began every day count again on 12-15).

    python3 tools/solutions_wanted.py --tsv PATH   # classify the held puzzles and write PATH; list only, no state write
    python3 tools/solutions_wanted.py --self-test
"""
import datetime
import json
import os
import re
import sys
import time
from pathlib import Path

def state_path():
    """The release state's file, beside archive_coverage's derived state."""
    import archive_coverage
    return archive_coverage.STATE / "cold_release.json"


def full_corpus(root=None):
    """Whether the tree at `root` (this repo) holds the whole corpus: not a sparse checkout. A pool tree is
    sparse and sees only the series added to it; a state built from its index is not the burn's."""
    import subprocess
    root = root or Path(__file__).resolve().parent.parent
    try:
        out = subprocess.run(["git", "config", "--get", "core.sparseCheckout"], cwd=root, capture_output=True,
                             text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return False  # a check that fails refuses
    return out.returncode in (0, 1) and out.stdout.strip().lower() != "true"


def index_rows_of(root=None):
    """The rows of puzzles/index.json in the tree at `root` (this repo); [] when it has none or it is unreadable."""
    import prereset_plan
    root = Path(root or Path(__file__).resolve().parent.parent)
    return prereset_plan.index_rows(root / "puzzles" / "index.json")


def require_full_corpus(path=None, root=None):
    """Raise unless the live release state may be written from this tree. A run from a sparse tree once
    overwrote the live state with the 161 ids that tree could see, so every other puzzle's day count began
    again; a run from the main checkout, which has no puzzles/index.json, saw 159 clues-only puzzles and did
    the same (12-15). Only a tree that is no sparse checkout and holds an index with rows writes it: the
    burn's own tree (~/.cryptic-teacher/prereset_backfill, which the job's worktree setup, nightly_worktree.sh,
    fills with the index), where the burn's refresh runs. A state file somewhere else (a test's) is not the live one."""
    if path is not None and Path(path) != state_path():
        return
    if not full_corpus(root):
        raise RuntimeError("refusing to write the live cold release state from a sparse checkout: it sees only "
                           "part of the corpus. Run it from the burn's tree (~/.cryptic-teacher/prereset_backfill; "
                           "the burn's refresh does).")
    if not index_rows_of(root):
        raise RuntimeError("refusing to write the live cold release state from a tree with no puzzles/index.json "
                           "rows (the main checkout has none): it would take the clues-only puzzles for the whole "
                           "held set and begin every other day count again. Run it from the burn's tree "
                           "(~/.cryptic-teacher/prereset_backfill; the burn's refresh does).")


HOLD_SINCE = datetime.date(2026, 12, 10)
C_DAYS, B_DAYS, A_DAYS = 7, 14, 14
C_NOT_BEFORE = HOLD_SINCE + datetime.timedelta(days=7)
#: A status c puzzle whose filed puzzle holds at least this share of its answers is released at once (see mostly_answered).
MOSTLY = 0.8
#: The day each COLD_HOLD set stops holding, keyed by the prefix of the line's why. Owner 12-15: no cold-solve hold is
#: open-ended ("if you've looked hard and haven't found a solution we can cold solve"). A line holds while today is before its
#: end; after it the status c rule applies. A why with any other prefix ends HOLD_END_DEFAULT, never later than a known set.
HOLD_ENDS = {"recheck": datetime.date(2026, 12, 17), "recover": datetime.date(2026, 12, 22)}
HOLD_END_DEFAULT = min(HOLD_ENDS.values())
#: id, tab, why: puzzles whose printed solution was looked for and is nowhere we can reach. The only road to status n.
NO_SOURCE = Path(__file__).resolve().parent / "data" / "no_solution_source.tsv"
#: id, tab, why: status c puzzles held past C_NOT_BEFORE because their printed solution may still be found. "recover:"
#: ids have their solution grids being recovered from the scans; "recheck:" ids wait only for the scan recheck's report.
#: Either set drops by a filter on the why, and each stops by itself on its HOLD_ENDS date.
COLD_HOLD = Path(__file__).resolve().parent / "data" / "cold_hold.tsv"
#: Series with no edition rule (blog-, setter-, book- or PDF-keyed): status u until a key lands or NO_SOURCE rules it out.
UNVERIFIED = {"genius", "toughie", "iosconcise", "nation", "cyclops", "azed", "book", "tls", "timesclub", "timesquick"}
#: A host date the paper did not print (a holiday) hands its solution to the next issue, at most this many days on.
NO_ISSUE, ROLL_DAYS = "no issue that day", 7
#: The old Guardian cryptic (series "cryptic", 1971-98): the next issue's archive.org scan prints the solution.
GUARDIAN = {"cryptic": (1, 2)}
#: series -> Gale product whose later issue prints its solution (solution_serving.host_dates gives the dates).
GALE = {"times": "TTDA", "telegraph": "TGRH", "ftcryptic": "FTHA", "independent": "INDA",
        "sundaytel": "TGRH", "sundaytimes": "STHA", "beelzebub": "INDA", "indysunday": "INDA"}
#: The ledger family of a series' editions (family()).
FAMILY = {"beelzebub": "indysunday"}


def no_source():
    """{puzzle id: why} of NO_SOURCE."""
    if not NO_SOURCE.exists():
        return {}
    rows = (line.split("\t", 1) for line in NO_SOURCE.read_text(encoding="utf-8").splitlines() if "\t" in line)
    return {pid: why for pid, why in rows}


def hold_end(why):
    """The day the COLD_HOLD line with this `why` stops holding (HOLD_ENDS by the prefix before its colon, else HOLD_END_DEFAULT)."""
    prefix = why.split(":", 1)[0].strip().lower() if ":" in why else ""
    return HOLD_ENDS.get(prefix, HOLD_END_DEFAULT)


def held_list(today=None):
    """{puzzle id: why} of COLD_HOLD lines still holding on `today` (read each call: a test points COLD_HOLD at a temp
    file). A line whose end date (hold_end) has come holds nothing, whether or not anyone deleted it."""
    if not COLD_HOLD.exists():
        return {}
    today = today or datetime.date.today()
    rows = (line.split("\t", 1) for line in COLD_HOLD.read_text(encoding="utf-8").splitlines() if "\t" in line)
    return {pid: why for pid, why in rows if today < hold_end(why)}


def answered_count(pid):
    """(answers the filed puzzle holds, its entries) read from the puzzle file itself, or None when it has no file (a
    clues-only puzzle) or cannot be read. The answers are the source's own (provenance.printed_answers: under a model's
    solve only the ones it was given). The index's `partial` is no help: a scan-filed puzzle has blanks but lists none."""
    import provenance
    import puzzle_paths
    from fetch_puzzle import read_puzzle_file
    from groups import entry_id
    try:
        path = puzzle_paths.find(pid)
        puzzle = read_puzzle_file(path) if path else None
    except (SystemExit, OSError, ValueError):
        return None
    entries = (puzzle or {}).get("entries") or []
    if not entries:
        return None
    printed = provenance.printed_answers(puzzle)
    return sum(1 for e in entries if (printed.get(entry_id(e)) or "").strip()), len(entries)


def mostly_answered(counts):
    """Whether (answers, entries) is at least MOSTLY of the entries answered: the printed solution was found and read, and
    only a few lights are missing."""
    return bool(counts) and counts[1] > 0 and counts[0] >= MOSTLY * counts[1] - 1e-9


def family(item):
    """The series family an edition item (ledger key's folder) belongs to, or None."""
    s = item.lower()
    for key, fam in (("sundaytimes", "sundaytimes"), ("sundaytelegraph", "sundaytel"),
                     ("independentsunday", "indysunday"), ("independent", "independent"),
                     ("telegraph", "telegraph"), ("financialtimes", "ftcryptic"), ("galeft", "ftcryptic"),
                     ("theguardian", "cryptic"), ("galetimes", "times"), ("newsuk", "times"), ("per_times", "times"), ("galetls", "tls")):
        if key in s:
            return fam
    return None


def host_dates(series, day):
    """[date] of the editions that may print the `series` puzzle of `day`, likeliest first."""
    import file_archive_org_puzzles as fa
    import solution_serving
    if series == fa.SERIES:
        return list(fa.host_days(day))
    lags = solution_serving.LAGS.get(series, {}).get(day.weekday(), solution_serving.NEXT_ISSUE)
    if series == "ftcryptic" and day.year >= 1995 and day.weekday() not in (0, 5, 6):
        lags = solution_serving.NEXT_ISSUE
    if series in ("beelzebub", "indysunday"):
        lags = (7,)
    return [day + datetime.timedelta(days=k) for k in lags]


def facts():
    """What the classifier reads off disk: the laid-out editions, the ledger's read editions, Gale's cached
    lookups and Trove's index. Loaded once (tens of seconds); the cache file means a caller loads it once a day."""
    import gale_docs
    import gale_inbox
    laid = set(gale_inbox.editions())
    read = set()
    for key in gale_inbox.ledger_summary():
        item, _, rest = key.partition("/")
        fam = family(item)
        if fam:
            read.add((fam, rest[:10]))
    docs = {k: v.get("why") for k, v in gale_docs.load().items() if v.get("why")}
    return {"laid": laid, "read": read, "docs": docs}


def trove_facts():
    """({date: [(article id, title)]} of the Canberra index's crossword-page hits, {article ids the Trove ledger holds}).
    From 1982 the paper prints "Yesterday's solution" as a grid inside the NEXT day's crossword page article (measured
    12-10 on 1985's index), so that article, not a separate "Solution" one, is the solution's page."""
    import scan_queue
    sols = {}
    import downloads
    for path in sorted((downloads.TROVE / "index").glob("*.jsonl")):
        for line in open(path, encoding="utf-8"):
            h = json.loads(line)
            if re.search(r"crossword|cryptic|quick|olution", h.get("title") or "", re.I) \
                    and not re.search(r"quiz", h["title"], re.I):
                day = datetime.datetime.strptime(h["date"], "%A %d %B %Y").date()
                sols.setdefault(day, []).append((str(h["id"]), h["title"]))
    done = {str(a) for a in scan_queue._kept(scan_queue.LEDGERS["trove"], trove=True)}
    return sols, done


def gale_status(series, host, fx):
    """(status, edition, why) of one Gale host date."""
    import gale_inbox
    prod = GALE[series]
    if prod == "TTDA":
        item, years = gale_inbox.ITEM.format(host.year), gale_inbox.YEARS
    else:
        other = gale_inbox.other_of(prod, host)
        item, years = other.item.format(host.year), other.years
    edition = f"{item}/{host.isoformat()}"
    if host.year not in years:
        return "u", edition, f"Gale {prod} holds no {host.year}: a blog or another archive may"
    fam = FAMILY.get(series, series)
    if (fam, host.isoformat()) in fx["read"]:
        return "c", edition, "edition read"
    if edition in fx["laid"]:
        return "b", edition, "page downloaded, no ledger row"
    why = fx["docs"].get(f"{prod}/{host.isoformat()}")
    if why:
        return "u", edition, f"Gale: {why}"
    return "a", edition, "page not downloaded"


def rolled(series, host, fx):
    """gale_status of `host`, or of the next printed issue when Gale says none came out that day."""
    for k in range(ROLL_DAYS + 1):
        got = gale_status(series, host + datetime.timedelta(days=k), fx)
        if NO_ISSUE not in got[2]:
            return got
    return gale_status(series, host, fx)


def classify(row, fx, trove=None):
    """{"id", "edition", "how", "status"} for one held puzzle row (fx from facts(), trove from trove_facts())."""
    import series as series_meta
    pid = row["id"]
    ser = series_meta.parse_id(pid)[0]
    out = {"id": pid, "series": ser, "edition": "-", "how": "", "status": "u"}
    day = series_meta.puzzle_day(row)
    why_none = no_source().get(pid)
    if why_none:
        out.update(status="n", how=why_none)
    elif ser == "canberra" and day:
        sols, done = trove
        import puzzle_paths
        import trove_pairs
        try:
            path = puzzle_paths.find(pid)
        except SystemExit:
            path = None
        # The next day's article of the puzzle's own series (English / Australian / Quick differ) prints it.
        own = trove_pairs.own_series(path, lambda a: next((t for x, t in sols.get(day, ()) if x == a), None))
        found = [(d, a, t) for a, d, t in trove_pairs.candidates(lambda d: sols.get(d, ()), own, day)]
        if not found:
            out.update(status="a", edition=f"trove/{(day + datetime.timedelta(days=1)).isoformat()}",
                       how="Canberra prints 'Yesterday's solution' on the next day's page of the puzzle's own series; "
                           "Trove's index holds no such article for the next day")
        else:
            # Any of the next days' pages read counts; else one cached and not read.
            d, a, t = next(((d, a, t) for d, a, t in found if a in done), found[0])
            out.update(status="c" if a in done else "b", edition=f"trove/{a}/{d.isoformat()}",
                       how=f"next crossword page '{t}' of {d} prints the solution" + (", read by the Trove filer" if a in done else ", cached, not read"))
    elif ser in GUARDIAN and day:
        hosts = [day + datetime.timedelta(days=k) for k in GUARDIAN[ser]]
        got = next((h for h in hosts if ("cryptic", h.isoformat()) in fx["read"]), None)
        out.update(status="c" if got else "a", edition=f"TheGuardian/{(got or hosts[0]).isoformat()}",
                   how="Guardian archive.org scan " + ("read, no solution taken" if got else "not read or not held: fetch_archive_org_editions"))
    elif ser in UNVERIFIED:
        out.update(status="u", how="blog- or setter-keyed: no source confirmed, none proven absent; held "
                                   f"{A_DAYS} days for a blog/archive find")
    elif ser in ("listener", "mephisto", "timesjumbo"):
        out.update(status="a", how="Gale solution report/page via gale_fetch kinds (LISTENER/MEPHISTO/JUMBO solution kinds)")
    elif ser in GALE and day:
        hosts = [rolled(ser, h, fx) for h in host_dates(ser, day)]
        live = [h for h in hosts if h[0] != "u"]
        st, ed, why = (live or hosts)[0]
        out.update(status=st, edition=ed, how=f"{why}; solution due {', '.join(h.isoformat() for h in host_dates(ser, day))}")
    elif ser in GALE:
        out["how"] = "no date: no host edition can be named"
    else:
        out["how"] = "no host rule and no fetch for this series"
    return out


def released(rows, today=None, state=None):
    """The ids of `rows` the hold lets go to a cold solve: recent puzzles (the prize key is not out yet), and
    those refresh() found releasable, except a status c puzzle of COLD_HOLD still holding today (the state may record
    one released before the list named it) that is not mostly answered. Reads the state file and the list only."""
    today = today or datetime.date.today()
    from fetch_puzzle import still_worth_refreshing
    st = _load(state) or {}
    got, mostly = st.get("released", {}), st.get("mostly", {})
    held = held_list(today)
    return {r["id"] for r in rows
            if (r["id"] in got and not (got[r["id"]] == "c" and r["id"] in held and r["id"] not in mostly))
            or still_worth_refreshing(r)}


def _load(path=None):
    try:
        return json.loads(Path(path or state_path()).read_text())
    except (OSError, ValueError):
        return {}


def releasable(status, since, today, pending=False):
    """Whether a puzzle that has been in `status` since `since` is let go today (see the module doc)."""
    days = (today - since).days
    if status == "n":
        return True
    if status == "c":
        return not pending and days >= C_DAYS and today >= C_NOT_BEFORE
    return days >= (B_DAYS if status == "b" else A_DAYS)


def classify_rows(rows, fx=None, trove=None):
    """classify() of each held row, reading the facts off disk (nothing is written)."""
    fx = fx or facts()
    trove = trove or (trove_facts() if any(r["id"].startswith("canberra-") for r in rows) else ({}, set()))
    return [classify(r, fx, trove) for r in rows]


def refresh(rows, pending=(), today=None, state=None, classified=None, fx=None, trove=None, answered=None):
    """Classify the held `rows` (unless `classified`), count the days each has stood in its status, write the
    release state and return the classification. A puzzle of COLD_HOLD still holding today is pending whatever the
    caller says: a status c puzzle on it is not released. A status c puzzle whose filed puzzle is mostly answered
    (mostly_answered; `answered(id)` -> (answers, entries), default answered_count) is released at once, pending or
    not, and recorded under the state's "mostly" {id: [answers, entries]} for released() to read."""
    require_full_corpus(state)
    today = today or datetime.date.today()
    prev = _load(state).get("since", {})
    if classified is None:
        classified = classify_rows(rows, fx, trove)
    pending, since, rel, mostly = set(pending) | set(held_list(today)), {}, {}, {}
    answered = answered or answered_count
    for c in classified:
        was = prev.get(c["id"])
        since[c["id"]] = was if was and was[0] == c["status"] else [c["status"], today.isoformat()]
        counts = answered(c["id"]) if c["status"] == "c" else None
        if mostly_answered(counts):
            mostly[c["id"]] = list(counts)
        if c["id"] in mostly or releasable(c["status"], datetime.date.fromisoformat(since[c["id"]][1]), today,
                                           c["id"] in pending):
            rel[c["id"]] = c["status"]
    path = Path(state or state_path())
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"at": time.time(), "released": rel, "mostly": mostly, "since": since}))
    os.replace(tmp, path)
    return classified


def priority(pid):
    """1: a puzzle with no answers anywhere. 2: a Canberra copy waiting to fold (reprints.pending) into a Times
    original whose answers are a model's: its printed key would check them, so it comes after every puzzle with
    none (fetch_trove.wanted_puzzles and wanted_articles take priority 1 first)."""
    import fetch_puzzle
    import puzzle_paths
    import reprints
    if not pid.startswith("canberra-") or pid not in reprints.pending():
        return 1
    try:
        original = reprints.original_of(fetch_puzzle.read_puzzle_file(puzzle_paths.find(pid)))
        held = fetch_puzzle.read_puzzle_file(puzzle_paths.find(original)) if original else None
    except (SystemExit, OSError, ValueError, KeyError):
        return 1
    return 2 if held and (held.get("solutions") or {}).get("origin") == "model" else 1


def write_tsv(path, classified):
    """The wanted-solutions list: id, edition, how we know, status, priority (1: puzzles with no answers; 2: a
    Canberra copy of a Times puzzle whose answers are a model's, priority())."""
    with open(path, "w", encoding="utf-8") as f:
        f.write("id\tedition\thow\tstatus\tpriority\n")
        for c in sorted(classified, key=lambda c: (c["series"], c["id"])):
            f.write(f"{c['id']}\t{c['edition']}\t{c['how']}\t{c['status']}\t{priority(c['id'])}\n")


def no_answers(pid):
    """The tests' answer count: no puzzle file is read (an id like times-1 may well be filed in a full checkout)."""
    return None


def self_test_hold():
    """The failures of the COLD_HOLD checks and of --tsv being list only, all on temp paths (module attributes
    are set on the imported module, the one prereset_plan.cold_hold calls, and put back)."""
    import importlib
    import tempfile
    sw = importlib.import_module("solutions_wanted")
    import prereset_plan
    d = datetime.date
    bad = []
    day = "1950-01-02"
    rows = [{"id": "times-1", "date": day}, {"id": "times-2", "date": day}, {"id": "times-3", "date": day},
            {"id": "book-1"}, {"id": "times-4", "date": day}, {"id": "times-5", "date": day, "hasSolutions": True}]
    cl = [{"id": r["id"], "series": r["id"].split("-")[0], "status": "c", "edition": "e", "how": ""} for r in rows]
    cl[3]["status"] = "n"
    saved = (sw.COLD_HOLD, sw.state_path, sw.refresh, sw.classify_rows, prereset_plan.held_rows, sys.argv, sw.HOLD_ENDS,
             sw.HOLD_END_DEFAULT)
    try:
        with tempfile.TemporaryDirectory() as t:
            lst, st, live = Path(t) / "hold.tsv", Path(t) / "s.json", Path(t) / "live.json"
            # times-1..2 listed c (one per set), book-1 listed n, times-4 a listed hand request, times-5 listed with
            # answers; times-3 is a c puzzle off the list.
            lst.write_text("times-1\trecover: a\ntimes-2\trecheck: b\nbook-1\trecover: c\ntimes-4\trecover: d\n"
                           "times-5\trecover: e\n", encoding="utf-8")
            sw.COLD_HOLD, sw.state_path = lst, lambda: live
            # The end dates are the next block's business; here the sets hold for good (a run on any real day).
            sw.HOLD_ENDS, sw.HOLD_END_DEFAULT = {k: d(2999, 1, 1) for k in saved[6]}, d(2999, 1, 1)
            if sw.held_list() != {"times-1": "recover: a", "times-2": "recheck: b", "book-1": "recover: c",
                                  "times-4": "recover: d", "times-5": "recover: e"}:
                bad.append("held_list reads id, tab, why")
            sw.refresh(rows, today=d(2026, 12, 10), state=st, classified=cl, answered=no_answers)
            for today in (d(2026, 12, 17), d(2027, 3, 1)):
                sw.refresh(rows, today=today, state=st, classified=cl, answered=no_answers)
                got = sw.released(rows, today, st)
                if got != {"times-3", "book-1"}:
                    bad.append(("a listed c puzzle is held, an unlisted c and a listed n are let go", today, got))
            # A state that recorded a listed c puzzle released before the list named it cannot let it through.
            old = Path(t) / "old.json"
            old.write_text(json.dumps({"at": 0, "released": {"times-1": "c", "times-3": "c", "book-1": "n"}, "since": {}}))
            if sw.released(rows, today=d(2027, 3, 1), state=old) != {"times-3", "book-1"}:
                bad.append("a released id in the state slipped through the list")
            # The burn's gate: the listed c puzzle stays held, the hand request and the puzzle with answers do not.
            cur = Path(t) / "cur.json"   # the state the gate reads: a copy, so refresh(state=st) is no live write
            cur.write_text(st.read_text())
            sw.state_path = lambda: cur
            held = prereset_plan.cold_hold(rows, asked=["times-4"])
            if held != {"times-1", "times-2"}:
                bad.append(("cold_hold with the list", held))
            # Dropping a set: only the recheck lines go, those puzzles follow the release rule again.
            lst.write_text("".join(l for l in lst.read_text().splitlines(True) if "recheck:" not in l))
            sw.refresh(rows, today=d(2027, 3, 1), state=st, classified=cl, answered=no_answers)
            if sw.released(rows, d(2027, 3, 1), st) != {"times-2", "times-3", "book-1"}:
                bad.append("dropping the recheck set lets only it go")
            lst.write_text("")
            sw.refresh(rows, today=d(2027, 3, 1), state=st, classified=cl, answered=no_answers)
            if sw.released(rows, d(2027, 3, 1), st) != {"times-1", "times-2", "times-3", "book-1", "times-4", "times-5"}:
                bad.append("an empty list holds nothing")
            # A caller's own pending ids still hold, listed or not.
            sw.refresh(rows, pending={"times-3"}, today=d(2027, 3, 1), state=st, classified=cl, answered=no_answers)
            if "times-3" in sw.released(rows, d(2027, 3, 1), st):
                bad.append("a caller's pending id holds")
            bad += self_test_ends(sw, lst, st, rows, cl)
            bad += self_test_mostly(sw, rows, cl, Path(t))
            # --tsv lists and writes no state.
            def boom(*a, **k):
                raise AssertionError("--tsv refreshed the state")
            sw.refresh, prereset_plan.held_rows = boom, lambda: []
            sw.classify_rows = lambda held, *a: cl[:1]
            sys.argv = ["solutions_wanted.py", "--tsv", str(Path(t) / "want.tsv")]
            before = cur.read_text()
            try:
                rc = sw.main()
            except AssertionError as err:
                rc = err
            if rc != 0 or live.exists() or cur.read_text() != before or not (Path(t) / "want.tsv").exists():
                bad.append(("--tsv is list only", rc))
    finally:
        (sw.COLD_HOLD, sw.state_path, sw.refresh, sw.classify_rows, prereset_plan.held_rows, sys.argv, sw.HOLD_ENDS,
         sw.HOLD_END_DEFAULT) = saved
    return [("hold",) + (b if isinstance(b, tuple) else (b,)) for b in bad]


def self_test_ends(sw, lst, st, rows, cl):
    """The failures of the hold's end dates: "recheck:" lines stop on 12-17, "recover:" on 12-22, an unknown prefix
    (or none) on the earlier of the two, in held_list, refresh and released alike, with no line deleted."""
    d = datetime.date
    bad = []
    if (sw.hold_end("recheck: x"), sw.hold_end("recover: x"), sw.hold_end("whatever: x"), sw.hold_end("no prefix")) != (
            d(2026, 12, 17), d(2026, 12, 22), d(2026, 12, 17), d(2026, 12, 17)):
        bad.append("hold_end by the why's prefix, an unknown one ends too")
    lst.write_text("times-1\trecover: a\ntimes-2\trecheck: b\ntimes-3\tother: c\n", encoding="utf-8")
    sw.HOLD_ENDS = {"recheck": d(2026, 12, 17), "recover": d(2026, 12, 22)}
    sw.HOLD_END_DEFAULT = min(sw.HOLD_ENDS.values())
    for today, want in ((d(2026, 12, 16), {"times-1", "times-2", "times-3"}), (d(2026, 12, 17), {"times-1"}),
                        (d(2026, 12, 21), {"times-1"}), (d(2026, 12, 22), set())):
        if set(sw.held_list(today)) != want:
            bad.append(("held_list on", today, sorted(sw.held_list(today))))
    # c puzzles, 7 days in c from 12-10: held until their set's end, then the status c rule applies.
    cs = [dict(c, status="c") for c in cl]
    sw.refresh(rows, today=d(2026, 12, 10), state=st, classified=cs, answered=no_answers)
    for today, want in ((d(2026, 12, 16), set()), (d(2026, 12, 17), {"times-2", "times-3"}),
                        (d(2026, 12, 21), {"times-2", "times-3"}),
                        (d(2026, 12, 22), {"times-1", "times-2", "times-3", "times-4", "times-5"})):
        sw.refresh(rows, today=today, state=st, classified=cs, answered=no_answers)
        got = sw.released(rows, today, st) & {"times-1", "times-2", "times-3", "times-4", "times-5"}
        want = want | ({"times-4", "times-5"} if today >= d(2026, 12, 17) else set())
        if got != want:
            bad.append(("refresh and released on", today, sorted(got), sorted(want)))
    # released() alone honours the date: a state that recorded the c puzzles released before the list named them.
    old = st.with_name("old.json")
    old.write_text(json.dumps({"at": 0, "released": {"times-1": "c", "times-2": "c"}, "since": {}}))
    for today, want in ((d(2026, 12, 16), set()), (d(2026, 12, 17), {"times-2"}), (d(2026, 12, 22), {"times-1", "times-2"})):
        if sw.released(rows[:2], today, old) != want:
            bad.append(("released() on", today, sorted(sw.released(rows[:2], today, old))))
    return [(b if isinstance(b, tuple) else (b,)) for b in bad]


def self_test_mostly(sw, rows, cl, tmp):
    """The failures of the mostly-answered release: a status c puzzle with at least 80% of its answers is released
    at once (before C_NOT_BEFORE, listed, pending), one below it, a status a one and one with no file are not; the
    count reads the puzzle file, not the index."""
    d = datetime.date
    bad = []
    st = tmp / "mostly.json"
    lst = tmp / "mostly_hold.tsv"
    lst.write_text("times-1\trecover: a\ntimes-2\trecover: b\n", encoding="utf-8")
    saved = sw.COLD_HOLD
    sw.COLD_HOLD = lst
    try:
        counts = {"times-1": (8, 10), "times-2": (7, 10), "times-3": (10, 10), "times-4": (9, 10), "times-5": None}
        cs = [dict(c, status="a" if c["id"] == "times-4" else "c") for c in cl[:5]]
        sw.refresh(rows[:5], pending={"times-1"}, today=d(2026, 12, 11), state=st, classified=cs,
                   answered=counts.get)
        got = sw.released(rows[:5], d(2026, 12, 11), st)
        if got != {"times-1", "times-3"}:
            bad.append(("mostly answered", sorted(got), "want times-1 (80%, listed and pending) and times-3"))
        if sorted(json.loads(st.read_text())["mostly"]) != ["times-1", "times-3"]:
            bad.append("the state records the mostly answered ids")
    finally:
        sw.COLD_HOLD = saved
    for pair, want in (((0, 0), False), ((4, 5), True), ((79, 100), False), ((80, 100), True), (None, False)):
        if sw.mostly_answered(pair) is not want:
            bad.append(("mostly_answered", pair))
    # answered_count reads the puzzle file (a scan-filed puzzle lists no blanks) and counts only the source's answers.
    import puzzle_paths
    import fetch_puzzle
    saved_find, saved_read = puzzle_paths.find, fetch_puzzle.read_puzzle_file
    ent = lambda n, sol: {"number": n, "direction": "across", "solution": sol}
    files = {"a-1": {"id": "a-1", "entries": [ent(1, "ABC"), ent(2, ""), ent(3, "DEF"), ent(4, "GHI")]},
             "a-2": {"id": "a-2", "entries": []}}
    puzzle_paths.find = lambda pid: pid if pid in files else None
    fetch_puzzle.read_puzzle_file = lambda path: files[path]
    try:
        if sw.answered_count("a-1") != (3, 4) or sw.answered_count("a-2") is not None or sw.answered_count("a-9") is not None:
            bad.append(("answered_count", sw.answered_count("a-1"), sw.answered_count("a-2"), sw.answered_count("a-9")))
    finally:
        puzzle_paths.find, fetch_puzzle.read_puzzle_file = saved_find, saved_read
    return [("mostly",) + (b if isinstance(b, tuple) else (b,)) for b in bad]


def self_test():
    d = datetime.date
    bad = []
    for status, since, today, pending, want in (
            ("n", d(2026, 12, 10), d(2026, 12, 10), False, True),
            ("c", d(2026, 12, 10), d(2026, 12, 16), False, False),   # before the grace week
            ("c", d(2026, 12, 10), d(2026, 12, 17), False, True),
            ("c", d(2026, 12, 17), d(2026, 12, 20), False, False),   # a reread restarted the count
            ("c", d(2026, 12, 1), d(2026, 12, 20), True, False),     # a reread is pending
            ("b", d(2026, 12, 10), d(2026, 12, 23), False, False),
            ("b", d(2026, 12, 10), d(2026, 12, 24), False, True),    # B_DAYS 14: the earliest is 12-24
            ("a", d(2026, 12, 10), d(2026, 12, 23), False, False),
            ("a", d(2026, 12, 10), d(2026, 12, 24), False, True)):   # A_DAYS 14
        if releasable(status, since, today, pending) != want:
            bad.append((status, since, today, pending, want))
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        st = Path(t) / "s.json"
        rows = [{"id": "times-1", "date": "1950-01-02"}, {"id": "times-2", "date": "1950-01-03"},
                {"id": "book-1"}]
        cl = [{"id": "times-1", "series": "times", "status": "c", "edition": "e", "how": ""},
              {"id": "times-2", "series": "times", "status": "a", "edition": "e", "how": ""},
              {"id": "book-1", "series": "book", "status": "n", "edition": "-", "how": ""}]
        refresh(rows, today=d(2026, 12, 10), state=st, classified=cl, answered=no_answers)
        if released(rows, d(2026, 12, 10), st) != {"book-1"}:
            bad.append("n released, c and a held")
        refresh(rows, today=d(2026, 12, 17), state=st, classified=cl, answered=no_answers)
        if released(rows, d(2026, 12, 17), st) != {"book-1", "times-1"}:
            bad.append("c released after its week")
        cl[1]["status"] = "b"   # the page was fetched: the count starts again
        refresh(rows, today=d(2027, 2, 1), state=st, classified=cl, answered=no_answers)
        if "times-2" in released(rows, d(2027, 2, 1), st):
            bad.append("a status change restarts the count")
        if released([{"id": "times-9", "date": datetime.date.today().isoformat()}], state=st) != {"times-9"}:
            bad.append("a recent prize puzzle stays cold-solvable")
    import subprocess
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(["git", "init", "-q", t], check=True)
        if not full_corpus(t):
            bad.append("a plain repo is the full corpus")
        subprocess.run(["git", "config", "core.sparseCheckout", "true"], cwd=t, check=True)
        if full_corpus(t):
            bad.append("a sparse checkout is not")
        try:
            require_full_corpus(None, t)
            bad.append("a sparse tree wrote the live state")
        except RuntimeError:
            pass
        require_full_corpus(Path(t) / "s.json", t)   # a state elsewhere is not the live one
    # The live state is written only from a tree whose puzzles/index.json has rows (the main checkout has none).
    for body, writes in ((None, False), ('{"puzzles": [], "unlisted": []}', False), ("not json", False),
                         ('{"puzzles": [{"id": "times-1"}]}', True)):
        with tempfile.TemporaryDirectory() as t:
            subprocess.run(["git", "init", "-q", t], check=True)
            if body is not None:
                (Path(t) / "puzzles").mkdir()
                (Path(t) / "puzzles" / "index.json").write_text(body)
            try:
                require_full_corpus(None, t)
                wrote = True
            except RuntimeError:
                wrote = False
            if wrote != writes:
                bad.append(("live state write with the index", body, wrote))
            require_full_corpus(Path(t) / "s.json", t)   # a test's state needs no index
    bad += self_test_hold()
    if family("GaleFT1972UKEnglish") != "ftcryptic" or family("GaleSundayTimes1990UKEnglish") != "sundaytimes":
        bad.append("family")
    fx = {"laid": set(), "read": {("times", "1975-01-02")}, "docs": {"TTDA/1975-01-01": "Gale has no issue that day",
                                                                     "TTDA/1976-03-03": "no crossword in the issue's contents"}}
    for day, want in (("1974-12-31", "c"), ("1976-03-02", "u"), ("2019-06-06", "u")):
        if classify({"id": "times-0", "date": day}, fx)["status"] != want:
            bad.append(("classify", day, want))
    for b in bad:
        print("FAIL solutions_wanted", b, file=sys.stderr)
    return len(bad)


def main():
    if "--self-test" in sys.argv:
        return 1 if self_test() else 0
    if "--tsv" in sys.argv:
        # List only: the release state is the burn's (prereset_plan.refresh_release), never written from here.
        import prereset_plan
        classified = classify_rows(prereset_plan.held_rows())
        write_tsv(sys.argv[sys.argv.index("--tsv") + 1], classified)
        import collections
        for k, v in sorted(collections.Counter((c["series"], c["status"]) for c in classified).items()):
            print(*k, v)
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
