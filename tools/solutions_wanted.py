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

Release rule (released). Owner 12-15: nothing waits for nothing ("if you aren't actively looking for a solution how is
waiting helpful"), so only a puzzle whose solution is really being looked for waits, and only to a date:
  * COLD_HOLD (tools/data/cold_hold.tsv: id, until, why) is the only record of that looking. A line holds its puzzle
    from a cold solve; a fourth column `all` holds it from hints too (hold_lines),
    whatever its status and however recent it is, on every day before `until` (YYYY-MM-DD, exclusive). From that day it
    holds nothing, with nobody editing the file. A line without a valid date holds nothing and fails the self-test
    (hold_errors): no hold is open-ended. A pending reread (an open request or a registered fix reason) that is not on
    the list holds nothing here. The list stops nothing else: hand requests (burn_requests.json) and a puzzle that gains
    answers are as before.
  * every other puzzle is released at once, whatever its status. No day count: nobody is searching for it.
  * a recent puzzle (fetch_puzzle.still_worth_refreshing: inside the 90-day refresh window) is cold-solvable without
    having been classified: a prize puzzle's key is not printed yet, so no solution exists.
  * a puzzle whose filed puzzle already holds at least MOSTLY (80%) of its answers is released even if listed:
    its printed solution was found and read, only a few lights are missing. refresh() counts the answers from the puzzle
    file of each listed or status c puzzle (answered_count: the index's `partial` is unreliable for a scan-filed puzzle,
    which has blanks but lists none) and records the ids under the state's "mostly"; released() reads that, and the
    queue solves them first (prereset_plan.head_of_queue). The solve keeps the filed answers and asks only for the blank
    lights (solve_packet.py gives each as "printed answer ... your fill must agree"; apply_solution.check_printed refuses
    a fill that changes one).
  The state's "released" holds every puzzle refresh() judged, listed or not; released() applies the list on the day it is
  asked, so a new line holds at once and an expired one lets go at once.
  refresh() re-evaluates; the burn's run start and the nightly call it (prereset_plan.refresh_release: every
  RELEASE_EVERY, and at once when the state's `sig` (rules_sig: this file, the hold list, the day) differs), and
  released() only reads what it left, so a launch guard is cheap. State: state_path().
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


#: A puzzle whose filed puzzle holds at least this share of its answers is released even if listed (see mostly_answered).
MOSTLY = 0.8
#: id, tab, why: puzzles whose printed solution was looked for and is nowhere we can reach. The only road to status n.
NO_SOURCE = Path(__file__).resolve().parent / "data" / "no_solution_source.tsv"
#: The hold list, tracked so every machine's checkout shares it. One puzzle a line, tab-separated:
#:     id, until (YYYY-MM-DD, exclusive), why            held from a cold solve until that day
#:     id, until (YYYY-MM-DD, exclusive), why, all       held from everything until that day: cold solve, hints, redo
#: A line without `all` is for a puzzle whose printed solution is being looked for; `all` is for one no run may read yet
#: (its clues are being read again). A full hold ranks as a --hold row of tools/failed_inputs.py does, over hand
#: requests too, and every picker asks it there (full_held). Runs in flight finish. CT_HOLD_FILE: the tests' list.
COLD_HOLD = Path(os.environ.get("CT_HOLD_FILE") or Path(__file__).resolve().parent / "data" / "cold_hold.tsv")
#: The fourth column of a full hold.
FULL = "all"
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


def hold_lines():
    """({puzzle id: (until, why, full)}, [what is wrong with a line]) of COLD_HOLD (read each call: a test points COLD_HOLD at
    a temp file). A wrong line is in no hold."""
    holds, errors = {}, []
    text = COLD_HOLD.read_text(encoding="utf-8") if COLD_HOLD.exists() else ""
    for number, line in enumerate(text.splitlines(), 1):
        parts = line.split("\t")
        until = None
        if (len(parts) == 3 or parts[3:] == [FULL]) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", parts[1]):
            try:
                until = datetime.date.fromisoformat(parts[1])
            except ValueError:
                pass
        if not (until and parts[0].strip() and parts[2].strip()):
            errors.append(f"line {number}: want id, until (YYYY-MM-DD), why and optionally {FULL!r}, tab-separated: {line!r}")
        elif parts[0] in holds:
            errors.append(f"line {number}: {parts[0]} is listed twice")
        else:
            holds[parts[0]] = (until, parts[2], len(parts) == 4)
    return holds, errors


def hold_errors():
    """What is wrong with COLD_HOLD's lines; the self-test fails on any."""
    return hold_lines()[1]


def held_list(today=None):
    """{puzzle id: why} of the COLD_HOLD lines holding on `today`: those whose `until` is after it."""
    today = today or datetime.date.today()
    return {pid: why for pid, (until, why, _) in hold_lines()[0].items() if today < until}


def full_held(today=None):
    """{puzzle id: until} of the full holds (`all`) standing on `today`."""
    today = today or datetime.date.today()
    return {pid: until for pid, (until, _, full) in hold_lines()[0].items() if full and today < until}


def rules_sig(today=None):
    """A short hash of what decides the release: this file, the hold list and the day (a line's date is crossed by the
    clock, not by a commit). The state records it; prereset_plan.refresh_release refreshes at once when it differs."""
    import hashlib
    h = hashlib.sha1()
    for path in (Path(__file__), COLD_HOLD):
        h.update(path.read_bytes() if path.exists() else b"-")
    h.update((today or datetime.date.today()).isoformat().encode())
    return h.hexdigest()[:16]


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
        out.update(status="u", how="blog- or setter-keyed: no source confirmed, none proven absent; "
                                   "open for a blog/archive find")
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
    """The ids of `rows` the hold lets go to a cold solve: those refresh() judged and recent puzzles (the prize key is
    not out yet), less the ones COLD_HOLD holds on `today` (releasable). Reads the state file and the list only."""
    today = today or datetime.date.today()
    from fetch_puzzle import still_worth_refreshing
    st = _load(state) or {}
    got, mostly = st.get("released", {}), st.get("mostly", {})
    held = held_list(today)
    return {r["id"] for r in rows
            if (r["id"] in got or still_worth_refreshing(r)) and releasable(r["id"] in held, r["id"] in mostly)}


def _load(path=None):
    try:
        return json.loads(Path(path or state_path()).read_text())
    except (OSError, ValueError):
        return {}


def releasable(listed, mostly=False):
    """Whether a puzzle is let go (see the module doc): unless the hold list holds it today (`listed`) and it is not
    mostly answered (`mostly`). Its status has no say."""
    return mostly or not listed


def classify_rows(rows, fx=None, trove=None):
    """classify() of each held row, reading the facts off disk (nothing is written)."""
    fx = fx or facts()
    trove = trove or (trove_facts() if any(r["id"].startswith("canberra-") for r in rows) else ({}, set()))
    return [classify(r, fx, trove) for r in rows]


def refresh(rows, today=None, state=None, classified=None, fx=None, trove=None, answered=None):
    """Classify the held `rows` (unless `classified`), write the release state and return the classification. Every
    classified puzzle goes under the state's "released" with its status; released() applies the hold list. A listed or
    status c puzzle whose filed puzzle is mostly answered (mostly_answered; `answered(id)` -> (answers, entries), default
    answered_count) is recorded under the state's "mostly" {id: [answers, entries]}, for released() and the queue's
    order. The state also holds the rules_sig it was made under."""
    require_full_corpus(state)
    today = today or datetime.date.today()
    if classified is None:
        classified = classify_rows(rows, fx, trove)
    listed = set(held_list(today))
    rel, mostly = {}, {}
    answered = answered or answered_count
    for c in classified:
        counts = answered(c["id"]) if c["status"] == "c" or c["id"] in listed else None
        if mostly_answered(counts):
            mostly[c["id"]] = list(counts)
        rel[c["id"]] = c["status"]
    path = Path(state or state_path())
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"at": time.time(), "sig": rules_sig(today), "released": rel, "mostly": mostly}))
    os.replace(tmp, path)
    return classified


def mostly_ids(state=None):
    """The ids the state records as released with most of their answers found (refresh's "mostly"): solved first."""
    return set((_load(state) or {}).get("mostly", {}))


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
    """The failures of the COLD_HOLD checks: each line's own date, a hold whatever the status, the lines refused, the
    mostly-answered release and --tsv being list only, all on temp paths (module attributes are set on the imported
    module, the one prereset_plan.cold_hold calls, and put back). Nothing here reads the live list or the live state."""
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
    every = {r["id"] for r in rows}
    saved = (sw.COLD_HOLD, sw.state_path, sw.refresh, sw.classify_rows, prereset_plan.held_rows, sys.argv)
    try:
        with tempfile.TemporaryDirectory() as t:
            lst, st, live = Path(t) / "hold.tsv", Path(t) / "s.json", Path(t) / "live.json"
            before, short, end = d(2030, 5, 2), d(2030, 5, 20), d(2030, 6, 1)
            # times-1 and book-1 (status n) listed, times-4 a listed hand request, times-5 listed with answers;
            # times-2 has an earlier date of its own; times-3 is off the list.
            lst.write_text(f"times-1\t{end}\ta\ntimes-2\t{short}\tb\nbook-1\t{end}\tc\ntimes-4\t{end}\td\n"
                           f"times-5\t{end}\te\n", encoding="utf-8")
            sw.COLD_HOLD, sw.state_path = lst, lambda: live
            listed = every - {"times-3"}
            for today, want in ((before, listed), (short, listed - {"times-2"}), (end, set()), (d(2999, 1, 1), set())):
                if set(sw.held_list(today)) != want:
                    bad.append(("held_list by each line's date", str(today), sorted(sw.held_list(today))))
            # A listed puzzle waits whatever its status, and each line lets go on its date with no new refresh.
            sw.refresh(rows, today=before, state=st, classified=cl, answered=no_answers)
            for today, want in ((before, {"times-3"}), (short, {"times-3", "times-2"}), (end, every)):
                if sw.released(rows, today, st) != want:
                    bad.append(("released by the list", str(today), sorted(sw.released(rows, today, st))))
            # A recent listed puzzle waits too.
            recent = [{"id": "times-1", "date": d.today().isoformat()}]
            if sw.released(recent, before, st):
                bad.append("a recent puzzle slipped through the list")
            # A state made before the list named a puzzle cannot let it through.
            old = Path(t) / "old.json"
            old.write_text(json.dumps({"at": 0, "released": {"times-1": "a", "times-3": "c", "book-1": "n"}}))
            if sw.released(rows, before, old) != {"times-3"}:
                bad.append("a released id in the state slipped through the list")
            # The burn's gate: listed puzzles stay held, the hand request and the puzzle with answers do not.
            cur = Path(t) / "cur.json"   # the state the gate reads: a copy, so refresh(state=st) is no live write
            far = d(9999, 1, 1)
            lst.write_text("".join(f"{i}\t{far}\twhy\n" for i in sorted(listed)), encoding="utf-8")
            sw.refresh(rows, today=before, state=st, classified=cl, answered=no_answers)
            cur.write_text(st.read_text())
            sw.state_path = lambda: cur
            got = prereset_plan.cold_hold(rows, asked=["times-4"])
            if got != {"times-1", "times-2", "book-1"}:
                bad.append(("cold_hold with the list", got))
            # A line with no valid date is reported and is no hold.
            lst.write_text("times-1\trecover: a\ntimes-2\t2030-13-01\tb\ntimes-3\t\tc\nbook-1\t20300601\td\n"
                           f"times-4\t{end}\t\n\ntimes-5\t{end}\te\ntimes-5\t{end}\tf\n", encoding="utf-8")
            if len(sw.hold_errors()) != 7 or set(sw.held_list(before)) != {"times-5"}:
                bad.append(("lines without a valid date", sw.hold_errors(), sorted(sw.held_list(before))))
            # A full hold (`all`) stops hints and solves, hand requests too; a line without it stops the cold solve
            # alone; an expired one stops neither; the ledger's cached answer notices an edit at once.
            bad += self_test_full(sw, prereset_plan, lst, Path(t) / "skipped.json")
            # An empty list holds nothing.
            lst.write_text("")
            sw.refresh(rows, today=before, state=st, classified=cl, answered=no_answers)
            if sw.released(rows, before, st) != every or sw.hold_errors():
                bad.append("an empty list holds nothing")
            # The rules' signature: stable, and changed by this file's list or the day; refresh records it.
            if sw.rules_sig(before) != sw.rules_sig(before) or sw.rules_sig(before) == sw.rules_sig(end):
                bad.append("rules_sig follows the day")
            was = sw.rules_sig(before)
            lst.write_text(f"times-1\t{end}\ta\n")
            if sw.rules_sig(before) == was:
                bad.append("rules_sig follows the hold list")
            sw.refresh(rows, today=before, state=st, classified=cl, answered=no_answers)
            if json.loads(st.read_text()).get("sig") != sw.rules_sig(before):
                bad.append("the state records the rules' signature")
            bad += self_test_mostly(sw, rows, cl, Path(t))
            # --tsv lists and writes no state.
            def boom(*a, **k):
                raise AssertionError("--tsv refreshed the state")
            sw.refresh, prereset_plan.held_rows = boom, lambda: []
            sw.classify_rows = lambda held, *a: cl[:1]
            sys.argv = ["solutions_wanted.py", "--tsv", str(Path(t) / "want.tsv")]
            before_text = cur.read_text()
            try:
                rc = sw.main()
            except AssertionError as err:
                rc = err
            if rc != 0 or live.exists() or cur.read_text() != before_text or not (Path(t) / "want.tsv").exists():
                bad.append(("--tsv is list only", rc))
    finally:
        sw.COLD_HOLD, sw.state_path, sw.refresh, sw.classify_rows, prereset_plan.held_rows, sys.argv = saved
    return [("hold",) + (b if isinstance(b, tuple) else (b,)) for b in bad]


def self_test_full(sw, prereset_plan, lst, cache):
    """The failures of the full hold, on the temp list `lst` self_test_hold points sw.COLD_HOLD at."""
    import failed_inputs
    bad = []
    past, far = datetime.date(2000, 1, 1), datetime.date(9999, 1, 1)
    ids = ["times-1", "times-2", "times-3"]
    none = {"annotate": {}, "solve": {}}

    def ask():
        return failed_inputs.skipped_all(none, now=1000, cache=cache)

    def queued(got):
        rows = [{"id": i, "series": "times", "annotated": False, "hasSolutions": True} for i in ids]
        return sorted(p["id"] for p in prereset_plan.backlog(rows, got["annotate"], got["solve"]))

    lst.write_text("")
    if ask() != {"annotate": [], "solve": []}:
        bad.append("no hold, nothing skipped")
    lst.write_text(f"times-1\t{far}\twhy\tall\ntimes-2\t{far}\twhy\ntimes-3\t{past}\twhy\tall\n", encoding="utf-8")
    got = ask()   # the same ledger, cache and clock: only the list changed
    if sw.hold_errors() or got != {"annotate": ["times-1"], "solve": ["times-1"]}:
        bad.append(("full hold skipped", got, sw.hold_errors()))
    if queued(got) != ["times-2", "times-3"]:
        bad.append(("a full hold keeps hints off the queue", queued(got)))
    if set(sw.held_list()) != {"times-1", "times-2"}:
        bad.append(("cold solve holds", sorted(sw.held_list())))
    if failed_inputs.skipped(none, "annotate", ["times-2", "times-3"]) or failed_inputs.failed(none, "solve"):
        bad.append("only= and the ledger's own failures")
    drop = prereset_plan.waiting_ids(ids, ("times-2",), ("times-1",), {}, full=failed_inputs.full_held(ids))
    if drop != ["times-1"]:
        bad.append(("the re-plan drops a full hold, a hand request too", drop))
    if prereset_plan.waiting_ids(ids, ("times-1",), (), {}, full={"times-1"}):
        bad.append("a run under way is not dropped")
    lst.write_text(f"times-1\t{far}\twhy\tAll\ntimes-2\t{far}\twhy\t\ntimes-3\t{far}\twhy\tall\tx\n", encoding="utf-8")
    if len(sw.hold_errors()) != 3:
        bad.append(("a fourth column other than `all` is refused", sw.hold_errors()))
    return bad


def self_test_mostly(sw, rows, cl, tmp):
    """The failures of the mostly-answered release: a puzzle with at least 80% of its answers is released though it is
    listed, whatever its status, one below it is not, and the count reads the puzzle file, not the index."""
    bad = []
    st = tmp / "mostly.json"
    lst = tmp / "mostly_hold.tsv"
    today = datetime.date(2030, 5, 2)
    lst.write_text("".join(f"times-{n}\t2030-06-01\twhy\n" for n in (1, 2, 4)), encoding="utf-8")
    saved = sw.COLD_HOLD
    sw.COLD_HOLD = lst
    try:
        counts = {"times-1": (8, 10), "times-2": (7, 10), "times-3": (10, 10), "times-4": (9, 10), "times-5": None}
        cs = [dict(c, status="a" if c["id"] == "times-4" else "c") for c in cl if c["id"] != "book-1"]
        rows = [r for r in rows if r["id"] != "book-1"]
        sw.refresh(rows, today=today, state=st, classified=cs, answered=counts.get)
        got = sw.released(rows, today, st)
        if got != {"times-1", "times-3", "times-4", "times-5"}:
            bad.append(("mostly answered", sorted(got), "want times-1 (80% and listed), times-3, the listed status a times-4 and unlisted times-5"))
        if sw.mostly_ids(st) != {"times-1", "times-3", "times-4"}:
            bad.append(("the state records the mostly answered ids", sorted(sw.mostly_ids(st))))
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
    return [(b if isinstance(b, tuple) else (b,)) for b in bad]


def self_test():
    bad = []
    for listed, mostly, want in ((False, False, True), (True, False, False), (True, True, True), (False, True, True)):
        if releasable(listed, mostly) != want:
            bad.append(("releasable", listed, mostly, want))
    bad += [("cold_hold.tsv", error) for error in hold_errors()]
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        st = Path(t) / "s.json"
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
    if "--held-until" in sys.argv:   # ID: exit 1 and print the date when it is held from everything (pool_refused)
        until = full_held().get(sys.argv[sys.argv.index("--held-until") + 1])
        if until:
            print(until.isoformat())
        return 1 if until else 0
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
