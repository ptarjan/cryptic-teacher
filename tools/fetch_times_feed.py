#!/usr/bin/env python3
"""Fetch the Times Quick Cryptic from the Times's own puzzle feed and file the
numbers nothing else holds.

    python3 tools/fetch_times_feed.py --walk      # cache every Quick the feed has
    python3 tools/fetch_times_feed.py --gaps      # look again for numbers it skipped
    python3 tools/fetch_times_feed.py --file      # file the cached ones not on disk
    python3 tools/fetch_times_feed.py --first     # fetch and file No 1 alone
    python3 tools/fetch_times_feed.py --quick     # find every Quick number missing between held ones
    python3 tools/fetch_times_feed.py --dry-run --file
    python3 tools/fetch_times_feed.py --daily 26801 26802     # find Daily Cryptics by number
    python3 tools/fetch_times_feed.py --daily-missing 2017-01-01 2018-12-31
    python3 tools/fetch_times_feed.py --daily-series --file   # file the cached Dailies
    python3 tools/fetch_times_feed.py --jumbo 1284            # find Times Cryptic Jumbos by number
    python3 tools/fetch_times_feed.py --jumbo-missing 1071 1820
    python3 tools/fetch_times_feed.py --jumbo-series --file   # file the cached Jumbos

The Jumbo has the Daily's crosswordtype ("Cryptic"); only its title ("Times
Cryptic Jumbo No 1284") tells them apart (kind_of), so a Jumbo is never taken
for a Daily. The Concise Jumbo is neither and is never filed. Jumbos print
weekly (Saturday, sometimes another day), with ids unrelated to the Daily's
beyond sitting within a few hundred of it, so find_jumbo searches outward from
the neighbouring Jumbo's id and the week's other cached ids.

feeds.thetimes.co.uk/puzzles/crossword/<YYYYMMDD>/<id>/data.json is the JSON
the Times's web player reads: clues, enumerations, answers and the grid, as
printed, back to Quick Cryptic No 1 (10 March 2014, id 100). It answers only
when the date is the puzzle's print date and the id is its own, and lists
nothing, so the walk finds each puzzle from the last: the feed numbers a
series' puzzles in batches of consecutive ids, so the next Quick is a few ids
on and a day later, and a week's batch may sit hundreds of ids from the last,
so the search widens outward from the last id, and from the ids the blog's
own links to the feed give for the fortnight ahead, until it finds the next. Only found puzzles are cached, one file per puzzle in
downloads.TIMES_FEED.

A search only caches; `--file` files, and only the kind it is told. Coverage
(tools/coverage.py) lists every cached number still unfiled as times-feed
cached-not-filed, read off index.json, so a search whose --file was never run
shows.

Filing goes through write_puzzle_file like any fetcher; a number already on
disk (rebuilt from the timesforthetimes blog) is never rewritten.
"""
import argparse
import collections
import concurrent.futures
import datetime
import html
import json
import re
from pathlib import Path
import sys
import threading
import time
import urllib.error
import urllib.request
import downloads
import http_fetch


CACHE = downloads.TIMES_FEED
URL = "https://feeds.thetimes.co.uk/puzzles/crossword/{date}/{id}/data.json"
TOOL = "tools/fetch_times_feed.py"

#: Quick Cryptic No 1: the walk's first puzzle.
FIRST = (datetime.date(2014, 3, 10), 100)
#: How far either side of the last id the search for the next reaches, in
#: widening rounds, over the next DAYS_AHEAD printing days.
RADII = (2, 300, 1500, 6000)
#: How many days after the last Quick a blog link's id is taken as a centre.
HINT_DAYS = 14
DAYS_AHEAD = 3
CHUNK = 64
#: How far past its neighbours' ids fill_gaps looks for a skipped number.
GAP_REACH = 60
#: How far from another puzzle's id that week seed() looks for the Quick.
SEED_REACH = 2500
SUNDAY = 6
THREADS = 32
QUICK = "Quick Cryptic"
#: The Daily Cryptic's crosswordtype in the feed; it files as series "times".
DAILY = "Cryptic"
#: The Jumbo carries the Daily's crosswordtype ("Cryptic"), so kind_of tells
#: them apart by title ("Times Cryptic Jumbo No 1284"). The Concise Jumbo is
#: crosswordtype "Concise" and is no kind here: it is never cached or filed.
JUMBO = "Cryptic Jumbo"
#: The Sunday Times Cryptic and the Mephisto, told by title alone (their
#: crosswordtype is not assumed): both print on Sundays.
SUNDAY_TIMES = "Sunday Times"
MEPHISTO = "Mephisto"
TITLE_KINDS = ((re.compile(r"\bMephisto\b", re.I), MEPHISTO),
               (re.compile(r"\bSunday\b", re.I), SUNDAY_TIMES))
#: Kind (see kind_of) -> the series it files under.
SERIES = {QUICK: "timesquick", DAILY: "times", JUMBO: "timesjumbo",
          SUNDAY_TIMES: "sundaytimes", MEPHISTO: "mephisto"}
#: Daily ids sit a few past the Quick's of the same date (Quick + 5 in 2017),
#: but a batch may sit far off: the search widens through these reaches.
DAILY_OFFSETS = (5, 15, 60, 300)
DAILY_DAYS = 2
DAILY_THREADS = 6
NARROW_THREADS = 16
#: Daily ids sit at the same date's Quick id minus 0..36 on most days (2015-16
#: sample: -6 to -26), but a week's batch may lie ~100 off (2015-03: -64, +91),
#: so the narrow search probes, in turn: the ids just past the last Daily found
#: (the batch's next day), that window, then wider reaches round the Quick, then
#: round the last Daily; it stops at the first Daily the date's own page gives.
NARROW = range(-36, 7)
AFTER_LAST = range(-4, 13)
#: The wide reach is searched outward from the centre (nearest ids first), so a
#: far batch costs only the probes up to it. Times Cryptic No 26095 sits +161
#: from its Quick, past the old 150; 400 is the bound.
WIDE = 400
LAST_DAYS = 10
MISSES = CACHE / "narrow-misses.txt"
TITLE_NUMBER = re.compile(r"(?:No\.?|Number)\s*\(?\s*0*(\d+)", re.I)


#: How the feed's pushback is judged. A 5xx is retried after a growing pause
#: (BACKOFF seconds) and is a refusal only if the retries fail too; a lone refusal
#: among answers is noise. The run stops when refusals are sustained: REFUSAL_RUN
#: in a row with no answer between, or at least REFUSAL_SHARE of the last
#: REFUSAL_WINDOW requests. A 401 or 429 waits AUTH_PAUSE seconds and stops the
#: run at once if it comes again. (A 403 or 404 is the feed's answer "not a
#: puzzle", never a refusal.)
BACKOFF = (2, 6, 20)
AUTH_PAUSE = 60
REFUSAL_RUN = 20
REFUSAL_WINDOW = 200
REFUSAL_SHARE = 0.5
_RECENT = collections.deque(maxlen=REFUSAL_WINDOW)
_RUN = [0]
_STATE = threading.Lock()
_SEEN_REFUSED = set()
sleep_for = time.sleep


class FeedPushback(RuntimeError):
    """The feed is refusing: stop the search rather than hammer it."""


def note(answered, code=None):
    """Record one request's outcome for the sustained-refusal test."""
    with _STATE:
        _RECENT.append(answered)
        _RUN[0] = 0 if answered else _RUN[0] + 1
        if code:
            _SEEN_REFUSED.add(code)


def check_refusals():
    """Raise FeedPushback when refusals are sustained (see BACKOFF's comment)."""
    with _STATE:
        recent = list(_RECENT)
        run = _RUN[0]
        seen = sorted(_SEEN_REFUSED)
    if run >= REFUSAL_RUN or (len(recent) >= REFUSAL_WINDOW // 2 and
                              recent.count(False) / len(recent) >= REFUSAL_SHARE):
        raise FeedPushback(f"the feed refused {run} requests running and "
                           f"{recent.count(False)} of the last {len(recent)} (codes {seen}); stopped")


def fetch(date, pid):
    """The feed's data for (date, id), or None where the pair is not a puzzle."""
    return fetch_result(date, pid)[0]


def fetch_result(date, pid):
    """(data, answered): the feed's data for (date, id) or None, and whether the
    host really answered (200, or 403/404 for "not a puzzle"). A request that
    failed or was refused after its retries is (None, False): not a miss."""
    url = URL.format(date=date.strftime("%Y%m%d"), id=pid)
    waits, paused = list(BACKOFF), False
    while True:
        try:
            # Probes run on up to 16 threads, so this takes the host's UA and
            # timeout from tools/http_fetch.py but not its per-request gap or
            # retries: pace() runs between batches below, and a miss is cheap.
            policy = http_fetch.policy_for(url)
            req = urllib.request.Request(url, headers={"User-Agent": policy.ua})
            with urllib.request.urlopen(req, timeout=policy.timeout) as r:
                data = json.loads(r.read())["data"]
            note(True)
            return data, True
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                note(True)
                return None, True
            if e.code in (401, 429):
                note(False, e.code)
                if paused:
                    raise FeedPushback(f"the feed answered {e.code} again after a pause; stopped")
                paused = True
                sleep_for(AUTH_PAUSE)
                continue
            if waits:
                sleep_for(waits.pop(0))
                continue
            note(False, e.code)
            return None, False
        except (urllib.error.URLError, TimeoutError, ValueError):
            if waits:
                sleep_for(waits.pop(0))
                continue
            note(False)
            return None, False


def kind_of(data):
    """QUICK, DAILY or JUMBO, or None for any other puzzle (Concise, Concise
    Jumbo, ...). A Jumbo is told from a Daily by its title, never filed as one.
    In mid-2017 the feed types both Jumbos, cryptic and concise, "Jumbo"."""
    copy = data["copy"]
    kind = copy.get("crosswordtype")
    title = copy.get("title") or data.get("headline") or ""
    for pattern, which in TITLE_KINDS:
        if pattern.search(title) and kind != "Concise":
            return which
    if kind in (DAILY, "Jumbo"):
        if re.search(r"\bJumbo\b", title, re.I):
            return None if re.search(r"\bConcise\b", title, re.I) else JUMBO
        return DAILY if kind == DAILY else None
    return kind if kind == QUICK else None


def number_of(data):
    m = TITLE_NUMBER.search(data["copy"].get("title") or data.get("headline") or "")
    if not m:  # "Times Cryptic Jumbo 1296": the number alone ends the title
        m = re.search(r"\b(\d+)\s*$", data["copy"].get("title") or "")
    return int(m.group(1)) if m else None


def cache_path(date, pid):
    return CACHE / f"{date:%Y%m%d}-{pid}.json"


#: The share's host crashes when it answers several folder listings at once, so
#: a folder is listed once per process, under a machine-wide lock (jobs run side
#: by side), and the list reused from memory. Opening a file by path is no listing.
LIST_LOCK = Path.home() / ".cache" / "times-feed-listing.lock"
_LISTED = {}


def listing(folder):
    """The sorted paths of `folder`'s *.json files, listed once per process."""
    key = str(folder)
    if key not in _LISTED:
        LIST_LOCK.parent.mkdir(parents=True, exist_ok=True)
        import fcntl  # POSIX only: the desktop imports this module too
        with open(LIST_LOCK, "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            _LISTED[key] = sorted(Path(folder).glob("*.json"))
    return _LISTED[key]


def forget(folder):
    """Drop the remembered listing of `folder` (after this process wrote to it)."""
    _LISTED.pop(str(folder), None)


PUZZLE_FILE = re.compile(r"^\d{8}-\d+\.json$")


def cached(kind=QUICK):
    """[(date, id, data)] of the cached puzzles of crosswordtype `kind`, in date order."""
    out = []
    for p in listing(CACHE):
        if not PUZZLE_FILE.match(p.name):
            continue
        d, pid = p.stem.split("-")
        data = json.loads(p.read_text(encoding="utf-8"))
        if kind_of(data) != kind:
            continue
        out.append((datetime.datetime.strptime(d, "%Y%m%d").date(), int(pid), data))
    return sorted(out, key=lambda t: (t[0], t[1]))


def blog_hints():
    """{date: [id, ...]} of every feed link the timesforthetimes posts carry:
    any puzzle's id that week puts the search near that week's batch."""
    import collections
    posts = downloads.TIMESFORTHETIMES / "posts"
    link = re.compile(r"feeds\.thetimes\.co\.uk/(?:timescrossword|puzzles/crossword)/(\d{8})/(\d+)")
    out = collections.defaultdict(set)
    for p in listing(posts):
        for d, pid in link.findall(p.read_text(encoding="utf-8", errors="replace")):
            try:
                out[datetime.datetime.strptime(d, "%Y%m%d").date()].add(int(pid))
            except ValueError:
                continue
    return {d: sorted(v) for d, v in out.items()}


HINTS = None


def centres(date, pid):
    """`pid`, then the ids the blog links in the fortnight after `date`."""
    global HINTS
    if HINTS is None:
        HINTS = blog_hints()
    near = [i for d, ids in HINTS.items()
            if date < d <= date + datetime.timedelta(days=HINT_DAYS) for i in ids]
    return [pid, *sorted(set(near) - {pid}, key=lambda i: abs(i - pid))]


def find_next(pool, date, pid, number, until):
    """The next Quick after No `number` (printed `date`, id `pid`): on one of
    the next printing days, at the id nearest `pid`. A week's Quicks take
    consecutive ids, but the next week's batch may sit hundreds of ids either
    side, so the search widens outward from `pid`, nearest first."""
    days, d = [], date
    while len(days) < DAYS_AHEAD:
        d += datetime.timedelta(days=1)
        if d > until:
            break
        if d.weekday() != SUNDAY:
            days.append(d)
    tried = set()
    middles = centres(date, pid)
    for radius in RADII:
        for day in days:
            for mid in middles if radius > RADII[0] else [pid]:
                ids = [mid + k for r in range(radius + 1) for k in ((r, -r) if r else (0,))]
                ids = [i for i in ids if (day, i) not in tried and i > 0]
                for at in range(0, len(ids), CHUNK):
                    chunk = ids[at:at + CHUNK]
                    tried.update((day, i) for i in chunk)
                    got = pool.map(lambda i, day=day: fetch(day, i), chunk)
                    hits = [(day, i, data) for i, data in zip(chunk, got)
                            if data and data["copy"].get("crosswordtype") == QUICK
                            and (number_of(data) or 0) > number]
                    if hits:
                        return min(hits, key=lambda h: (number_of(h[2]), abs(h[1] - pid)))
    return None


def seed(date, near, reach=SEED_REACH):
    """(id, data) of the Quick printed on `date`, searched outward from id
    `near` (another puzzle's id that week), or None."""
    with concurrent.futures.ThreadPoolExecutor(THREADS) as pool:
        deltas = [k for r in range(reach + 1) for k in ((r, -r) if r else (0,))]
        for at in range(0, len(deltas), CHUNK):
            chunk = [k for k in deltas[at:at + CHUNK] if near + k > 0]
            for k, data in zip(chunk, pool.map(lambda k: fetch(date, near + k), chunk)):
                if data and data["copy"].get("crosswordtype") == QUICK:
                    cache_path(date, near + k).write_text(
                        json.dumps(data, ensure_ascii=False), encoding="utf-8")
                    return near + k, data
    return None


def walk(until=None, below=None, log=print, start=None):
    """Cache every Quick from the highest-numbered cached one (or No 1, or
    `start`, a (date, id) cached already) to `until`, or to No `below`."""
    CACHE.mkdir(parents=True, exist_ok=True)
    until = until or datetime.date.today()
    have = cached()
    if start:
        date, pid = start
        data = json.loads(cache_path(date, pid).read_text(encoding="utf-8"))
    elif have:
        date, pid, data = max(have, key=lambda t: number_of(t[2]) or 0)
    else:
        date, pid = FIRST
        data = fetch(date, pid)
        cache_path(date, pid).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    number = number_of(data)
    with concurrent.futures.ThreadPoolExecutor(THREADS) as pool:
        while below is None or number < below - 1:
            hit = find_next(pool, date, pid, number, until)
            if hit is None:
                log(f"no Quick after No {number} ({date}, id {pid}) within reach; stopped")
                return
            date, pid, data = hit
            number = number_of(data)
            cache_path(date, pid).write_text(json.dumps(data, ensure_ascii=False),
                                             encoding="utf-8")
            log(f"{date} id {pid}: No {number}")


def fill_gaps(log=print):
    """Look again for each number the walk stepped over (it takes the lowest
    number it finds next): its id lies near its cached neighbours' and its
    day between theirs."""
    found = {}
    for date, pid, data in cached():
        n = number_of(data)
        if n and data["copy"].get("crosswordtype") == QUICK:
            found.setdefault(n, (date, pid))
    order = sorted(found)
    with concurrent.futures.ThreadPoolExecutor(THREADS) as pool:
        for a, b in zip(order, order[1:]):
            if b - a < 2:
                continue
            (da, ia), (db, ib) = found[a], found[b]
            days = [da + datetime.timedelta(days=k) for k in range((db - da).days + 1)]
            days = [d for d in days if d.weekday() != SUNDAY]
            lo, hi = min(ia, ib), max(ia, ib)
            ids = (range(lo - GAP_REACH, hi + GAP_REACH + 1) if hi - lo <= 4 * GAP_REACH else
                   [*range(lo - GAP_REACH, lo + GAP_REACH + 1),
                    *range(hi - GAP_REACH, hi + GAP_REACH + 1)])
            jobs = [(d, i) for d in days for i in ids if i > 0]
            hits = 0
            for (d, i), data in zip(jobs, pool.map(lambda j: fetch(*j), jobs)):
                if (data and data["copy"].get("crosswordtype") == QUICK
                        and a < (number_of(data) or 0) < b):
                    cache_path(d, i).write_text(json.dumps(data, ensure_ascii=False),
                                                encoding="utf-8")
                    hits += 1
            log(f"between No {a} and No {b}: {hits} found")


def grid_of(data):
    """The grid as rows of '#' (block) and '.' (light), from the solution."""
    copy = data["copy"]
    cols, rows = int(copy["gridsize"]["cols"]), int(copy["gridsize"]["rows"])
    if "solution" not in copy["settings"]:
        # Late 2016 Jumbos carry the grid as rows of squares (Blank "blank" for a
        # block) and the solution only hashed.
        squares = data["grid"]
        if len(squares) != rows or any(len(r) != cols for r in squares):
            raise ValueError(f"grid is not {cols}x{rows} squares")
        return ["".join("#" if sq.get("Blank") else "." for sq in r) for r in squares]
    sol = copy["settings"]["solution"]
    if len(sol) != cols * rows:
        raise ValueError(f"solution holds {len(sol)} cells, not {cols}x{rows}")
    return ["".join("#" if c == " " else "." for c in sol[r * cols:(r + 1) * cols])
            for r in range(rows)]


def convert(data, date):
    """(puzzle, None) or (None, why it cannot be filed)."""
    import enumeration
    import reconstruct_grid as rg
    import series as series_meta
    from puzzle_io import flatten_clue

    number = number_of(data)
    if not number:
        return None, "no number in the title"
    try:
        grid = grid_of(data)
    except (KeyError, ValueError, TypeError) as e:
        return None, f"no usable grid in the feed ({type(e).__name__}: {e})"
    lights = rg.light_cells(grid)
    entries, notes = [], []
    for block in data["copy"]["clues"]:
        direction = block["title"].strip().lower()
        for c in block["clues"]:
            key = (int(c["number"]), direction)
            if key not in lights:
                return None, f"{key[0]} {direction} is no light in the grid"
            cells = lights[key]
            # The feed marks italics with tags; kept as ranges beside the text.
            text, italics = flatten_clue(re.sub(r"\s+", " ", html.unescape(c.get("clue") or "")).strip())
            if not text:
                return None, f"{key[0]} {direction} has no clue"
            fmt = (c.get("format") or "").strip()
            answer = re.sub(r"[^A-Z]", "", (c.get("answer") or "").upper())
            if (re.fullmatch(r"\d+", fmt) and int(fmt) != len(cells)
                    and len(answer) == len(cells)):
                # A miscopied count: the answer and the grid agree on the length
                # and only the plain single number differs (a multi-part count,
                # or an answer that disagrees with the light, is left to refuse).
                notes.append(f"{key[0]}-{direction}: the feed's count ({fmt}) disagrees with its "
                             f"{len(cells)}-letter answer and light; filed ({len(cells)})")
                fmt = str(len(cells))
            entry = {
                "number": key[0], "direction": direction,
                "position": {"x": cells[0][1], "y": cells[0][0]},
                "length": len(cells),
                "clue": enumeration.clue(f"{text} ({fmt})" if fmt else text, italics=italics),
            }
            if len(answer) == len(cells):
                entry["solution"] = answer
            entries.append(entry)
    if {(e["number"], e["direction"]) for e in entries} != set(lights):
        return None, "the clues do not cover the grid's lights"
    entries.sort(key=lambda e: (e["direction"] != "across", e["number"]))
    kind = kind_of(data)
    if kind not in SERIES:
        return None, f"not a puzzle this tool files ({data['copy'].get('crosswordtype')})"
    key = SERIES[kind]
    pub, kind = series_meta.publisher(key), series_meta.kind(key).lower()
    setter = (data["copy"].get("setter") or data["copy"].get("byline") or "").strip()
    return {
        "id": series_meta.puzzle_id(key, number),
        "number": number,
        "series": key,
        "name": f"{pub} {kind} crossword No {number:,}",
        "setter": setter or series_meta.default_setter(key),
        "date": date.isoformat(),
        "dimensions": {"cols": len(grid[0]), "rows": len(grid)},
        "source": {"url": URL.format(date=f"{date:%Y%m%d}", id=data["copy"]["id"])
                   .removesuffix("data.json")},
        "solutions": {"origin": "published", **({"check": "; ".join(notes)} if notes else {})},
        "entries": entries,
    }, None


def series_checked_out(folder):
    """True where `folder` (puzzles/<series>) holds at least one puzzle file."""
    return next(iter(Path(folder).glob("*/*.json")), None) is not None


def file_all(write=True, log=print, only=None, kind=QUICK):
    from fetch_puzzle import puzzle_path
    from puzzle_write import write_puzzle_file

    key = SERIES[kind]
    if write and not series_checked_out(Path(__file__).resolve().parent.parent / "puzzles" / key):
        log(f"puzzles/{key} holds no puzzle in this tree (a sparse checkout without it?): "
            f"every number would look unfiled and the held copies be overwritten; "
            f"run `git sparse-checkout add puzzles/{key}` first. Nothing filed.")
        return 0
    filed, held, skipped = 0, 0, {}
    for date, _, data in cached(kind):
        number = number_of(data)
        if only is not None and number != only:
            continue
        if number and puzzle_path(key, number).exists():
            held += 1
            continue
        puzzle, why = convert(data, date)
        if puzzle and puzzle["solutions"].get("check"):
            log(f"  {puzzle['id']} {puzzle['solutions']['check']}")
        if why:
            skipped[why] = skipped.get(why, 0) + 1
            log(f"  {date} No {number}: {why}")
            continue
        try:
            if write:
                write_puzzle_file(puzzle_path(key, number), puzzle, generator=TOOL)
        except ValueError as e:
            skipped["refused by the write path"] = skipped.get("refused by the write path", 0) + 1
            log(f"  {puzzle['id']}: {e}")
            continue
        filed += 1
    log(f"{'filed' if write else 'would file'} {filed}; already held {held}")
    for why, n in sorted(skipped.items(), key=lambda kv: -kv[1]):
        log(f"  skipped {n}: {why}")
    return filed


def daily_dates(number, filed):
    """Candidate print dates of Daily No `number`, counted in printing days
    (Monday to Saturday) from the nearest filed number; `filed` {number: date}."""
    near = min(filed, key=lambda n: abs(n - number))
    d, step = filed[near], 1 if number > near else -1
    for _ in range(abs(number - near)):
        d += datetime.timedelta(days=step)
        while d.weekday() == SUNDAY:
            d += datetime.timedelta(days=step)
    days = [d + datetime.timedelta(days=k) for k in range(-DAILY_DAYS, DAILY_DAYS + 1)]
    return sorted((x for x in days if x.weekday() != SUNDAY), key=lambda x: abs((x - d).days))


def find_daily(pool, number, filed, quick_ids, log=print):
    """Cache Daily No `number` if the feed has it: on each candidate date, at
    the ids near that date's Quick (the nearest cached date's, failing that)
    plus 5, widening through DAILY_OFFSETS, pausing between requests."""
    seen = set()
    for date in daily_dates(number, filed):
        near = min(quick_ids, key=lambda d: abs((d - date).days))
        base = quick_ids[near] + 5
        for reach in DAILY_OFFSETS:
            ids = [i for i in range(base - reach, base + reach + 1)
                   if i > 0 and (date, i) not in seen]
            seen.update((date, i) for i in ids)
            for at in range(0, len(ids), CHUNK):
                chunk = ids[at:at + CHUNK]
                for i, data in zip(chunk, pool.map(lambda i, date=date: fetch(date, i), chunk)):
                    if (data and kind_of(data) == DAILY
                            and number_of(data) == number):
                        cache_path(date, i).write_text(json.dumps(data, ensure_ascii=False),
                                                       encoding="utf-8")
                        log(f"No {number}: {date} id {i}")
                        return date, i
                http_fetch.pace(URL)
    log(f"No {number}: not found")
    return None


_QUICKS = None


def quick_ids_by_date():
    """{date: id} of the cached Quicks, read once (the cache is on a slow disk)."""
    global _QUICKS
    if _QUICKS is None:
        _QUICKS = {d: i for d, i, _ in cached(QUICK)}
    return _QUICKS


def interpolated_id(date, quicks):
    """A seed id for `date` by straight-line interpolation (clamped to the
    nearest known id past either end) between the cached Quicks either side."""
    before = max((d for d in quicks if d <= date), default=None)
    after = min((d for d in quicks if d >= date), default=None)
    if before is None or after is None:
        return quicks[before or after]
    if before == after:
        return quicks[before]
    frac = (date - before).days / (after - before).days
    return round(quicks[before] + frac * (quicks[after] - quicks[before]))


def quick_id_on(date, window=7, interpolate=False):
    """The id of the Quick cached for `date`, else of the nearest cached date
    within `window` days (ids drift slowly), as (id, date) or None. With
    `interpolate`, a date with none near gets a seed interpolated from the
    cached Quicks either side, returned as (id, None)."""
    quicks = quick_ids_by_date()
    for k in sorted(range(-window, window + 1), key=abs):
        d = date + datetime.timedelta(days=k)
        if d in quicks:
            return quicks[d], d
    if interpolate and quicks:
        return interpolated_id(date, quicks), None
    return None


def narrow_ids(date, quick, last=None):
    """The ids to probe for the Daily of `date`, in order of likelihood, given
    its Quick's id and the id `last` of the Daily just before it, if any."""
    def around(c, ks):
        return [c + k for k in ks]

    wide = [k for r in range(WIDE + 1) for k in ((r, -r) if r else (0,))]
    order = [*(around(last, AFTER_LAST) if last else []), *around(quick, NARROW),
             *around(quick, wide), *(around(last, wide) if last else [])]
    return [i for i in dict.fromkeys(order) if i > 0]


def load_misses():
    return set(MISSES.read_text().split()) if MISSES.exists() else set()


def narrow_daily(pool, dates, have, log=print, quick_of=quick_id_on, skip=()):
    """Cache the Dailies the feed has for `dates` whose number is not in
    `have` (dates in `skip`, filed already, are passed over). Each date probes
    narrow_ids in chunks until the feed answers with a Daily. Probed pairs
    that answered nothing go to MISSES so a rerun skips them.
    Returns {date: (probed, found)}."""
    misses, stats, last = load_misses(), {}, None
    for date in dates:
        if date.weekday() == SUNDAY or date in skip:
            continue
        found_q = quick_of(date)
        if not found_q:
            log(f"{date}: no Quick id near, skipped")
            continue
        ids = [i for i in narrow_ids(date, found_q[0], last[1] if last and
                                     (date - last[0]).days <= LAST_DAYS else None)
               if f"{date:%Y%m%d}-{i}" not in misses]
        probed, hit = 0, None
        for at in range(0, len(ids), CHUNK):
            chunk = ids[at:at + CHUNK]
            new = []
            for i, data in zip(chunk, pool.map(lambda i, date=date: fetch(date, i), chunk)):
                if not data:
                    new.append(f"{date:%Y%m%d}-{i}")
                elif kind_of(data) == DAILY and hit is None:
                    hit = i
                    if number_of(data) not in have:
                        cache_path(date, i).write_text(json.dumps(data, ensure_ascii=False),
                                                       encoding="utf-8")
                        have.add(number_of(data))
                        log(f"No {number_of(data)}: {date} id {i}")
            probed += len(chunk)
            with open(MISSES, "a") as fh:
                fh.write("".join(m + "\n" for m in new))
            misses.update(new)
            if hit:
                break
        if hit:
            last = (date, hit)
        else:
            log(f"{date}: none in {probed} ids")
        stats[date] = (probed, int(bool(hit)))
        http_fetch.pace(URL)
    return stats


def filed_dailies():
    """{number: date} of the Dailies on disk."""
    import glob
    import os
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "puzzles", "times")
    out = {}
    for f in glob.glob(os.path.join(root, "*", "times-*.json")):
        with open(f, encoding="utf-8") as fh:
            row = json.load(fh)
        if row.get("date"):
            out[row["number"]] = datetime.date.fromisoformat(row["date"])
    return out


#: The Jumbo prints weekly on Saturdays, but on a bank holiday or round
#: Christmas on another day: the candidate dates are the weekly estimate from
#: the nearest known Jumbo and the days up to JUMBO_SHIFT either side.
JUMBO_SHIFT = 3
#: Jumbo ids sit within a few of the neighbouring week's Jumbo, or within a
#: few hundred of the Daily's of that week, but a week's batch may be far off:
#: the search widens through these radii round each centre. The last two are
#: tried on the likeliest dates only.
JUMBO_RADII = (3, 120, 600)
JUMBO_WIDE_DATES = 2
JUMBO_THREADS = 8
#: A Jumbo's id moves about 104 a number from 1301 (id 29597) to 1474 (id 47621),
#: 141 over 2017: a Jumbo 4 to JUMBO_ID_REACH numbers off gives an extra,
#: projected centre (last, after the week's known ids and the interpolation);
#: one within 3 is searched at its own id.
JUMBO_ID_STEP = 104
JUMBO_ID_REACH = 40
#: How far (days) a blog link's or cached puzzle's id is taken as a centre.
JUMBO_CENTRE_DAYS = 3
SEEN = set()


def not_found_path(kind):
    return CACHE / ("jumbo-not-found.txt" if kind == JUMBO else
                    f"{SERIES[kind]}-not-found.txt")


def filed_jumbos(key="timesjumbo"):
    """{number: date or None} of the puzzles of series `key` (Jumbos) on disk (their dates come from
    their neighbours, so they are only an estimate), read from the first bytes."""
    import glob
    import os
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "puzzles", key)
    out = {}
    for f in glob.glob(os.path.join(root, "*", f"{key}-*.json")):
        with open(f, encoding="utf-8") as fh:
            m = re.search(r'"date": "(\d{4}-\d\d-\d\d)"', fh.read(400))
        out[int(os.path.basename(f)[:-5].split("-")[1])] = (
            datetime.date.fromisoformat(m.group(1)) if m else None)
    return out


INDEX = CACHE / "index.json"
#: Quick numbers searched for on 2026-12-26 (--quick: the print date and two days
#: either side, 600 ids round every known id that week) and not in the feed. Their
#: blog posts print answers and no clues, the Wayback index lists no capture of the
#: feed for their dates (it failed for some of the queries), and Cryptonite lacks
#: 3 and 7 down of 681 (CHARACTER, YARD); no source printing those was found.
QUICK_LOST = (681,)


def cached_numbers():
    """[(series, number, date)] of the numbered puzzles cached. INDEX keeps each
    file's [series, number], so only files new to it are read off the slow share."""
    try:
        index = json.loads(INDEX.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        index = {}
    paths = [p for p in listing(CACHE) if PUZZLE_FILE.match(p.name)]
    new = [p for p in paths if p.name not in index]
    for p in new:
        data = json.loads(p.read_text(encoding="utf-8"))
        index[p.name] = [SERIES.get(kind_of(data)), number_of(data)]
    if new:
        tmp = INDEX.with_suffix(".tmp")
        tmp.write_text(json.dumps(index), encoding="utf-8")
        tmp.replace(INDEX)
    return [(series, number, f"{name[:4]}-{name[4:6]}-{name[6:8]}")
            for name, (series, number) in sorted(index.items()) if series and number]


def prints_held(series, number, date, text=None):
    """Whether the cached `series` No `number` of `date` (YYYY-MM-DD) is a puzzle we already hold under that number: the
    Times prints an old puzzle again (20 May 2015 gave No 13,414 of 1973), which --file rightly leaves alone, so the
    date is not missing. The number alone is not enough (the feed misnumbers some): every clue is the held one's.
    `text` is the held file's, for a caller whose tree has no puzzle files."""
    from fetch_puzzle import puzzle_path

    def words(entries):
        return {(e["number"], e["direction"]): re.sub(r"[^a-z0-9]", "", e["clue"]["text"].lower()) for e in entries}

    if text is None:
        path = puzzle_path(series, number)
        if not path.exists():
            return False
        text = path.read_text(encoding="utf-8")
    held = words(json.loads(text)["entries"])
    day = datetime.date.fromisoformat(date)
    for p in listing(CACHE):
        if PUZZLE_FILE.match(p.name) and p.name.startswith(f"{day:%Y%m%d}-"):
            data = json.loads(p.read_text(encoding="utf-8"))
            if SERIES.get(kind_of(data)) == series and number_of(data) == number:
                puzzle, _ = convert(data, day)
                if puzzle and words(puzzle["entries"]) == held:
                    return True
    return False


def cache_ids():
    """{date: [id, ...]} of every cached puzzle, from the file names alone."""
    import collections
    out = collections.defaultdict(list)
    for p in listing(CACHE):
        if not PUZZLE_FILE.match(p.name):
            continue
        d, pid = p.stem.split("-")
        out[datetime.datetime.strptime(d, "%Y%m%d").date()].append(int(pid))
    return out


def jumbo_dates(number, known, soft, kind=JUMBO):
    """Candidate print dates of Jumbo No `number`, likeliest first: weekly from
    the nearest Jumbo the feed gave (`known` {number: date}), then from the
    nearest filed one with a date (`soft`), each with its JUMBO_SHIFT days
    either side. Sundays never print a Jumbo; the Sunday Times and the Mephisto
    print on Sundays only, with no shift. The Quick prints daily, so its date is
    counted in printing days from its nearest neighbour."""
    if kind == QUICK:
        have = {**soft, **known}
        return daily_dates(number, have) if have else []
    sunday = kind != JUMBO
    shift = 0 if sunday else JUMBO_SHIFT
    out = []
    for have in (known, soft):
        if not have:
            continue
        near = min(have, key=lambda n: abs(n - number))
        base = have[near] + datetime.timedelta(days=7 * (number - near))
        out += [base + datetime.timedelta(days=k)
                for k in sorted(range(-shift, shift + 1), key=abs)]
    return [d for d in dict.fromkeys(out) if (d.weekday() == SUNDAY) == sunday]


def jumbo_centres(date, last_id, ids_by_date, projected=None):
    """Ids to search round for the Jumbo of `date`: the neighbouring Jumbo's,
    then those of other puzzles cached or linked by the blog that week."""
    global HINTS
    if HINTS is None:
        HINTS = durable(blog_hints)
    out = [last_id] if last_id else []
    for k in sorted(range(-JUMBO_CENTRE_DAYS, JUMBO_CENTRE_DAYS + 1), key=abs):
        d = date + datetime.timedelta(days=k)
        out += ids_by_date.get(d, []) + HINTS.get(d, [])
    if not any(i for i in out if i != last_id):
        # No id known that week (2018-2020 have none cached): straight-line
        # between the nearest dates either side that have some.
        mid = {d: sorted(v)[len(v) // 2] for d, v in ids_by_date.items() if v}
        if mid:
            out.append(interpolated_id(date, mid))
    # A Jumbo farther off, projected by its id step, is only an extra centre,
    # after what the week's own ids and the interpolation give.
    return list(dict.fromkeys(out + ([projected] if projected else [])))


def find_jumbo(pool, number, dates, centres_of, log=print, kind=JUMBO):
    """Cache Jumbo No `number` if the feed has it, and any other Jumbo met on
    the way; returns (date, id, data) or None. Searches outward from each
    centre through JUMBO_RADII, the wider radii on the first dates only."""
    tried, got = set(), None
    for ri, radius in enumerate(JUMBO_RADII):
        for date in dates[:None if ri < 2 else JUMBO_WIDE_DATES]:
            for mid in centres_of(date):
                ids = [mid + k for r in range(radius + 1) for k in ((r, -r) if r else (0,))]
                ids = [i for i in ids if i > 0 and (date, i) not in tried]
                for at in range(0, len(ids), CHUNK):
                    chunk = ids[at:at + CHUNK]
                    tried.update((date, i) for i in chunk)
                    for i, data in zip(chunk, pool.map(lambda i, date=date: fetch(date, i), chunk)):
                        if data and kind_of(data) is None and data["copy"].get("title") not in SEEN:
                            SEEN.add(data["copy"].get("title"))
                            log(f"  other puzzle: {data['copy'].get('crosswordtype')} "
                                f"{data['copy'].get('title')!r} {date} id {i}")
                        if data and kind_of(data) == kind:
                            durable(lambda date=date, i=i, data=data: None if cache_path(
                                date, i).exists() else cache_path(date, i).write_text(
                                    json.dumps(data, ensure_ascii=False), encoding="utf-8"), log)
                            if number_of(data) is None:
                                log(f"  {kind} puzzle with no number in its title: "
                                    f"{data['copy'].get('title')!r} {date} id {i}")
                            if number_of(data) == number:
                                got = (date, i, data)
                    check_refusals()
                    if got:
                        log(f"No {number}: {got[0]} id {got[1]} ({len(tried)} probes)")
                        return got
    log(f"No {number}: not found ({len(tried)} probes)")
    return None


#: The cache lives on a network share that can drop for minutes: a write that
#: fails with OSError is retried every DURABLE_WAIT seconds, up to DURABLE_TRIES
#: times, so a short drop does not end an hours-long search.
DURABLE_WAIT = 60
DURABLE_TRIES = 240
sleep = time.sleep


def durable(action, log=print):
    """action() once the cache share answers; retried through a drop."""
    for attempt in range(DURABLE_TRIES):
        try:
            return action()
        except OSError as e:
            if attempt == DURABLE_TRIES - 1:
                raise
            log(f"  cache share unavailable ({e}); retrying in {DURABLE_WAIT}s")
            sleep(DURABLE_WAIT)


#: The feed's first Saturday with any puzzle (--calibrate found none on the 38
#: Saturdays before, within 1,500 ids of the weekly centre; 2014-11-01 holds a
#: Concise and a Daily at ids 313 and 321, and no Jumbo).
FEED_START = datetime.date(2014, 11, 1)
#: The weekly estimate of a Jumbo's date can be about 11 numbers (weeks) off, so a
#: number estimated within FEED_UNCERTAIN of the start is searched over the
#: feed's first FEED_FIRST_WEEKS Saturdays instead; only one estimated earlier
#: than that is recorded as before the feed starts.
FEED_UNCERTAIN = datetime.timedelta(weeks=12)
FEED_FIRST_WEEKS = 12


def before_feed(dates):
    """True where the likeliest print date of a number is more than FEED_UNCERTAIN before the feed starts."""
    return bool(dates) and dates[0] < FEED_START - FEED_UNCERTAIN


def near_feed_start(dates):
    """True where it is before the start, but within FEED_UNCERTAIN of it: the estimate may be wrong."""
    return bool(dates) and FEED_START - FEED_UNCERTAIN <= dates[0] < FEED_START


def first_saturdays():
    """The feed's first FEED_FIRST_WEEKS Saturdays, from FEED_START."""
    return [FEED_START + datetime.timedelta(weeks=k) for k in range(FEED_FIRST_WEEKS)]


def not_found_numbers(path):
    """The numbers a not-found list holds. A list shortened elsewhere while the
    share still held the old length is padded with NUL bytes, which are not numbers."""
    return set(map(int, path.read_text().replace("\0", " ").split())) if path.exists() else set()


def find_jumbos(numbers, log=print, retry=False, kind=JUMBO, threads=JUMBO_THREADS,
                ascending=False):
    """Find each Jumbo number in the feed, lowest first, each find anchoring
    the dates and ids of the next."""
    durable(lambda: CACHE.mkdir(parents=True, exist_ok=True), log)
    known, ids_of = {}, {}
    for date, pid, data in durable(lambda: cached(kind), log):
        if number_of(data) is None:
            log(f"  cached {date} id {pid} has no number in its title "
                f"({data['copy'].get('title')!r}); not used")
            continue
        known[number_of(data)] = date
        ids_of[number_of(data)] = pid
    soft = {n: d for n, d in filed_jumbos(SERIES[kind]).items() if d}
    NOT_FOUND = not_found_path(kind)
    ids_by_date = durable(cache_ids, log)
    skip = set() if retry else durable(lambda: not_found_numbers(NOT_FOUND), log)
    with concurrent.futures.ThreadPoolExecutor(threads) as pool:
        # Nearest the Jumbos already held first: the feed's ids and the dates
        # are best known there, and each find anchors the next, outward.
        anchors = list(known)
        order = (sorted(numbers) if ascending else
                 sorted(numbers, key=lambda n: (min((abs(n - a) for a in anchors), default=0), n)))
        for n in order:
            if n in known or n in skip:
                continue
            dates = jumbo_dates(n, known, soft, kind)
            if not dates:
                log(f"No {n}: no neighbour to date it by")
                continue
            if kind == JUMBO and before_feed(dates):
                log(f"No {n}: before the feed starts (dated {dates[0]}, feed from {FEED_START}); not probed")
                continue
            if kind == JUMBO and near_feed_start(dates):
                log(f"No {n}: dated {dates[0]}, within 12 weeks of the feed's start; "
                    f"searching its first {FEED_FIRST_WEEKS} Saturdays")
                dates = first_saturdays()
            if kind == QUICK:
                # A daily's date is known, so the ids cached round it are the centres.
                near = None
            else:
                near = min(ids_of, key=lambda m: abs(m - n), default=None)
            last = ids_of[near] if near is not None and abs(near - n) <= 3 else None
            projected = (ids_of[near] + JUMBO_ID_STEP * (n - near)
                         if near is not None and 3 < abs(near - n) <= JUMBO_ID_REACH else None)
            hit = find_jumbo(pool, n, dates,
                             lambda d, last=last, projected=projected: jumbo_centres(
                                 d, last, ids_by_date, projected), log=log,
                             kind=kind)
            if hit:
                known[n], ids_of[n] = hit[0], hit[1]
                ids_by_date.setdefault(hit[0], []).append(hit[1])
            else:
                def note(n=n):
                    with open(NOT_FOUND, "a") as fh:
                        fh.write(f"{n}\n")
                durable(note, log)


def control(date, lo, hi, pool, log=print):
    """Probe every id in lo..hi on the Saturday, `date` (a Sunday) and the Monday,
    logging the type and title of every puzzle the feed answers, to learn whether
    it holds Sunday-dated puzzles and how they are typed. Returns the probe count."""
    probes = 0
    for day in (date - datetime.timedelta(days=1), date, date + datetime.timedelta(days=1)):
        ids = list(range(max(lo, 1), hi + 1))
        found = []
        for at in range(0, len(ids), CHUNK):
            chunk = ids[at:at + CHUNK]
            probes += len(chunk)
            for i, data in zip(chunk, pool.map(lambda i, day=day: fetch(day, i), chunk)):
                if data:
                    found.append(f"{i} {data['copy'].get('crosswordtype')!r} {data['copy'].get('title')!r}")
            check_refusals()
        log(f"{day} ({day:%A}) ids {lo}-{hi}: {len(found)} puzzles")
        for line in found:
            log(f"  {line}")
    return probes


#: Calibration: Saturdays walked from a known (date, id), each week's window
#: centred on the last found id moved by the measured weekly step.
CAL_RADII = (150, 600, 1500)
CAL_STEP = 150
CAL_SMOOTH = 3


def probe_window(date, centre, pool, tried):
    """[(id, data)] of every puzzle the feed has on `date` in the first of
    CAL_RADII (widening outward from `centre`) that holds any; [] if none."""
    for radius in CAL_RADII:
        ids = [i for r in range(radius + 1) for i in ((centre + r, centre - r) if r else (centre,))
               if i > 0 and i not in tried]
        tried.update(ids)
        hits = []
        for at in range(0, len(ids), CHUNK):
            chunk = ids[at:at + CHUNK]
            hits += [(i, d) for i, d in zip(chunk, pool.map(lambda i: fetch(date, i), chunk)) if d]
            check_refusals()
        if hits:
            return hits
    return []


def calibrate(start, weeks, pool, log=print):
    """Walk Saturdays from `start` (date, id) `weeks` weeks on (positive) or back
    (negative): cache every puzzle found on each date, so cache_ids
    centres later searches there, and learn the id step per week. Returns the
    [(date, id)] anchors found; a week with nothing in the widest window is
    logged empty and skipped, the next week centred on the same last id."""
    direction = 1 if weeks > 0 else -1
    found, per_week = [start], CAL_STEP
    for k in range(1, abs(weeks) + 1):
        date = start[0] + datetime.timedelta(days=7 * k * direction)
        last_date, last_id = found[-1]
        gap = abs((date - last_date).days) // 7
        centre = last_id + direction * round(per_week * gap)
        hits = probe_window(date, centre, pool, set())
        if not hits:
            log(f"{date}: nothing within {CAL_RADII[-1]} of id {centre}")
            continue
        for i, data in hits:
            durable(lambda i=i, data=data: None if cache_path(date, i).exists() else
                    cache_path(date, i).write_text(json.dumps(data, ensure_ascii=False),
                                                   encoding="utf-8"), log)
        anchor = sorted(i for i, _ in hits)[len(hits) // 2]
        found.append((date, anchor))
        recent = found[-(CAL_SMOOTH + 1):]
        spans = [(abs(b[1] - a[1]) / max(1, abs((b[0] - a[0]).days) // 7))
                 for a, b in zip(recent, recent[1:])]
        per_week = sum(spans) / len(spans)
        log(f"{date}: {len(hits)} puzzles, anchor id {anchor} (centre {centre}, step now "
            f"{per_week:.0f} a week)")
    return found


def easter(year):
    """Easter Sunday (the anonymous Gregorian computus)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 19 * l) // 433
    month, day = divmod(h + l - 7 * m + 114, 31)
    return datetime.date(year, month, day + 1)


def uk_holidays(lo, hi):
    """The days a Jumbo may print besides a Saturday, from `lo` to `hi`: New Year's
    Day and the 2nd, Good Friday, Easter Monday, the early and spring May and the
    late August bank holidays, and 24-28 December (with the days they are moved to).
    Never a Sunday, when The Times does not print."""
    def last_monday(y, m):
        d = datetime.date(y, m + 1, 1) - datetime.timedelta(days=1)
        return d - datetime.timedelta(days=d.weekday())

    out = set()
    for y in range(lo.year, hi.year + 1):
        e = easter(y)
        first_may = datetime.date(y, 5, 1)
        out |= {datetime.date(y, 1, 1), datetime.date(y, 1, 2), datetime.date(y, 1, 3),
                e - datetime.timedelta(days=2), e + datetime.timedelta(days=1),
                first_may + datetime.timedelta(days=(7 - first_may.weekday()) % 7),
                last_monday(y, 5), last_monday(y, 8)}
        out |= {datetime.date(y, 12, d) for d in range(24, 29)}
    return sorted(d for d in out if lo <= d <= hi and d.weekday() != 6)


#: Ids either side of the known ones (those of the days round, other types)
#: the sweep also probes: Jumbo ids sat 700 above the Daily's in 2016 and 226
#: below it in 2017.
SWEEP_MARGIN = 1000
SWEEP_NEAR_DAYS = 10
SWEPT = CACHE / "jumbo-sweep-covered.txt"


def sweep_dates(lo, hi):
    """Every Saturday from `lo` to `hi`, and the uk_holidays in that span, in date order."""
    days = {lo + datetime.timedelta(days=k) for k in range((hi - lo).days + 1)
            if (lo + datetime.timedelta(days=k)).weekday() == 5}
    return sorted(days | set(uk_holidays(lo, hi)))


def swept_dates():
    """The dates the sweep has already covered with no unanswered request."""
    if not SWEPT.exists():
        return set()
    return {datetime.date.fromisoformat(line[:10]) for line in SWEPT.read_text().splitlines()
            if line[:4].isdigit() and " 0 unanswered" in line}


def gap_holidays(dates):
    """Bank-holiday dates inside each gap between consecutive held Jumbo numbers
    (`dates` {number: date}) that holds more numbers than Saturdays: the extra
    numbers printed on another day."""
    out = set()
    nums = sorted(dates)
    for a, b in zip(nums, nums[1:]):
        da, db = dates[a], dates[b]
        if db <= da:
            continue
        saturdays = sum(1 for k in range(1, (db - da).days)
                        if (da + datetime.timedelta(days=k)).weekday() == 5)
        if b - a - 1 > saturdays:
            out |= set(uk_holidays(da + datetime.timedelta(days=1), db - datetime.timedelta(days=1)))
    return sorted(out)


def sweep_window(date, ids_by_date):
    """(lo, hi) ids to probe on `date`: those the days round it (not itself) hold,
    plus SWEEP_MARGIN either side; None where no id is known near."""
    near = [i for k in range(-SWEEP_NEAR_DAYS, SWEEP_NEAR_DAYS + 1) if k
            for i in ids_by_date.get(date + datetime.timedelta(days=k), [])]
    return (max(1, min(near) - SWEEP_MARGIN), max(near) + SWEEP_MARGIN) if near else None


def sweep(dates, pool, ids_by_date, log=print):
    """Probe every id of each date's window once, cache every puzzle met (any
    type), retry the requests that failed, and record the date, window, probes,
    puzzles and unresolved errors in SWEPT: a date with errors left is not covered.
    Returns {date: (lo, hi, probes, hits, errors)}."""
    out = {}
    for date in dates:
        window = sweep_window(date, ids_by_date)
        if window is None:
            log(f"{date}: no id known within {SWEEP_NEAR_DAYS} days; not swept")
            continue
        lo, hi = window
        ids = list(range(lo, hi + 1))
        hits, bad = [], []
        for at in range(0, len(ids), CHUNK):
            chunk = ids[at:at + CHUNK]
            for i, (data, ok) in zip(chunk, pool.map(lambda i: fetch_result(date, i), chunk)):
                if data:
                    hits.append((i, data))
                elif not ok:
                    bad.append(i)
            check_refusals()
        for i in list(bad):
            data, ok = fetch_result(date, i)
            if ok:
                bad.remove(i)
                if data:
                    hits.append((i, data))
        for i, data in hits:
            durable(lambda i=i, data=data: None if cache_path(date, i).exists() else
                    cache_path(date, i).write_text(json.dumps(data, ensure_ascii=False),
                                                   encoding="utf-8"), log)
        titles = "; ".join(f"{i} {d['copy'].get('title')!r}" for i, d in sorted(hits, key=lambda h: h[0])
                           if "jumbo" in (d["copy"].get("title") or "").lower())
        line = (f"{date} ids {lo}-{hi}: {len(ids)} probes, {len(hits)} puzzles, "
                f"{len(bad)} unanswered" + (f"; Jumbos {titles}" if titles else ""))
        log(line)
        durable(lambda line=line: open(SWEPT, "a").write(line + "\n"), log)
        out[date] = (lo, hi, len(ids), len(hits), len(bad))
    return out


def scan(date, lo, hi, pool, log=print):
    """Probe every id lo..hi on the one `date`, caching and logging every puzzle
    the feed answers (type and title). Returns the probe count."""
    ids = list(range(max(lo, 1), hi + 1))
    for at in range(0, len(ids), CHUNK):
        chunk = ids[at:at + CHUNK]
        for i, data in zip(chunk, pool.map(lambda i: fetch(date, i), chunk)):
            if data:
                log(f"{date} id {i} {data['copy'].get('crosswordtype')!r} {data['copy'].get('title')!r}")
                durable(lambda i=i, data=data: None if cache_path(date, i).exists() else
                        cache_path(date, i).write_text(json.dumps(data, ensure_ascii=False),
                                                       encoding="utf-8"), log)
        check_refusals()
    return len(ids)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--walk", action="store_true", help="cache every Quick the feed has")
    ap.add_argument("--first", action="store_true", help="fetch and file No 1 alone")
    ap.add_argument("--until", type=datetime.date.fromisoformat, help="walk no further")
    ap.add_argument("--below", type=int, help="walk no further than this number")
    ap.add_argument("--gaps", action="store_true", help="look again for numbers the walk skipped")
    ap.add_argument("--daily", type=int, nargs="+", metavar="N", help="find these Daily numbers")
    ap.add_argument("--daily-missing", nargs=2, type=datetime.date.fromisoformat,
                    metavar=("FROM", "TO"), help="find every Daily number missing on disk "
                    "between the filed numbers dated FROM and TO")
    ap.add_argument("--daily-narrow", nargs=2, type=datetime.date.fromisoformat,
                    metavar=("FROM", "TO"), help="cache the Dailies the feed has for these "
                    "dates, probing only the window around each date's Quick id")
    ap.add_argument("--daily-unseeded", nargs=2, type=datetime.date.fromisoformat,
                    metavar=("FROM", "TO"), help="like --daily-narrow, but only for dates with "
                    "no cached Quick within a week, seeded by interpolating between Quicks")
    ap.add_argument("--daily-series", action="store_true", help="--file files the Dailies")
    ap.add_argument("--quick", type=int, nargs="*", metavar="N",
                    help="find these Quick numbers, or with none every number missing "
                    "between the held ones")
    ap.add_argument("--jumbo", type=int, nargs="+", metavar="N", help="find these Jumbo numbers")
    ap.add_argument("--jumbo-missing", nargs=2, type=int, metavar=("LO", "HI"),
                    help="find every Jumbo number from LO to HI not on disk")
    ap.add_argument("--jumbo-series", action="store_true", help="--file files the Jumbos")
    ap.add_argument("--sunday", type=int, nargs="+", metavar="N",
                    help="find these Sunday Times Cryptic numbers")
    ap.add_argument("--mephisto", type=int, nargs="+", metavar="N",
                    help="find these Mephisto numbers")
    ap.add_argument("--series-file", choices=("sundaytimes", "mephisto"),
                    help="with --file, file the cached Sunday Times or Mephisto puzzles")
    ap.add_argument("--threads", type=int, default=JUMBO_THREADS,
                    help="threads for the Quick (--quick), Jumbo, Sunday Times and Mephisto search")
    ap.add_argument("--control", nargs=3, metavar=("SUNDAY", "LO", "HI"),
                    help="probe ids LO..HI on that Sunday and the days either side, "
                    "logging every puzzle answered, whatever its type")
    ap.add_argument("--calibrate", nargs=2, metavar=("DATE", "ID"),
                    help="walk Saturdays from this date and id, caching every puzzle the "
                    "feed has each week (see --weeks)")
    ap.add_argument("--scan", nargs=3, metavar=("DATE", "LO", "HI"),
                    help="probe every id LO..HI on one date, caching what answers")
    ap.add_argument("--sweep", nargs="*", metavar="DATE",
                    help="sweep by date: two dates FROM TO sweep every Saturday and holiday "
                    "between; any other number lists the dates to sweep")
    ap.add_argument("--sweep-gaps", action="store_true",
                    help="sweep the bank holidays in every gap between held Jumbo numbers that "
                    "holds more numbers than Saturdays (not the dates already swept)")
    ap.add_argument("--weeks", type=int, default=-52,
                    help="weeks for --calibrate: negative walks back, positive forward")
    ap.add_argument("--ascending", action="store_true",
                    help="search the numbers lowest first, not nearest the known ones first")
    ap.add_argument("--retry", action="store_true",
                    help="search again for numbers an earlier run did not find")
    ap.add_argument("--file", action="store_true", help="file the cached Quicks not on disk")
    ap.add_argument("--dry-run", action="store_true", help="count, write nothing")
    a = ap.parse_args(argv)
    if a.first:
        CACHE.mkdir(parents=True, exist_ok=True)
        data = fetch(*FIRST)
        if not data:
            print(f"Quick Cryptic No 1: {URL.format(date=f'{FIRST[0]:%Y%m%d}', id=FIRST[1])} "
                  "answered nothing", file=sys.stderr)
            return 1
        cache_path(*FIRST).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        file_all(only=1)
        import index_build
        index_build.reindex()
        return 0
    if a.daily_narrow:
        CACHE.mkdir(parents=True, exist_ok=True)
        lo, hi = a.daily_narrow
        have = {number_of(data) for _, _, data in cached(DAILY)} | set(filed_dailies())
        days = [lo + datetime.timedelta(days=k) for k in range((hi - lo).days + 1)]
        with concurrent.futures.ThreadPoolExecutor(NARROW_THREADS) as pool:
            narrow_daily(pool, days, have, log=lambda s: print(s, flush=True),
                         skip=set(filed_dailies().values()))
    if a.daily_unseeded:
        CACHE.mkdir(parents=True, exist_ok=True)
        lo, hi = a.daily_unseeded
        filed = filed_dailies()
        have = {number_of(data) for _, _, data in cached(DAILY)} | set(filed)
        days = [lo + datetime.timedelta(days=k) for k in range((hi - lo).days + 1)]
        days = [d for d in days if d not in set(filed.values()) and not quick_id_on(d)]
        print(f"{len(days)} dates have no Quick near", flush=True)
        with concurrent.futures.ThreadPoolExecutor(NARROW_THREADS) as pool:
            narrow_daily(pool, days, have, log=lambda s: print(s, flush=True),
                         quick_of=lambda d: quick_id_on(d, interpolate=True),
                         skip=set(filed.values()))
    if a.daily or a.daily_missing:
        CACHE.mkdir(parents=True, exist_ok=True)
        filed = filed_dailies()
        numbers = list(a.daily or [])
        if a.daily_missing:
            lo, hi = a.daily_missing
            inside = [n for n, d in filed.items() if lo <= d <= hi]
            numbers += [n for n in range(min(inside), max(inside) + 1) if n not in filed]
        quick_ids = {d: i for d, i, _ in cached(QUICK)}
        have = {number_of(data) for _, _, data in cached(DAILY)}
        with concurrent.futures.ThreadPoolExecutor(DAILY_THREADS) as pool:
            for n in numbers:
                if n not in have:
                    find_daily(pool, n, filed, quick_ids, log=lambda s: print(s, flush=True))
    if a.jumbo or a.jumbo_missing:
        numbers = list(a.jumbo or [])
        if a.jumbo_missing:
            lo, hi = a.jumbo_missing
            numbers += [n for n in range(lo, hi + 1) if n not in filed_jumbos()]
        find_jumbos(numbers, log=lambda s: print(s, flush=True), retry=a.retry,
                     threads=a.threads, ascending=a.ascending)
    if a.calibrate:
        start = (datetime.date.fromisoformat(a.calibrate[0]), int(a.calibrate[1]))
        durable(lambda: CACHE.mkdir(parents=True, exist_ok=True))
        with concurrent.futures.ThreadPoolExecutor(a.threads) as pool:
            calibrate(start, a.weeks, pool, log=lambda s: print(s, flush=True))
    if a.sweep_gaps:
        held = {n: d for n, d in filed_jumbos().items() if d}
        for date, pid, data in durable(lambda: cached(JUMBO)):
            if number_of(data):
                held[number_of(data)] = date  # the feed's own date beats the blog's
        days = [d for d in gap_holidays(held) if d not in durable(swept_dates)]
        print(f"{len(days)} bank holidays in number gaps to sweep", flush=True)
        durable(lambda: CACHE.mkdir(parents=True, exist_ok=True))
        ids = durable(cache_ids)
        with concurrent.futures.ThreadPoolExecutor(a.threads) as pool:
            sweep(days, pool, ids, log=lambda s: print(s, flush=True))
    if a.sweep:
        given = [datetime.date.fromisoformat(x) for x in a.sweep]
        days = sweep_dates(*given) if len(given) == 2 and given[0] < given[1] and \
            (given[1] - given[0]).days > 14 else sorted(given)
        done = durable(swept_dates)
        if len(given) > 2 or len(days) != len(given):
            days = [d for d in days if d not in done]
        durable(lambda: CACHE.mkdir(parents=True, exist_ok=True))
        ids = durable(cache_ids)
        with concurrent.futures.ThreadPoolExecutor(a.threads) as pool:
            sweep(days, pool, ids, log=lambda s: print(s, flush=True))
    if a.scan:
        day = datetime.date.fromisoformat(a.scan[0])
        durable(lambda: CACHE.mkdir(parents=True, exist_ok=True))
        with concurrent.futures.ThreadPoolExecutor(a.threads) as pool:
            n = scan(day, int(a.scan[1]), int(a.scan[2]), pool, log=lambda s: print(s, flush=True))
        print(f"{n} probes on {day}", flush=True)
    if a.control:
        day, lo, hi = datetime.date.fromisoformat(a.control[0]), int(a.control[1]), int(a.control[2])
        with concurrent.futures.ThreadPoolExecutor(a.threads) as pool:
            n = control(day, lo, hi, pool, log=lambda s: print(s, flush=True))
        print(f"{n} probes", flush=True)
    if a.quick is not None and not a.quick:
        held = filed_jumbos(SERIES[QUICK])
        a.quick = [n for n in range(min(held, default=0), max(held, default=0)) if n not in held]
    for numbers, kind in ((a.quick, QUICK), (a.sunday, SUNDAY_TIMES), (a.mephisto, MEPHISTO)):
        if numbers:
            find_jumbos(numbers, log=lambda s: print(s, flush=True), retry=a.retry,
                        kind=kind, threads=a.threads)
    if a.walk:
        walk(a.until, a.below, log=lambda s: print(s, flush=True))
        forget(CACHE)  # the walk wrote; the next listing must see it
    if a.gaps:
        fill_gaps(log=lambda s: print(s, flush=True))
    if a.file:
        if a.jumbo or a.jumbo_missing or a.sunday or a.mephisto or a.quick or a.gaps or a.daily or a.daily_missing:
            forget(CACHE)
        file_all(write=not a.dry_run,
                 kind=(JUMBO if a.jumbo_series else
                       {"sundaytimes": SUNDAY_TIMES, "mephisto": MEPHISTO}.get(a.series_file) or
                       (DAILY if a.daily_series else QUICK)))
        if not a.dry_run:
            import index_build
            index_build.reindex()
    return 0


if __name__ == "__main__":
    sys.exit(main())
