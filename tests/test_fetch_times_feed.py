#!/usr/bin/env python3
# Does tools/fetch_times_feed.py turn the Times player's data.json into a
# puzzle, and refuse one whose clues do not cover the grid?
#
#     python3 tests/test_fetch_times_feed.py
import datetime
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
import _path  # puts tools/ on sys.path
import fetch_times_feed as f
from _check import want_got_expected_brackets as check, fails


def convert(drop_clue):
    """One line per entry, or the refusal."""
    # 3x3 with a block in the middle; the solution string's space is the block,
    # so the lights are the four edges: 1 across, 1 down, 2 down, 3 across.
    data = {"headline": "Times Quick Cryptic (Number 01)", "copy": {
        "title": "Times Quick Cryptic (Number 01)", "id": "100", "setter": "Des",
        "crosswordtype": "Quick Cryptic", "gridsize": {"cols": "3", "rows": "3"},
        "settings": {"solution": "CATO EWED"},
        "clues": [
            {"title": "Across", "clues": [
                {"number": "1", "clue": "Pet", "format": "3", "answer": "CAT"},
                {"number": "3", "clue": "Married", "format": "1-2", "answer": "W-ED"}]},
            {"title": "Down", "clues": [
                {"number": "1", "clue": "Dairy animal", "format": "3", "answer": "COW"},
                {"number": "2", "clue": "Digit", "format": "3", "answer": "TED"}]}]}}
    if drop_clue:
        data["copy"]["clues"][1]["clues"].pop()
    p, why = f.convert(data, datetime.date(2014, 3, 10))
    if why:
        return why
    lines = [" ".join([p["id"], p["date"], p["setter"], p["source"]["url"]])]
    for e in p["entries"]:
        lines.append(" ".join(str(x) for x in (
            e["number"], e["direction"], e["position"]["x"], e["position"]["y"],
            e["clue"]["text"], e["clue"]["enumeration"], e.get("solution"))))
    return "\n".join(lines)


def daily():
    """A Daily's clue with HTML entities files as series "times", unescaped."""
    data = {"headline": "Times Cryptic No 26829", "copy": {
        "title": "Times Cryptic No 26829", "id": "26266", "setter": "",
        "crosswordtype": "Cryptic", "gridsize": {"cols": "3", "rows": "3"},
        "settings": {"solution": "CATO EWED"},
        "clues": [
            {"title": "Across", "clues": [
                {"number": "1", "clue": "Pet &mdash; it&rsquo;s", "format": "3", "answer": "CAT"},
                {"number": "3", "clue": "Married", "format": "1-2", "answer": "W-ED"}]},
            {"title": "Down", "clues": [
                {"number": "1", "clue": "Dairy animal", "format": "3", "answer": "COW"},
                {"number": "2", "clue": "Digit", "format": "3", "answer": "TED"}]}]}}
    p, why = f.convert(data, datetime.date(2017, 9, 13))
    first = why or (p["id"], p["series"], p["entries"][0]["clue"]["text"])
    return f"{first}\n{f.daily_dates(26830, {26829: datetime.date(2017, 9, 13)})[0].isoformat()}"


check("data.json becomes a puzzle: lights placed, enumerations kept, answers as letters",
      """timesquick-1 2014-03-10 Des https://feeds.thetimes.co.uk/puzzles/crossword/20140310/100/
1 across 0 0 Pet 3 CAT
3 across 0 2 Married 1-2 WED
1 down 0 0 Dairy animal 3 COW
2 down 2 0 Digit 3 TED""", convert(False))
check("a light with no clue is refused", "the clues do not cover the grid's lights", convert(True))
check("a Daily files as series times, entities unescaped; the next number is the next day",
      """('times-26829', 'times', 'Pet — it’s')
2017-09-14""", daily())

def narrow():
    """Ids probed per date, the hit cached, the misses skipped on a rerun."""
    import tempfile
    tmp = Path(tempfile.mkdtemp())
    f.CACHE, f.MISSES = tmp, tmp / "narrow-misses.txt"
    day = datetime.date(2015, 6, 2)
    probed = []

    def fake(date, pid):
        probed.append(pid)
        if pid == 5429:
            return {"headline": "x", "copy": {"title": "Times Cryptic No 26114",
                                              "crosswordtype": "Cryptic", "id": "5429"}}
        return None

    class Pool:
        map = staticmethod(lambda fn, xs: [fn(x) for x in xs])

    f.fetch = fake
    out = []
    for _ in range(2):
        probed.clear()
        stats = f.narrow_daily(Pool, [day, datetime.date(2015, 6, 7)], set(),
                               log=lambda s: None, quick_of=lambda d: (5441, d))
        out.append(f"{len(probed)} probed, {stats[day]}, "
                   f"cached {sorted(x.name for x in tmp.glob('*.json'))}")
    plain, after = f.narrow_ids(day, 5441), f.narrow_ids(day, 5441, 5440)
    far = plain.index(5441 + 161)
    outward = plain.index(5441 + 200) > far and plain.index(5441 - 161) > plain.index(5441 - 100)
    return "\n".join([*out, f"{plain[0]} {plain[-1]} {len(plain)} {after[0]} {len(after)} "
                      f"{far < 500} {outward}"])


check("the narrow search probes only the window round the Quick, skips Sundays, "
      "caches the hit and drops the probed misses on a rerun",
      """64 probed, (64, 1), cached ['20150602-5429.json']
64 probed, (64, 1), cached ['20150602-5429.json']
5405 5041 801 5436 802 True True""", narrow())

def jumbo():
    """A Jumbo shares the Daily's crosswordtype but files as timesjumbo, is
    never a Daily, and the Concise Jumbo is refused."""
    def feed(title, kind):
        return {"headline": title, "copy": {
            "title": title, "id": "26027", "setter": "", "crosswordtype": kind,
            "gridsize": {"cols": "3", "rows": "3"}, "settings": {"solution": "CATO EWED"},
            "clues": [
                {"title": "Across", "clues": [
                    {"number": "1", "clue": "Pet", "format": "3", "answer": "CAT"},
                    {"number": "3", "clue": "Married", "format": "1-2", "answer": "W-ED"}]},
                {"title": "Down", "clues": [
                    {"number": "1", "clue": "Dairy animal", "format": "3", "answer": "COW"},
                    {"number": "2", "clue": "Digit", "format": "3", "answer": "TED"}]}]}}

    j = feed("Times Cryptic Jumbo No 1284", "Cryptic")
    d = feed("Times Cryptic No 26826", "Cryptic")
    c = feed("Times Concise Jumbo No 1284", "Concise")
    p, why = f.convert(j, datetime.date(2017, 9, 9))
    s = feed("Sunday Times Cryptic No 4580", "Cryptic")
    m = feed("Mephisto No 3000", "Cryptic")
    j17 = feed("Times Cryptic Jumbo No 1274", "Jumbo")  # mid-2017: both Jumbos typed "Jumbo"
    c17 = feed("Times Concise Jumbo No 1274", "Jumbo")
    kinds = [f.kind_of(x) for x in (j, d, c, s, m, j17, c17)]
    sundays = [x.isoformat() for x in f.jumbo_dates(4581, {4580: datetime.date(2014, 3, 9)}, {},
                                                     f.SUNDAY_TIMES)]
    refused = f.convert(c, datetime.date(2017, 9, 9))[1]
    known = {1283: datetime.date(2017, 9, 2)}
    dates = [x.isoformat() for x in f.jumbo_dates(1284, known, {})[:3]]
    sp = f.convert(s, datetime.date(2014, 3, 9))[0]
    return (f"{why or (p['id'], p['series'], p['number'])}\n{kinds}\n{refused}\n{dates}\n"
            f"{sundays}\n{sp and (sp['id'], sp['series'])}")


check("a Jumbo is told from a Daily by its title and files as timesjumbo; the Concise Jumbo "
      "is no kind and refused; candidate dates run weekly from the neighbour, Saturday first",
      """('timesjumbo-1284', 'timesjumbo', 1284)
['Cryptic Jumbo', 'Cryptic', None, 'Sunday Times', 'Mephisto', 'Cryptic Jumbo', None]
not a puzzle this tool files (Concise)
['2017-09-09', '2017-09-08', '2017-09-07']
['2014-03-16']
('sundaytimes-4580', 'sundaytimes')""", jumbo())

def drop():
    """A cache write that fails while the share is away is retried, then lands."""
    calls, waits = [], []

    def action():
        calls.append(1)
        if len(calls) < 3:
            raise OSError("Host is down")
        return "written"

    f.sleep = waits.append
    out = f.durable(action, log=lambda s: None)
    return f"{out} after {len(calls)} tries, waited {waits}"


def seeded():
    """A date with no id known that week is seeded between its neighbours."""
    f.HINTS = {}
    ids = {datetime.date(2017, 12, 1): [100, 120], datetime.date(2018, 12, 1): [1100]}
    mid = f.jumbo_centres(datetime.date(2018, 6, 1), None, ids)
    near = f.jumbo_centres(datetime.date(2017, 12, 2), 5, ids)
    return f"{mid} {near}"


check("a week with no known id is seeded by interpolation; a known week is not",
      "[609] [5, 100, 120]", seeded())

def listed_once():
    """A folder is listed once per process however often cached() and cache_ids() ask."""
    import tempfile
    tmp = Path(tempfile.mkdtemp())
    (tmp / "20170909-26027.json").write_text("{}")
    (tmp / "narrow-misses.json").write_text("{}")
    f.CACHE, f.LIST_LOCK = tmp, tmp / "lock"
    f._LISTED.clear()
    first = dict(f.cache_ids())
    (tmp / "20170916-26753.json").write_text("{}")
    again = dict(f.cache_ids())
    f.forget(tmp)
    fresh = dict(f.cache_ids())
    return f"{len(first)} {len(again)} {len(fresh)}"


check("a folder is listed once and reused until forgotten; non-puzzle files are skipped",
      "1 1 2", listed_once())

def miscopied_count():
    """A plain count that disagrees with an answer and light that agree is corrected and
    recorded; a multi-part count, or an answer that disagrees with its light, is not."""
    def go(fmt_cat, answer_cat):
        data = {"headline": "Times Cryptic Jumbo No 1274", "copy": {
            "title": "Times Cryptic Jumbo No 1274", "id": "1", "setter": "",
            "crosswordtype": "Cryptic", "gridsize": {"cols": "3", "rows": "3"},
            "settings": {"solution": "CATO EWED"},
            "clues": [
                {"title": "Across", "clues": [
                    {"number": "1", "clue": "Pet", "format": fmt_cat, "answer": answer_cat},
                    {"number": "3", "clue": "Married", "format": "1-2", "answer": "W-ED"}]},
                {"title": "Down", "clues": [
                    {"number": "1", "clue": "Dairy animal", "format": "3", "answer": "COW"},
                    {"number": "2", "clue": "Digit", "format": "3", "answer": "TED"}]}]}}
        p, why = f.convert(data, datetime.date(2017, 7, 8))
        e = p["entries"][0]
        return (e["clue"]["enumeration"], e.get("solution"), p["solutions"].get("check"))

    return "\n".join(map(str, (go("2", "CAT"), go("2-1", "CAT"), go("2", "COWS"), go("3", "CAT"))))


check("a plain count that disagrees with an agreeing answer and light is corrected and noted; "
      "a multi-part count, or an answer that disagrees with its light, is left alone",
      """('3', 'CAT', "1-across: the feed's count (2) disagrees with its 3-letter answer and light; filed (3)")
('2-1', 'CAT', None)
('2', None, None)
('3', 'CAT', None)""", miscopied_count())

def padded_list():
    """A NUL-padded not-found list still reads as its numbers."""
    import tempfile
    path = Path(tempfile.mkdtemp()) / "jumbo-not-found.txt"
    path.write_bytes(b"1274\n1231\n" + b"\0" * 20)
    return f"{sorted(f.not_found_numbers(path))} {f.not_found_numbers(path.with_name('none'))}"


check("a NUL-padded not-found list reads as its numbers; a missing one as none",
      "[1231, 1274] set()", padded_list())

def square_grid():
    """A feed with no solution string but a grid of squares gives its blocks."""
    row = lambda *blanks: [{"Blank": "blank" if b else "", "Letter": "" if b else "A"} for b in blanks]
    data = {"copy": {"gridsize": {"cols": "3", "rows": "2"}, "settings": {"solution_hashed": "x"}},
            "grid": [row(0, 1, 0), row(0, 0, 0)]}
    return f.grid_of(data)


check("a grid of squares (late 2016) gives its blocks", "['.#.', '...']", str(square_grid()))

def calibrated():
    """Saturdays walked back follow a drifting id, skip an empty week and cache the hits."""
    import tempfile
    tmp = Path(tempfile.mkdtemp())
    f.CACHE, f.LIST_LOCK = tmp, tmp / "lock"
    start = datetime.date(2020, 12, 26)
    empty = datetime.date(2020, 12, 12)

    def fake(date, pid):
        week = (start - date).days // 7
        want = 47621 - 110 * week - (1000 if week > 5 else 0)  # a jump of 1000 after week 5
        return ({"copy": {"title": "Times Cryptic No 1", "crosswordtype": "Cryptic"}}
                if date != empty and date.weekday() == 5 and pid == want else None)

    class Pool:
        map = staticmethod(lambda fn, xs: [fn(x) for x in xs])

    f.fetch = fake
    got = f.calibrate((start, 47621), -7, Pool, log=lambda s: None)
    return f"{[(str(d), i) for d, i in got][:3]} {len(got)} {len(list(tmp.glob('*.json')))}"


check("calibration follows the weekly step back, skips an empty week and caches each hit "
      "(it crosses a 1000-id jump by widening)",
      "[('2020-12-26', 47621), ('2020-12-19', 47511), ('2020-12-05', 47291)] 7 6", calibrated())


def projected_last():
    """A far Jumbo's projected id is the last centre, after the interpolation."""
    f.HINTS = {}
    ids = {datetime.date(2017, 12, 30): [29597], datetime.date(2020, 12, 26): [47621]}
    return str(f.jumbo_centres(datetime.date(2019, 6, 1), None, ids, 40000))


check("a projected centre comes after the interpolation between two anchors",
      "[38147, 40000]", projected_last())

check("a number dated more than 12 weeks before the feed starts is before it; within 12 weeks it is "
      "uncertain and searched over the first Saturdays",
      "[True, False, False] [False, True, False] 12 2014-11-01",
      f"{[f.before_feed([datetime.date(2014, m, d)]) for m, d in ((7, 1), (9, 6), (11, 8))]} "
      f"{[f.near_feed_start([datetime.date(2014, m, d)]) for m, d in ((7, 1), (9, 6), (11, 8))]} "
      f"{len(f.first_saturdays())} {f.first_saturdays()[0]}")

def swept():
    """The sweep probes each id of a date's window once, retries what failed (a failure is no
    miss), caches any puzzle and records its coverage."""
    import tempfile
    tmp = Path(tempfile.mkdtemp())
    f.CACHE, f.LIST_LOCK, f.SWEPT = tmp, tmp / "lock", tmp / "swept.txt"
    day = datetime.date(2016, 3, 12)
    ids = {day - datetime.timedelta(days=2): [100], day + datetime.timedelta(days=3): [110],
           day: [999]}
    calls = {}

    def fake(date, pid):
        calls[pid] = calls.get(pid, 0) + 1
        if pid == 1080:  # the first request fails, the retry answers
            return (None, False) if calls[pid] == 1 else ({"copy": {"title": "Cryptic Jumbo 1196"}}, True)
        return (None, True)

    class Pool:
        map = staticmethod(lambda fn, xs: [fn(x) for x in xs])

    real, f.fetch_result = f.fetch_result, fake
    try:
        out = f.sweep([day], Pool, ids, log=lambda s: None)
    finally:
        f.fetch_result = real
    return (f"{f.sweep_window(day, ids)} {out[day]} {calls[1080]} "
            f"{sorted(x.name for x in tmp.glob('*.json'))} {f.sweep_window(datetime.date(2010, 1, 1), ids)} "
            f"{len(f.sweep_dates(datetime.date(2015, 12, 20), datetime.date(2015, 12, 31)))}")


check("the sweep probes the window (known ids either side of the date, not its own, plus 1000), "
      "retries a failed request, caches what it finds and covers the date; Saturdays and "
      "Christmas days are swept",
      "(1, 1110) (1, 1110, 1110, 1, 0) 2 ['20160312-1080.json'] None 4", swept())

def pushback():
    """Stray 5xx among answers never stop a run; sustained refusal does; a 429 that comes
    again after the pause stops it at once; a 5xx is retried after growing pauses."""
    import io
    import urllib.error
    out = []

    def reset():
        f._RECENT.clear()
        f._RUN[0] = 0
        f._SEEN_REFUSED.clear()

    reset()
    for k in range(400):  # a refusal every 10th request, for 400 requests
        f.note(k % 10 != 0, 503 if k % 10 == 0 else None)
        f.check_refusals()
    out.append("stray ok")
    reset()
    try:
        for _ in range(f.REFUSAL_RUN):
            f.note(False, 503)
            f.check_refusals()
        out.append("run not stopped")
    except f.FeedPushback:
        out.append("run stops")
    reset()
    try:
        for k in range(f.REFUSAL_WINDOW):  # a refusal every other request: share 0.5
            f.note(k % 2 == 0, 503 if k % 2 else None)
            f.check_refusals()
        out.append("share not stopped")
    except f.FeedPushback:
        out.append("share stops")
    reset()
    pauses = []
    f.sleep_for = pauses.append
    codes = iter([503, 503, None])

    def urlopen(req, timeout=0):
        code = next(codes)
        if code:
            raise urllib.error.HTTPError("u", code, "x", {}, io.BytesIO(b""))
        return io.BytesIO(b'{"data": {"copy": {}}}')

    f.urllib.request.urlopen = urlopen
    got = f.fetch_result(datetime.date(2016, 1, 2), 5)
    out.append(f"{got[1]} {pauses}")
    codes = iter([429, 429])
    pauses.clear()
    try:
        f.fetch_result(datetime.date(2016, 1, 2), 6)
        out.append("429 not stopped")
    except f.FeedPushback:
        out.append(f"429 stops after {pauses}")
    reset()
    return " | ".join(out)


check("stray refusals never stop a run, a sustained run or share does, a 5xx is retried after "
      "growing pauses, a repeated 429 stops it at once",
      "stray ok | run stops | share stops | True [2, 6] | 429 stops after [60]", pushback())

def holidays():
    """UK bank holidays are computed, and a number gap with more numbers than Saturdays
    gives its holidays."""
    d = datetime.date
    got = f.uk_holidays(d(2016, 1, 1), d(2016, 12, 31))
    none = f.gap_holidays({1223: d(2016, 8, 27), 1224: d(2016, 8, 29)})
    gap = f.gap_holidays({1301: d(2017, 12, 9), 1306: d(2018, 1, 6)})
    return (f"{f.easter(2016)} {d(2016, 3, 25) in got} {d(2016, 3, 28) in got} {d(2016, 5, 2) in got} "
            f"{d(2016, 5, 30) in got} {d(2016, 8, 29) in got} {d(2016, 12, 27) in got} "
            f"{none} {[x.isoformat() for x in gap][:3]}")


check("bank holidays are computed (2016-08-29 and Boxing Day's Tuesday included); a gap with more "
      "numbers than Saturdays gives its holidays, one with fewer none",
      "2016-03-27 True True True True True True [] ['2017-12-25', '2017-12-26', '2017-12-27']", holidays())

def checked_out():
    """Filing refuses a tree whose puzzles/<series> is empty."""
    import tempfile
    tmp = Path(tempfile.mkdtemp())
    empty = f.series_checked_out(tmp)
    (tmp / "2016").mkdir()
    (tmp / "2016" / "timesjumbo-1.json").write_text("{}")
    return f"{empty} {f.series_checked_out(tmp)}"


check("filing refuses a tree with no held puzzles of the series (a sparse checkout)",
      "False True", checked_out())

check("a title with the number alone still numbers the puzzle",
      "[1296, 3000, 26826, 1284]",
      str([f.number_of({"copy": {"title": t}}) for t in (
          "Times Cryptic Jumbo 1296", "Mephisto 3000", "Times Cryptic No 26826",
          "Times Cryptic Jumbo No 1284")]))

def italic():
    """A clue the feed marks up files as plain text with its italics beside it."""
    data = {"headline": "Times Quick Cryptic No 9", "copy": {
        "title": "Times Quick Cryptic No 9", "id": "100", "setter": "Des",
        "crosswordtype": "Quick Cryptic", "gridsize": {"cols": "3", "rows": "3"},
        "settings": {"solution": "CATO EWED"},
        "clues": [
            {"title": "Across", "clues": [
                {"number": "1", "clue": "See <i>Pet</i>", "format": "3", "answer": "CAT"},
                {"number": "3", "clue": "Married", "format": "1-2", "answer": "W-ED"}]},
            {"title": "Down", "clues": [
                {"number": "1", "clue": "Dairy animal", "format": "3", "answer": "COW"},
                {"number": "2", "clue": "Digit", "format": "3", "answer": "TED"}]}]}}
    clue = f.convert(data, datetime.date(2014, 3, 20))[0]["entries"][0]["clue"]
    return f"{clue['text']} {clue.get('italics')}"


check("a clue's italics leave its text and travel beside it",
      "See Pet [{'at': 4, 'length': 3}]", italic())


def index():
    """What is cached is listed off the index, each file read once."""
    import json
    import tempfile
    held = f.CACHE, f.INDEX
    f.CACHE = Path(tempfile.mkdtemp())
    f.INDEX = f.CACHE / "index.json"
    puzzle = {"copy": {"title": "Times Quick Cryptic No 1371", "crosswordtype": "Quick Cryptic"}}
    (f.CACHE / "20190611-43830.json").write_text(json.dumps(puzzle))
    first = f.cached_numbers()
    (f.CACHE / "20190611-43830.json").write_text("not read again")
    f.forget(f.CACHE)
    again = f.cached_numbers()
    f.CACHE, f.INDEX = held
    return f"{first} {first == again}"


check("the cached puzzles are listed by series, number and date, each file read once",
      "[('timesquick', 1371, '2019-06-11')] True", index())

def reprinted(held_clue):
    """A Daily the feed prints again, against the puzzle held under its number."""
    import json
    import tempfile
    import fetch_puzzle
    data = {"copy": {"title": "Times Cryptic No 13414", "id": "4688", "crosswordtype": "Cryptic",
                     "gridsize": {"cols": "3", "rows": "3"}, "settings": {"solution": "CATO EWED"},
                     "clues": [{"title": "Across", "clues": [
                         {"number": "1", "clue": "Pet", "format": "3", "answer": "CAT"},
                         {"number": "3", "clue": "Married", "format": "1-2", "answer": "W-ED"}]},
                         {"title": "Down", "clues": [
                             {"number": "1", "clue": "Dairy animal", "format": "3", "answer": "COW"},
                             {"number": "2", "clue": "Digit", "format": "3", "answer": "TED"}]}]}}
    puzzle, why = f.convert(data, datetime.date(2015, 5, 20))
    if why:
        return why
    puzzle["entries"][0]["clue"] = {**puzzle["entries"][0]["clue"], "text": held_clue}
    kept = f.CACHE, fetch_puzzle.puzzle_path
    tmp = Path(tempfile.mkdtemp())
    f.CACHE = tmp
    (tmp / "20150520-4688.json").write_text(json.dumps(data))
    (tmp / "held").write_text(json.dumps(puzzle))
    fetch_puzzle.puzzle_path = lambda series, number: tmp / "held"
    out = f.prints_held("times", 13414, "2015-05-20")
    f.CACHE, fetch_puzzle.puzzle_path = kept
    return str(out)


check("an old puzzle the feed prints again is one we hold", "True", reprinted("pet."))
check("another puzzle under a held number is not", "False", reprinted("Another clue"))

check("a missing Quick is dated from its nearest held neighbour",
      "2019-06-11", f.jumbo_dates(1371, {}, {1372: datetime.date(2019, 6, 12)}, f.QUICK)[0].isoformat())

check("a cache write is retried through a share drop",
      "written after 3 tries, waited [60, 60]", drop())

if fails:
    print(f"{len(fails)} check(s) failed")
    sys.exit(1)
print("all checks passed")
