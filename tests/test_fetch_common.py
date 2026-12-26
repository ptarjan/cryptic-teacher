#!/usr/bin/env python3
# Does each daily fetcher still take the same commands, print the same lines and
# exit with the same codes through tools/fetch_common.py?
#
#     python3 tests/test_fetch_common.py
#
# Each fetcher is driven through its own main() on saved pages: no network, no
# corpus. A "disk" is a temporary folder, and the write is the bare JSON.
import contextlib
import io
import json
import os
import sys
import tempfile
import urllib.error
from datetime import date
from pathlib import Path
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import _path  # puts tools/ on sys.path
import fetch_common
import fetch_globeandmail as fg
import fetch_independent as fi
import fetch_ipaper as ip
import fetch_metro as mt
import fetch_observer as obs
import fetch_privateeye as pe
import fetch_puzzle
import puzzle_integrity
import series as series_meta

failures = []


def check(what, got, want):
    if got != want:
        failures.append(f"{what}: got {got!r}, want {want!r}")


written = []


def write(path, puzzle, generator=None):
    written.append((puzzle["id"], generator))
    path.write_text(json.dumps(puzzle), encoding="utf-8")
    return path


fetch_puzzle.write_puzzle_file = write
fetch_common.time.sleep = lambda seconds: None


def run(module, *argv):
    """(exit code, printed lines) of one command."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = module.main(list(argv))
    return code, out.getvalue().splitlines()


def refused(module, *argv):
    try:
        run(module, *argv)
    except SystemExit as err:
        return str(err)
    return None


def gone(url):
    return urllib.error.HTTPError(url, 404, "Not Found", None, None)


# ---------- the Observer ----------

disk = Path(tempfile.mkdtemp())
reindexed = []
UUID = "00000000-0000-0000-0000-000000000001"
API = f"{obs.API_BASE}/api/mobile/v1"
DATA = {"meta": {"number": 4200},
        "grid": [[{"Blank": "", "Number": "1" if x == 0 else ""} for x in range(5)]],
        "copy": {"words": [{"id": 1, "x": "1-5", "y": "1"}],
                 "clues": [{"title": "Across", "clues": [
                     {"word": 1, "number": 1, "length": 5, "clue": "Work out this one", "format": "5"}]}],
                 "settings": {}}}
PAGES = {
    obs.TOPICS_URL: '<a href="/puzzles/everyman/article/everyman-no-4200">',
    obs.ARTICLE_URL.format(num=4200): rf'\"type\":\"puzzle\",\"uuid\":\"{UUID}\"',
    f"{API}/puzzle-data/{UUID}/": json.dumps(
        {"number": 4200, "date": f"{date.today().isoformat()}T12:00:00Z",
         "files": {"data.json": "/data.json"}}),
}


def observer_page(url):
    if url == f"{API}/data.json":
        return json.dumps(DATA)
    if url in PAGES:
        return PAGES[url]
    raise gone(url)


obs.http_get = observer_page
obs.puzzle_path = lambda series, num: disk / f"{series}-{num}.json"
obs.puzzle_files = lambda *series: sorted(disk.glob("*.json"))
obs.read_puzzle_view = fetch_puzzle.read_puzzle_file
obs.reindex_changed = lambda: reindexed.append(1)
obs.write_puzzle_file = write
held = disk / "everyman-4200.json"

check("observer --latest, new", run(obs, "--latest"), (0, ["fetched everyman-4200", "everyman-4200"]))
check("observer generator", written[-1], ("everyman-4200", "tools/fetch_observer.py"))
check("observer --latest, held", run(obs, "--latest"), (3, ["up-to-date 4200"]))
check("observer --latest reindexes nothing", len(reindexed), 0)
puzzle = json.loads(held.read_text())
puzzle["entries"][0]["annotation"] = {"note": "ours"}
held.write_text(json.dumps(puzzle))
check("observer --number, held", run(obs, "--number", "4200"), (0, ["refreshed everyman-4200"]))
check("observer keeps our annotation", json.loads(held.read_text())["entries"][0].get("annotation"),
      {"note": "ours"})
check("observer --number reindexes", len(reindexed), 1)
check("observer --backfill", run(obs, "--backfill", "2"),
      (0, ["skip 4199: HTTP 404", "backfill done: 0 fetched, 1 already present, 1 unavailable"]))
check("observer --extend", run(obs, "--extend", "2"),
      (0, ["skip 4199: HTTP 404", "skip 4198: HTTP 404",
           "extend done: 0 fetched, 0 already present, 2 unavailable"]))
check("observer --refresh-unsolved, withheld", run(obs, "--refresh-unsolved"),
      (0, ["4200: still within its competition window — solutions still withheld",
           "refresh-unsolved: 0/1 puzzle(s) gained solutions"]))
DATA["copy"]["settings"]["solution"] = "SOLVE"
check("observer --refresh-unsolved, published", run(obs, "--refresh-unsolved"),
      (0, ["solutions now published for 4200", "refresh-unsolved: 1/1 puzzle(s) gained solutions"]))
check("observer filled the answer", json.loads(held.read_text())["entries"][0]["solution"], "SOLVE")
check("observer --help", run(obs, "--help")[0], 0)
check("observer no arguments", run(obs), run(obs, "-h"))
check("observer unknown", refused(obs, "--bogus"), "Don't understand argument: --bogus")
check("observer --number alone", refused(obs, "--number"),
      "--number needs a puzzle number, e.g. --number 4097")

# ---------- Private Eye ----------

eye = Path(tempfile.mkdtemp())
EYE_OUT = ("--out", str(eye))
head = bytearray(0x34)
head[2:14], head[0x2C], head[0x2D], head[0x2E] = b"ACROSS&DOWN\0", 3, 1, 1
PUZ = bytes(head) + b"DDD---" + b"Eye 9/8\0Cyclops\0\0Pet (3)\0\0"


def eye_page(url):
    if url == pe.INDEX_URL:
        return b'<a href="/pictures/crossword/download/9.puz">'
    if url == pe.PUZ_URL.format(num=9):
        return PUZ
    raise gone(url)


pe.http_bytes = eye_page
pe.cover_date = lambda num, title: None
pe.fetch_fifteensquared_post = lambda num: None
NO_POST = "  no fifteensquared post found for Cyclops 9 (not blogged yet) — solution: null"

check("eye --latest, new", run(pe, "--latest", *EYE_OUT), (0, [NO_POST, "fetched cyclops-9"]))
check("eye generator", written[-1], ("cyclops-9", "tools/fetch_privateeye.py"))
check("eye --latest, held", run(pe, "--latest", *EYE_OUT), (3, ["up-to-date cyclops-9"]))
check("eye number, held", run(pe, "9", *EYE_OUT), (0, ["done: 0 fetched, 1 already present, 0 unavailable"]))
check("eye --extend", run(pe, "--extend", "1", *EYE_OUT),
      (0, ["skip 8: HTTP 404", "done: 0 fetched, 0 already present, 1 unavailable"]))
held_eye = eye / "cyclops-9.json"
puzzle = json.loads(held_eye.read_text())
puzzle["date"] = date.today().isoformat()
held_eye.write_text(json.dumps(puzzle))
pe.puzzle_files = lambda *series: [held_eye]
pe.read_puzzle_view = fetch_puzzle.read_puzzle_file
pe.puzzle_path = lambda series, num: eye / f"{series}-{num}.json"
check("eye --refresh-unsolved", run(pe, "--refresh-unsolved", *EYE_OUT),
      (0, [NO_POST, "9: solutions still withheld",
           "refresh-unsolved: 0/1 puzzle(s) gained solutions"]))

# ---------- the Independent ----------

indy = Path(tempfile.mkdtemp())
TODAY, YESTERDAY, BEFORE = fi.days_back(3)
CELLS = "".join(f'<cell x="{i + 1}" y="1" solution="{c}"></cell>' for i, c in enumerate("SOLVE"))


def feed_day(number):
    return ('<?xml version="1.0" encoding="UTF-8"?>'
            '<crossword-compiler xmlns="http://crossword.info/xml/crossword-compiler">'
            '<rectangular-puzzle xmlns="http://crossword.info/xml/rectangular-puzzle">'
            f'<metadata><title>No. {number:,} by Phi</title></metadata>'
            f'<crossword><grid width="5" height="1">{CELLS}</grid>'
            '<word id="1" x="1-5" y="1"></word>'
            '<clues ordering="normal"><title>Across</title>'
            '<clue word="1" number="1" format="5">Work out this one</clue>'
            '</clues></crossword></rectangular-puzzle></crossword-compiler>').encode("utf-8")


DAYS = {YESTERDAY: feed_day(12000)}


def indy_page(url):
    for ymd, body in DAYS.items():
        if url == fi.FEED.format(ymd=ymd):
            return body
    raise gone(url)


series = fi.series_for(YESTERDAY)
pid = f"{series}-12000"
indy_reindexed = []
RERUNS, fi.RERUNS_FROM = fi.RERUNS_FROM, "999999"
fi.http_get = indy_page
fi.puzzle_path = lambda name, num: indy / f"{name}-{num}.json"
fi.newest_held = lambda name: None
fi.reindex_changed = lambda: indy_reindexed.append(1)

check("indy --latest, new", run(fi, "--latest"), (0, [f"fetched {pid} ({YESTERDAY})", pid]))
check("indy generator", written[-1], (pid, "tools/fetch_independent.py"))
check("indy --latest, held", run(fi, "--latest"), (3, [f"up-to-date {pid}"]))
check("indy --latest reindexes nothing", len(indy_reindexed), 0)
check("indy one date", run(fi, YESTERDAY), (0, [f"refreshed {pid} ({YESTERDAY})"]))
check("indy one date reindexes", len(indy_reindexed), 1)
check("indy --check", run(fi, "--check"), (0, ["feed ok: No 12,000 by Phi, 1 entries"]))
check("indy --backfill", run(fi, "--backfill", "3"),
      (0, [f"skip {TODAY}: HTTP 404", f"skip {BEFORE}: HTTP 404",
           "backfill done: 0 fetched, 1 skipped, 2 unavailable"]))
DAYS[BEFORE] = feed_day(11999)
other = f"{fi.series_for(BEFORE)}-11999"


def refuse(path, puzzle, generator=None):
    raise puzzle_integrity.RefusedWrite("requested a-1 but the page served the clues of b-2", [])


fetch_puzzle.write_puzzle_file = refuse
check("indy refused day", run(fi, "--backfill", "3"),
      (0, [f"skip {TODAY}: HTTP 404", f"skip {BEFORE}: source served b-2's clues for a-1; skipping, will retry",
           "backfill done: 0 fetched, 1 skipped, 2 unavailable"]))
fetch_puzzle.write_puzzle_file = write
fi.RERUNS_FROM = "000000"
check("indy rerun day", run(fi, "--backfill", "3"),
      (0, [f"skip {TODAY}: HTTP 404", f"skip {BEFORE}: rerun {other} (feed replays old puzzles)",
           "backfill done: 0 fetched, 2 skipped, 1 unavailable"]))
fi.RERUNS_FROM = "999999"
check("indy new day", run(fi, "--backfill", "3"),
      (0, [f"skip {TODAY}: HTTP 404", f"fetched {other} ({BEFORE})",
           "backfill done: 1 fetched, 1 skipped, 1 unavailable"]))
fi.RERUNS_FROM = RERUNS
oldest = indy / "independent-1.json"
oldest.write_text(json.dumps({"id": "independent-1", "date": "2020-01-08"}))
fi.puzzle_files = lambda *names: [oldest]
check("indy --extend", run(fi, "--extend", "2"),
      (0, ["skip 200107: HTTP 404", "skip 200106: HTTP 404",
           "backfill done: 0 fetched, 0 skipped, 2 unavailable"]))
check("indy --extend-sundays", run(fi, "--extend-sundays", "1"),
      (0, ["skip 200105: HTTP 404", "backfill done: 0 fetched, 0 skipped, 1 unavailable"]))
check("indy bad date", refused(fi, "tomorrow"), "Expected a YYMMDD date, got: tomorrow")

# ---------- the Globe and Mail ----------

globe = Path(tempfile.mkdtemp())
OUT = ("--out", str(globe))


def amuse(title):
    return {"title": title, "author": "Hurley", "box": [], "placedWords": [], "w": 13, "h": 13}


ANSWERS = {"20261223": amuse("No 3451"), "20261219": amuse(fg.WEEKENDER_TITLE)}


def raw(puzzle_id):
    ymd = puzzle_id.rsplit("_", 1)[1]
    if ymd == "20261221":
        raise ValueError("page shape changed?")
    if ymd in ANSWERS:
        return ANSWERS[ymd]
    raise gone(puzzle_id)


fg.fetch_raw_json = raw
fg.list_available_dates = lambda: ["20261223", "20261219"]
fg.reindex_changed = lambda: failures.append("globe: reindexed for an --out write")
weekender = ("The Weekender Cryptic — the Globe's own unnumbered Saturday puzzle, expected every "
             "Saturday, not part of this numbered series")

check("globe --list", run(fg, "--list"), (0, ["20261223", "20261219"]))
check("globe range", run(fg, "2026-12-19", "2026-12-23", *OUT),
      (0, ["skip 20261222: HTTP 404", "skip 20261221: ValueError: page shape changed?",
           "skip 20261220: HTTP 404", f"skip 20261219: {weekender}",
           "done: 1 fetched, 4 unavailable/failed"]))
check("globe wrote the print", json.loads((globe / "globeandmail-3451.json").read_text())["date"],
      "2026-12-23")
fg.recorded = lambda: {3451: date(2026, 12, 23)}
check("globe --latest, held", run(fg, "--latest"), (3, ["up-to-date globeandmail-3451"]))
fg.recorded = lambda: {}
real_fetch_date, fg.fetch_date = fg.fetch_date, lambda ymd, out_dir, dry_run=False: fg.convert(raw(f"x_{ymd}"), ymd)
check("globe --latest, new", run(fg, "--latest"), (0, ["globeandmail-3451"]))
fg.fetch_date = real_fetch_date
fg.list_available_dates = lambda: ["20261219"]
with contextlib.redirect_stderr(io.StringIO()) as err:
    check("globe --latest, a Saturday", run(fg, "--latest"), (3, []))
check("globe says why", err.getvalue(), f"fetch_globeandmail.py: 20261219: {weekender}\n")
fg.oldest_held = lambda: date(2025, 11, 18)
check("globe --extend", run(fg, "--extend", *OUT),
      (0, ["skip 20251117: HTTP 404", "skip 20251116: HTTP 404",
           "done: 0 fetched, 2 unavailable/failed"]))
fg.oldest_held = lambda: fg.GLOBEANDMAIL_FLOOR_DATE
check("globe --extend at the floor", run(fg, "--extend", "3", *OUT)[1][0][:40],
      "already at the archive floor (2025-11-16")
check("globe --help", run(fg, "--help")[0], 0)
check("globe bad date", refused(fg, "soon"), "Expected a YYYY-MM-DD date, got: soon")

# ---------- the i Paper ----------

ipaper = Path(tempfile.mkdtemp())
BUNDLE = json.load(open("tests/fixtures/ipaper-2026-11-28.json", encoding="utf-8"))
ip.uk_today = lambda: date(2026, 11, 28)
ip.fetch_bundle = lambda day: BUNDLE
ip.fetch_posts = lambda since: []
ip.puzzle_files = lambda name: sorted(ipaper.glob("*.json"))
ip.puzzle_path = lambda name, num: ipaper / f"{name}-{num}.json"
ip.write_puzzle_file = write
FILED = "ipaper-4934 (2026-11-28, setter "

check("ipaper --latest, new", run(ip, "--latest"), (0, [f"fetched {FILED}not yet named)", "ipaper-4934"]))
check("ipaper generator", written[-1], ("ipaper-4934", "tools/fetch_ipaper.py"))
check("ipaper --latest, held", run(ip, "--latest"), (3, ["up-to-date ipaper"]))
held_ipaper = ipaper / "ipaper-4934.json"
puzzle = json.loads(held_ipaper.read_text())
puzzle["entries"][0]["annotation"] = {"note": "ours"}
held_ipaper.write_text(json.dumps(puzzle))
body = "".join(f"<b>{e['answer']}</b> " for e in ip.game(BUNDLE)["hor"] + ip.game(BUNDLE)["ver"])
ip.fetch_posts = lambda since: [{"title": {"rendered": "The i Paper Cryptic Crossword 4934 by eimi"},
                                 "content": {"rendered": body}, "link": "https://example/"}]
check("ipaper --latest, setter named", run(ip, "--latest"), (0, [f"refreshed {FILED}eimi)", "ipaper-4934"]))
check("ipaper keeps our annotation", json.loads(held_ipaper.read_text())["entries"][0].get("annotation"),
      {"note": "ours"})
check("ipaper one date", run(ip, "2026-11-28"), (0, ["nothing to file for 2026-11-28"]))
check("ipaper --check", run(ip, "--check"), (0, ["feed ok: 2026-11-28, 28 clues"]))
check("ipaper --help", run(ip, "--help")[0], 0)


def bundle_but_the_first_day(day):
    if day == date(2026, 11, 28):
        raise ValueError("boom")
    return BUNDLE


ipaper = Path(tempfile.mkdtemp())
ip.uk_today = lambda: date(2026, 11, 30)
ip.fetch_bundle = bundle_but_the_first_day
ip.fetch_posts = lambda since: []
check("ipaper --latest, one bad day", run(ip, "--latest"),
      (1, ["FAILED 2026-11-28: ValueError: boom", "fetched ipaper-4935 (2026-11-30, setter not yet named)",
           "ipaper-4935", "could not file: 2026-11-28"]))

# ---------- Metro ----------

metro = Path(tempfile.mkdtemp())
STARTING = {"rdate": "17 Sep 2026", "pml_id": 1,
            "game_data": {"rows": 1, "cols": 5, "items": [
                {"num": 1, "start": 1, "dir": 0, "answer": "SOLVE", "clue": "Work out this one (5)"}]}}
mt.http_get = lambda url: f"starting_puzzle: {json.dumps(STARTING)}"
mt.puzzle_path = lambda name, num: metro / f"{name}-{num}.json"
mt.write_puzzle_file = write
pid = f"metro-{series_meta.day_count_number('metro', date(2026, 9, 17))}"

check("metro --latest, new", run(mt, "--latest"), (0, [pid]))
check("metro generator", written[-1], (pid, "tools/fetch_metro.py"))
check("metro --latest, held", run(mt, "--latest"), (3, [f"up-to-date {pid}"]))
check("metro bare, held", run(mt), (3, [f"up-to-date {pid}"]))
held_metro = metro / f"{pid}.json"
puzzle = json.loads(held_metro.read_text())
puzzle["entries"][0]["annotation"] = {"note": "ours"}
held_metro.write_text(json.dumps(puzzle))
check("metro --force", run(mt, "--force"), (0, [f"fetched {pid}"]))
check("metro --force keeps our annotation",
      json.loads(held_metro.read_text())["entries"][0].get("annotation"), {"note": "ours"})

if failures:
    print("\n".join(failures))
    sys.exit(1)
print("ok")
