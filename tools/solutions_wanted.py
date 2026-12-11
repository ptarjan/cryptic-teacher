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
    (12-17, a week after the hold began: #cryptic-desktop's reader fixes land first).
  * b: released after B_DAYS (21) in b: nobody has read the downloaded page by then.
  * a, u: released after A_DAYS (45) in a or u: the fetch has had that long (a fetch that finds no issue or no
    crossword turns the host into n at once).
  Days are counted from the day the puzzle was first seen in its current status (a status change, a
  fetch landing or a reread, starts the count again), kept in state_path(). refresh() re-evaluates; the burn's
  run start and the nightly call it, and released() only reads what it left, so a launch guard is cheap.

    python3 tools/solutions_wanted.py --tsv PATH   # classify the held puzzles, refresh the release state, write PATH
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


def require_full_corpus(path=None, root=None):
    """Raise unless the live release state may be written from this tree. A run from a sparse tree once
    overwrote the live state with the 161 ids that tree could see, so every other puzzle's day count began
    again; only a run that sees the full corpus (the main checkout, where the burn's refresh runs) writes it.
    A state file somewhere else (a test's) is not the live one."""
    if path is not None and Path(path) != state_path():
        return
    if not full_corpus(root):
        raise RuntimeError("refusing to write the live cold release state from a sparse checkout: it sees only "
                           "part of the corpus. Run it from the main checkout (the burn's refresh does).")


HOLD_SINCE = datetime.date(2026, 12, 10)
C_DAYS, B_DAYS, A_DAYS = 7, 21, 45
C_NOT_BEFORE = HOLD_SINCE + datetime.timedelta(days=7)
#: id, tab, why: puzzles whose printed solution was looked for and is nowhere we can reach. The only road to status n.
NO_SOURCE = Path(__file__).resolve().parent / "data" / "no_solution_source.tsv"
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
    those refresh() found releasable. Reads the state file only."""
    today = today or datetime.date.today()
    from fetch_puzzle import still_worth_refreshing
    got = (_load(state) or {}).get("released", {})
    return {r["id"] for r in rows if r["id"] in got or still_worth_refreshing(r)}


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


def refresh(rows, pending=(), today=None, state=None, classified=None, fx=None, trove=None):
    """Classify the held `rows` (unless `classified`), count the days each has stood in its status, write the
    release state and return the classification."""
    require_full_corpus(state)
    today = today or datetime.date.today()
    prev = _load(state).get("since", {})
    if classified is None:
        fx = fx or facts()
        trove = trove or (trove_facts() if any(r["id"].startswith("canberra-") for r in rows) else ({}, set()))
        classified = [classify(r, fx, trove) for r in rows]
    pending, since, rel = set(pending), {}, {}
    for c in classified:
        was = prev.get(c["id"])
        since[c["id"]] = was if was and was[0] == c["status"] else [c["status"], today.isoformat()]
        if releasable(c["status"], datetime.date.fromisoformat(since[c["id"]][1]), today, c["id"] in pending):
            rel[c["id"]] = c["status"]
    path = Path(state or state_path())
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"at": time.time(), "released": rel, "since": since}))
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


def self_test():
    d = datetime.date
    bad = []
    for status, since, today, pending, want in (
            ("n", d(2026, 12, 10), d(2026, 12, 10), False, True),
            ("c", d(2026, 12, 10), d(2026, 12, 16), False, False),   # before the grace week
            ("c", d(2026, 12, 10), d(2026, 12, 17), False, True),
            ("c", d(2026, 12, 17), d(2026, 12, 20), False, False),   # a reread restarted the count
            ("c", d(2026, 12, 1), d(2026, 12, 20), True, False),     # a reread is pending
            ("b", d(2026, 12, 10), d(2026, 12, 30), False, False),
            ("b", d(2026, 12, 10), d(2026, 12, 31), False, True),
            ("a", d(2026, 12, 10), d(2027, 1, 23), False, False),
            ("a", d(2026, 12, 10), d(2027, 1, 24), False, True)):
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
        refresh(rows, today=d(2026, 12, 10), state=st, classified=cl)
        if released(rows, d(2026, 12, 10), st) != {"book-1"}:
            bad.append("n released, c and a held")
        refresh(rows, today=d(2026, 12, 17), state=st, classified=cl)
        if released(rows, d(2026, 12, 17), st) != {"book-1", "times-1"}:
            bad.append("c released after its week")
        cl[1]["status"] = "b"   # the page was fetched: the count starts again
        refresh(rows, today=d(2027, 2, 1), state=st, classified=cl)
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
        require_full_corpus()
        import prereset_plan
        rows = prereset_plan.held_rows()
        classified = refresh(rows, pending=prereset_plan.reread_pending_ids(rows))
        write_tsv(sys.argv[sys.argv.index("--tsv") + 1], classified)
        import collections
        for k, v in sorted(collections.Counter((c["series"], c["status"]) for c in classified).items()):
            print(*k, v)
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
