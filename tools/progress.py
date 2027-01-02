#!/usr/bin/env python3
"""How far the site has got toward every puzzle: per series and per day, how
many are known to exist, acquired, filed, solved and hinted. /progress/
(tools/build_seo_pages.py) draws it.

tools/progress_record.py writes it; this reads it, and imports nothing that
reads the corpus, since the page build imports it.

The phases, each a count of one series' puzzles on one day:

  known     the coverage ledger's `exist` (tools/coverage.py)
  acquired  the ledger's `filed`, in the ledger's own deduplicated units, so
            known - acquired is exactly what the ledger says is missing
  filed     puzzle files (puzzle_paths.puzzle_files)
  solved    files with every answer (the index's hasSolutions)
  hinted    files with every clue annotated (the index's annotated)
  downloaded  scans on the media disk a read queue reads: archive.org and
            Gale editions (file_archive_org_puzzles' papers), Gale Listener
            pages, Trove articles
  queued    of those, the ones never read (no ledger row holding a read)
  recoverable  the missing puzzles the ledger flags `actionable`: a source is
            known and a fix or a retry would file them (never-read scans,
            blank clues, no grid, a book not split, ...). It includes the
            queued ones, so queued is taken off it (nested() `reread`).

A file counts as hinted only when it is also solved, so hinted <= solved <=
filed. nested() puts every series in one chain, known >= downloaded >= filed
>= solved >= hinted, where downloaded is filed plus queued: the scans on disk
include editions already read and filed, so the raw downloaded is not a layer
above filed. A sixth link, `reachable`, is downloaded plus the recoverable
puzzles that are not unread scans (the page's "Found, to retry"); known less
reachable is what has no source found. The funnel and the by-series bars
draw that chain.

downloaded and queued count puzzles: one per newspaper print date (each
edition prints one cryptic; a date on disk from both Gale and archive.org, or
twice in one item, is one puzzle, read once any copy is) or Listener puzzle
number (its pages and report page once), and a Trove article times the share
of read articles holding a Canberra puzzle of its own (tools/edition_backlog.py). The queue's daily
inflow is downloaded's gain, its outflow that gain less queued's. Nights
before progress_record.py first counted them are backfilled
(`progress_record.py backfill-queue`): a scan dated by its file's mtime on
the media disk, its read by its ledger row's first readAt; null before any
scan landed.

known and acquired are null on a day no ledger was saved, and for a series the
ledger does not count. The site is built from a one-commit checkout, so the
history has to be committed: `progress_record.py record` runs nightly
(tools/daily_update.sh unit_ratings) and reads the ledger tools/coverage.sh
saved that morning.

Filed, solved and hinted are live, though: every site deploy builds the index
from the puzzle files and with_today() lays index_counts() of it over today's
row, so the page moves with each push. Known/acquired and downloaded/queued
need the ledger and the media disk, which the deploy has not got, so they are
the newest recorded night's. Recording more often would only reach the page as
a commit an hour; it is left nightly.

Its `backfill` dates each file by its source.acquiredOn, its answers by the
later of that and solutions.date, and its hints by its first "Annotate <id>"
commit (else acquiredOn), and takes known/acquired from the saved ledgers. A
day already held is kept as recorded.
"""
import collections
import datetime
import json
from pathlib import Path

import coverage_plans
import renamed_ids
import series as series_meta
import set_aside

ROOT = Path(__file__).resolve().parent.parent
HISTORY = ROOT / "tools" / "data" / "progress.json"
#: The newest nightly count, numbers only: {"at": day, "series": {s: [known, acquired, downloaded, queued,
#: recoverable]}, "piles": {s: {"<source>/<cause>": puzzles}}, "moved": {s: {coverage_plans key: day}}, "readPace": n,
#: "waiting": {s: {"<source>/<cause>": [puzzle id, number or print date]}}}: each series' ledger buckets, which puzzles
#: those in the target are (held_since), and the day each of its piles last shrank (coverage.moved); read_pace() of the unread pages.
COUNTS = ROOT / "tools" / "data" / "progress_counts.json"
#: The same ledger buckets night by night, for /progress/'s lines: {day: {"known": {s: [known, acquired]}, "piles": as
#: COUNTS has them, "clues": {s: clue_lists() of that night, where it was counted}}}. One line a day, merged per day
#: (tools/json_merge.py). The buckets are kept, not the piles they make, so a new plan redraws every night alike.
PILE_NIGHTS = ROOT / "tools" / "data" / "pile_nights.json"
#: The last two count the puzzles on the site set aside (set_aside.on_site) among the unsolved and among the solved
#: with no hints: they are in neither pile and not in the target.
PHASES = ("known", "acquired", "filed", "solved", "hinted", "downloaded", "queued", "recoverable",
          "answers_later", "hints_later")
KNOWN, ACQUIRED, FILED, SOLVED, HINTED, DOWNLOADED, QUEUED, RECOVERABLE, ANSWERS_LATER, HINTS_LATER = range(len(PHASES))


def load(path=None):
    """{day: {series: [count per PHASES]}}, days in order; a row saved
    before a phase existed reads None for it."""
    path = path or HISTORY
    if not path.exists():
        return {}
    days = json.loads(path.read_text(encoding="utf-8"))
    return {d: {s: c + [None] * (len(PHASES) - len(c)) for s, c in days[d].items()} for d in sorted(days)}


def _trimmed(c):
    while c and c[-1] is None:
        c = c[:-1]
    return c


def save(days, path=None):
    """One day a line, so a night's row is a one-line diff; trailing nulls
    are left off (load() puts them back)."""
    path = path or HISTORY
    lines = [f" {json.dumps(d)}: "
             f"{json.dumps({s: _trimmed(c) for s, c in days[d].items()}, sort_keys=True, separators=(',', ':'))}"
             for d in sorted(days)]
    path.write_text("{\n" + ",\n".join(lines) + "\n}\n", encoding="utf-8")


def file_counts(rows):
    """{series: [filed, solved, hinted]} from (series, solved, hinted[, set aside]) rows; a series with a puzzle set
    aside (set_aside.on_site) has two more, those unsolved and those solved."""
    out = collections.defaultdict(lambda: [0, 0, 0])
    later = collections.defaultdict(lambda: [0, 0])
    for series, solved, hinted, *aside in rows:
        c = out[series]
        c[0] += 1
        c[1] += bool(solved)
        c[2] += bool(solved and hinted)
        if aside and aside[0]:
            later[series][bool(solved)] += 1
    return {s: c + later[s] if s in later else c for s, c in out.items()}


def index_counts(puzzles, later=None):
    """file_counts() of index rows (puzzles/index.json's "puzzles"), whose
    hasSolutions, annotated, numeric, quotations and later are the same tests progress_record.puzzle_row()
    applies to the files (puzzle_io.puzzle_is_solved / hints_complete / stuck_unsolved)."""
    import puzzle_io
    later = set_aside.load_later() if later is None else later

    def row(p):
        solved, hinted = p.get("hasSolutions"), p.get("annotated") or puzzle_io.takes_no_hints(p)
        return p["series"], solved, hinted, set_aside.on_site(p.get("id"), solved, hinted, p.get("later"), later)
    return file_counts(map(row, puzzles))


def own(row):
    """[known, acquired] of one series' saved ledger row, less the puzzles it
    lists as filed under another series (the ledger's `reprinted`: a Canberra
    Times puzzle that is the Times' own, a book's that is a Guardian's, a
    Telegraph puzzle held as a book's). The
    series that holds the file counts it, so counting it here too would show
    it as a puzzle still to find."""
    gone = row.get("reprinted", 0)
    return [row["exist"] - gone, row["filed"] - gone]


def recoverable(row):
    """The puzzles one series' saved ledger row flags `actionable` (its
    buckets'), or the row's own `recoverable` when it was saved without
    buckets (progress_counts.json); None when it holds neither."""
    if "buckets" in row:
        return sum(b["puzzles"] for b in row["buckets"] if b.get("actionable"))
    return row.get("recoverable")


#: When ratings.yml's daily row is due, UTC: the time of its first cron.
ROW_DUE = datetime.timedelta(hours=13, minutes=37)


def due_day(now=None):
    """The day the newest row is due for. GitHub may start a run hours late, past midnight UTC: its count belongs
    to the day it was due, or that day has no row and the next has two."""
    return ((now or datetime.datetime.now(datetime.timezone.utc)) - ROW_DUE).date().isoformat()


def live_day(now, nights):
    """The day a page built at `now` (London) gives its live counts: the history's own day (due_day), not the
    calendar's, whose midnight opens a day nothing has counted yet, drawn as a day skipped. A night already
    counted for a later date, up to the calendar's, moves it on."""
    due = due_day(now.astimezone(datetime.timezone.utc) if now.tzinfo else now)
    return max(due, min(max(nights, default=due), now.date().isoformat()))


def day_row(files, ledger, backlog=None):
    """One day's {series: [count per PHASES]}: files is file_counts(), ledger
    is a saved coverage ledger or None, backlog edition_backlog.counts()'s
    {series: [downloaded, queued]} or None."""
    led = (ledger or {}).get("series", {})
    backlog = backlog or {}
    return {s: [*(own(led[s]) if s in led else [None, None]),
                *files.get(s, [0, 0, 0])[:3],
                *backlog.get(s, [None, None]),
                recoverable(led[s]) if s in led else None,
                *(files.get(s, [])[3:] or [None, None])]
            for s in sorted(files.keys() | led.keys() | backlog.keys())}


# ------------------------------------------------------------ what the page reads

def totals(row):
    """[count per PHASES] summed over a day's series; known and acquired are
    None when no series has them."""
    out = []
    for i in range(len(PHASES)):
        vals = [c[i] for c in row.values() if c[i] is not None]
        out.append(sum(vals) if vals else None)
    return out


def with_today(days, files, today):
    """days with today's file phases replaced by files (file_counts() of the
    index being built), and known/acquired and downloaded/queued each carried
    from the newest day that has them, so the page shows the build's own corpus."""
    days = dict(days)
    carried, queue, fixable = {}, {}, {}
    for d in sorted(days):
        if d < today:
            for s, c in days[d].items():
                if c[KNOWN] is not None:
                    carried[s] = c[:2]
                if c[QUEUED] is not None:
                    queue[s] = c[DOWNLOADED:QUEUED + 1]
                if c[RECOVERABLE] is not None:
                    fixable[s] = c[RECOVERABLE]
    row = {s: list(c) for s, c in days.get(today, {}).items()}
    for s in files.keys() | carried.keys() | queue.keys() | fixable.keys() | row.keys():
        old = row.get(s, [None] * len(PHASES))
        head = old[:2] if old[KNOWN] is not None else carried.get(s, [None, None])
        tail = old[DOWNLOADED:QUEUED + 1] if old[QUEUED] is not None else queue.get(s, [None, None])
        fix = old[RECOVERABLE] if old[RECOVERABLE] is not None else fixable.get(s)
        row[s] = head + files.get(s, [0, 0, 0])[:3] + tail + [fix] + (files.get(s, [])[3:] or [None, None])
    days[today] = dict(sorted(row.items()))
    return dict(sorted(days.items()))


def load_counts(path=None):
    """COUNTS, or {} with none."""
    try:
        return json.loads((path or COUNTS).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def load_nights(path=None):
    """PILE_NIGHTS, or {} with none."""
    return load_counts(path or PILE_NIGHTS)


def night_splits(days, nights):
    """{day: {series: Split}} for each night whose buckets and whose row of the history are both held; no other day
    has one."""
    out = {}
    for day in sorted(nights.keys() & days.keys()):
        night = nights[day]
        row = with_counts(days[day], {"piles": night["piles"], "series": night["known"]})
        out[day] = {s: split(c, night["piles"].get(s, {}), night.get("clues", {}).get(s, 0)) for s, c in row.items()}
    return out


def with_counts(row, counts):
    """`row` ({series: count per PHASES}) with known and acquired as `counts` (COUNTS) has them, for each
    series it holds the piles of: the piles add up only against the count they were made with."""
    out = {s: list(c) for s, c in row.items()}
    for s in counts.get("piles", {}):
        known = counts["series"][s][:2]
        out[s] = known + out.get(s, [None, None, 0, 0, 0])[2:]
    return out


#: One series' puzzles: `piles` {coverage_plans.PLANS key: puzzles left} and `hinted` make up `target`;
#: `absent`
#: {key: puzzles} have no known free copy (coverage_plans.outside) and are not in it; `outside` is their total.
Split = collections.namedtuple("Split", "hinted piles absent")
Split.outside = property(lambda self: sum(self.absent.values()))
Split.target = property(lambda self: self.hinted + sum(self.piles.values()))


def clue_lists(root=ROOT):
    """{series: puzzles held as clues with no grid}: the files in clues_only/, less a book's copy of a puzzle
    held elsewhere (renamed_ids.json). Counted off the files, never as the ledger's acquired less the row's filed:
    those are two counts of two hours, and every puzzle filed between them read as one with no grid."""
    return count_clue_lists((root / "clues_only").glob("*/*.json"), root)


def count_clue_lists(paths, root=ROOT):
    """clue_lists() of the files named."""
    renamed = renamed_ids.read(root / "tools" / "data" / "renamed_ids.json")
    return collections.Counter(series_meta.parse_id(stem)[0] for stem in (Path(p).stem for p in paths)
                               if stem not in renamed)


def _later(c, filed, solved, hinted):
    """(answers, hints) of `c`'s puzzles set aside, never more than wait for each."""
    answers, hints = [n or 0 for n in [*c[ANSWERS_LATER:], 0, 0][:2]]
    return min(answers, filed - solved), min(hints, solved - hinted)


def aside_clue_lists(root=ROOT):
    """{series: those of clue_lists() set aside for work by hand (set_aside.LIST)}."""
    aside = {i for i, e in set_aside.load().items() if e.reason == set_aside.BY_HAND}
    return count_clue_lists((p for p in (root / "clues_only").glob("*/*.json") if p.stem in aside), root)


def held_since(puzzles, waiting):
    """{series: {"<source>/<cause>": n}}: how many of each pile's puzzles (COUNTS' "waiting": ids, numbers or print
    dates) the index rows `puzzles` now hold."""
    keys = collections.defaultdict(set)
    for p in puzzles:
        keys[p["series"]].update((p.get("id"), p.get("number"), p.get("date")))
    return {s: {name: len(keys[s].intersection(of)) for name, of in piles.items()} for s, piles in waiting.items()}


def split(c, buckets, gridless=0, aside=0, held=None):
    """The Split of one series' row `c`, its ledger `buckets` ({"<source>/<cause>": puzzles}) and its clue_lists(),
    `aside` of which are set aside (aside_clue_lists) and so not left.

    The target is what is known less `outside`, so target + outside is every puzzle known. The files are
    live and the buckets last night's: a puzzle filed since is still in a bucket, so the surplus comes off
    the piles being worked, the unread pages first, then the largest. What is left over is an issue printed
    since the count, and the target grows by it. A puzzle no bucket explains is "unsorted", in the target.

    Nothing is "unsorted" for want of a file the count already had: `filed` for that sum is never under the count's
    own `acquired`, since a row of the history may be older than its count (pile_track.counted: yesterday's row read
    Canberra's files filed overnight as 188 puzzles no bucket explained).

    With `held` (held_since of this series; {} for none) the count says which puzzles each pile is, so a bucket loses
    only those now on the site, and no other new file comes off a pile. The surplus rule is for a count with no
    "waiting"."""
    known, acquired, filed, solved, hinted = c[:5]
    solved = min(solved, filed)
    hinted = min(hinted, solved)
    answers_later, hints_later = _later(c, filed, solved, hinted)
    piles, absent = collections.Counter(), collections.Counter()
    for name, n in buckets.items():
        bucket = tuple(name.split("/", 1))
        into = absent if coverage_plans.outside(*bucket) else piles
        into[coverage_plans.plan_key(*bucket) or "unsorted"] += n - min(n, (held or {}).get(name, 0))
    absent["by-hand"] += aside
    outside = sum(absent.values())
    piles["grid"] += gridless - aside
    over = sum(piles.values()) - max((known or 0) - outside - max(filed, acquired or 0), 0)
    piles["unsorted"] += max(-over, 0)
    for key in sorted(piles, key=lambda k: (k != "read", -piles[k])) if held is None else ():
        off = min(max(over, 0), piles[key])
        piles[key] -= off
        over -= off
    piles["hints"], piles["answers"] = solved - hinted - hints_later, filed - solved - answers_later
    absent["by-hand"] += answers_later + hints_later
    return Split(hinted, {k: n for k, n in piles.items() if n}, {k: n for k, n in absent.items() if n})


def site_piles(days):
    """{(series, key): (puzzles, the day it last moved)} of the newest day's piles that no ledger bucket holds:
    on the site and waiting for hints or answers. New puzzles refill both, so they move on a day hints or
    answers were added, not on one the pile shrank."""
    marks, now = [], {}
    for day in sorted(days):
        now, mark = {}, {}
        for s, c in days[day].items():
            filed, solved, hinted = c[2:5]
            solved = min(solved, filed)
            hinted = min(hinted, solved)
            answers_later, hints_later = _later(c, filed, solved, hinted)
            now.update({(s, "hints"): solved - hinted - hints_later, (s, "answers"): filed - solved - answers_later})
            mark.update({(s, "hints"): -hinted, (s, "answers"): -solved})
        marks.append((day, mark))
    fell = coverage_plans.last_fell(marks)
    return {k: (n, fell[k]) for k, n in now.items() if n}


def read_pace(points, window=7):
    """Pages a day the unread pile shrank over the last `window` nights of [(day, unread)], the median night
    net of new downloads (steady_rate); 0 when it is not shrinking."""
    return max(round(-(steady_rate(points, window) or 0), 1), 0)


FUNNEL = ("known", "downloaded", "filed", "solved", "hinted")


def nested(c):
    """[known, downloaded, filed, solved, hinted, reachable] for one series'
    row c; the first five each at most the one before, reachable between known
    and downloaded. Downloaded is filed plus the unread scans, the unread
    capped at what is known and not yet filed (a scan may hold a puzzle
    already filed from another source). Reachable is downloaded plus the
    recoverable puzzles that are not unread scans (`reread`), capped at what is
    known and not yet downloaded, never below 0. A series the ledger does not
    count has no known, so its whole is its downloaded and it has no reread;
    known is never below it."""
    known, _, filed, solved, hinted, _, queued, fixable = [*c, *[None] * len(PHASES)][:8]
    solved = min(solved, filed)
    hinted = min(hinted, solved)
    unread = queued or 0
    if known is not None:
        unread = min(unread, max(known - filed, 0))
    downloaded = filed + unread
    reread = 0
    if known is not None:
        reread = min(max((fixable or 0) - (queued or 0), 0), max(known - downloaded, 0))
    return [max(known or 0, downloaded), downloaded, filed, solved, hinted, downloaded + reread]


def nested_totals(row):
    """nested() summed over a day's series."""
    return [sum(col) for col in zip(*(nested(c) for c in row.values()))]


def funnel_series(days, stage):
    """[(day, nested_totals()[stage])] over the days that counted the stage:
    known from the first ledger, downloaded from the first night the queue was
    counted (before it, downloaded would read as just filed and its pace would
    jump the night counting began), filed, solved and hinted every day. The
    /progress/ bars and table both read this, so their numbers are one source."""
    need = {0: KNOWN, 1: QUEUED}.get(stage)
    return [(d, nested_totals(row)[stage]) for d, row in days.items()
            if need is None or any(c[need] is not None for c in row.values())]


def measured(days, phases=None):
    """days without the nights that repeat the night before. A night whose
    counts (all of them, or only the columns in `phases`, over the series
    that have any) equal the previous night's is a count carried over, not a
    measurement: its zero is no pace. The queue's downloaded and queued are
    carried when the nightly count of the backlog did not run, though the
    file phases beside them moved, so the queue passes its two columns."""
    cols = range(len(PHASES)) if phases is None else phases
    out, last = {}, None
    for d, row in days.items():
        key = {s: tuple(c[i] if i < len(c) else None for i in cols) for s, c in row.items()}
        key = {s: v for s, v in key.items() if any(x is not None for x in v)}
        if key != last:
            out[d] = row
        last = key
    return out


def series_of(days, phase):
    """[(day, total)] for one phase over the days that have it."""
    return [(d, t) for d, row in days.items() if (t := totals(row)[phase]) is not None]


def daily(points):
    """[(day, gain since the previous point)] from series_of(); a gap of
    several days counts on the day it closes."""
    return [(d, n - p) for (_, p), (d, n) in zip(points, points[1:])]


def steady_rate(points, window):
    """The usual gain a day over the last `window` days of series_of(): the
    median of the days' gains, a gap of several days giving each its share. A
    mean over the window is the one-day burst that cleared a backlog (the 1 Dec
    to 3 Dec hints run) divided across the week, and dates what is left as
    soon, long after the pace stopped; the median ignores a day that stands
    alone. None with fewer than two points in the window."""
    if len(points) < 2:
        return None
    day = datetime.date.fromisoformat
    start = day(points[-1][0]) - datetime.timedelta(days=window)
    inside = [(d, n) for d, n in points if day(d) >= start]
    if len(inside) < 2:
        inside = points[-2:]
    gains = []
    for (a, p), (b, n) in zip(inside, inside[1:]):
        span = (day(b) - day(a)).days
        if span > 0:
            gains += [(n - p) / span] * span
    if not gains:
        return None
    gains.sort()
    mid = len(gains) // 2
    return gains[mid] if len(gains) % 2 else (gains[mid - 1] + gains[mid]) / 2


def rate(points, window):
    """Mean gain a day over the last `window` days of series_of(), or None
    with fewer than two points in it."""
    if len(points) < 2:
        return None
    end = datetime.date.fromisoformat(points[-1][0])
    start = end - datetime.timedelta(days=window)
    inside = [(d, n) for d, n in points if datetime.date.fromisoformat(d) >= start]
    if len(inside) < 2:
        inside = points[-2:]
    span = (datetime.date.fromisoformat(inside[-1][0])
            - datetime.date.fromisoformat(inside[0][0])).days
    return (inside[-1][1] - inside[0][1]) / span if span else None
