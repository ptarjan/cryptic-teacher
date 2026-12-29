#!/usr/bin/env python3
# Does tools/gale_fetch.py lay pages out and plan its queue beside the
# downloads without asking the archive for more, or sooner, than when it did
# them in turn: the same gaps and window, one request at a time, errors
# counted in order, every page noted however the run ends? Do its planner,
# the rows kept over a reload, the log read by its end and a request for one
# page of an issue work? Are dates looked up beside the downloads, one at a
# time and once each?
#
#     python3 tests/test_gale_fetch_beside.py
#
# Gale, the desktop and the clock are stand-ins, as in test_gale_fetch.py.
import _path  # puts tools/ on sys.path
import atexit
import datetime
import json
import os
import random
import shutil
import tempfile
import threading
import time
import urllib.error
from pathlib import Path

import gale_docs
import gale_fetch as gf

tmp = Path(tempfile.mkdtemp())
atexit.register(shutil.rmtree, tmp, True)
D = datetime.date
PDF = b"%PDF-1.4 " + b"x" * gf.MIN_PDF
ROWS = [("TTDA", D(1982, 12, 1) + datetime.timedelta(days=i),
         {"doc": f"CS{400000000 + i}", "title": f"No {i}", "page": 20, "records": [f"R{i}"]}) for i in range(60)]
DOCS = " ".join(e["doc"] for _, _, e in ROWS)
count = [0]


def go(answer=lambda i: PDF, keep_page=lambda doc: None, beside=True, limit=None, rows=ROWS, **more):
    """run() with a layout thread: (result or exception, start times, documents asked for, noted, broken, log)."""
    count[0] += 1
    t = [1_000_000.0]
    starts, asked, said, inside = [], [], [], [0]

    def sleep(s):
        t[0] += s

    def fetch(url):
        assert not inside[0], "two requests to the archive at once"
        inside[0] = 1
        try:
            starts.append(t[0])
            asked.append(next(e["doc"] for _, _, e in rows if e["doc"] in url))
            t[0] += 2.0
            got = answer(len(starts) - 1)
            if isinstance(got, Exception):
                raise got
            return got
        finally:
            inside[0] = 0

    f, b = tmp / f"fetched{count[0]}.json", tmp / f"broken{count[0]}.json"
    lim = tmp / f"limits{count[0]}.json"
    lim.write_text("{}")
    kw = {"pacer": gf.Pacer(lambda: t[0], sleep, random.Random(3)), "fetch": fetch, "beside": beside,
          "store": lambda body, prod, day, doc, e: keep_page(doc), "got_of": lambda: {d.upper() for d in gf.load(f)},
          "plan_of": lambda g: [r for r in rows if r[2]["doc"] not in g], "log": said.append, "fetched": f,
          "text_of": lambda body: DOCS, "limits": lim, "tell": lambda text: None, "broken": b, **more}
    try:
        out = gf.run(limit, **kw)
    except (gf.Stop, gf.Reload) as ex:
        out = ex
    return out, starts, asked, list(gf.load(f)), gf.load(b).get("docs", []), said


def http(code):
    return urllib.error.HTTPError("u", code, "x", None, None)


# 1. The requests are those of a run in turn, at the same times; a slow layout holds the downloads after AHEAD pages.
turn = go(beside=False, limit=40)
side = go(limit=40)
assert side[:4] == turn[:4] and side[0][0] == 40, (side[0], turn[0])
gate, down = threading.Event(), []


def slow(doc):
    down.append(len(asked_now))
    gate.wait(20)


asked_now = []


def counted(i):
    asked_now.append(i)
    if i == gf.AHEAD - 1:
        threading.Timer(0.3, gate.set).start()
    return PDF


out, _, asked, noted, _, _ = go(counted, slow, limit=6)
assert out[0] == 6 and noted == asked and down[0] <= gf.AHEAD, (out, down)

# Until the first page is kept more may wait: the desktop is being given the new code meanwhile.
down, gate = [0], threading.Event()
out, _, asked, noted, _, _ = go(lambda i: (gate.set() if i == 7 else None, PDF)[1], lambda doc: gate.wait(20), limit=9, ahead_first=8)
assert out[0] == 9 and gate.is_set() and noted == asked, (out, noted)

# 2. Errors are counted in order: a document that always fails is parked after MAX_ERRORS tries running, the pages
#    before and after it kept; a page that cannot be kept is downloaded again, and three running stop the run.
bad = ROWS[4][2]["doc"]
tries = []


def broken_doc(i):
    tries.append(i)
    return http(500) if 4 <= i < 4 + gf.MAX_ERRORS else PDF


out, _, asked, noted, parked, _ = go(broken_doc, limit=10)
assert out[0] == 10 and asked[4:7] == [bad] * 3 and [p["doc"] for p in parked] == [bad] and bad not in noted, (asked, parked)
once = []


def refuse_once(doc):
    if doc == ROWS[2][2]["doc"] and not once:
        once.append(doc)
        raise OSError("disk away")


out, _, asked, noted, _, _ = go(keep_page=refuse_once, limit=6)
assert out[0] == 6 and asked.count(ROWS[2][2]["doc"]) == 2 and len(set(noted)) == 6, (out, asked)


def never(doc):
    raise OSError("disk away")


out = go(keep_page=never)
assert isinstance(out[0], gf.Stop) and "errors in a row" in str(out[0]) and out[3] == [], out[0]

# 3. A stop or a reload keeps and notes the pages already down.
out, _, asked, noted, _, _ = go(lambda i: b"<html>captcha</html>" if i == 5 else PDF, lambda doc: time.sleep(0.05))
assert isinstance(out, gf.Stop) and noted == asked[:5], (out, asked, noted)
turns = iter(range(100))
out, _, asked, noted, _, _ = go(keep_page=lambda doc: time.sleep(0.05), reload=lambda: next(turns) > 5)
assert isinstance(out, gf.Reload) and asked and noted == asked, (out, asked, noted)

# 4. A page with no grid: its neighbours are asked for by the downloading thread, paced, and the one with the grid kept.
real = gf.lattice_in, gf.lattice_only, gf.gale_docs.neighbour_entries, gf.gale_docs.Gale
gf.gale_docs.Gale = lambda wire=None: None
gf.gale_docs.neighbour_entries = lambda prod, day, e, gale: [{**e, "page": 19, "records": ["R19"], "how": "scan 19"}]
gridless = ROWS[1][2]["doc"]
bodies, kept = [], {}


def one_gridless(i):
    bodies.append(PDF + str(i).encode())
    return bodies[-1]


gf.lattice_in = lambda body: body != PDF + b"1"
gf.lattice_only = lambda body: True
out, starts, asked, noted, _, _ = go(one_gridless, limit=5, check_page=True,
                                    store=lambda body, prod, day, doc, e: kept.update({doc: e.get("how")}))
assert out[0] == 5 and asked.count(gridless) == 2 and kept[gridless] == "scan 19" and sorted(noted) == sorted(set(asked)), (asked, kept)
assert min(b - a for a, b in zip(starts, starts[1:])) >= gf.GAP[0], "a neighbour is paced too"

# A scan whose preview shows no grid is not downloaded.
SEEN = [{"page": 18 + k, "records": [f"S{k}"], "how": f"scan {18 + k}"} for k in range(4)]
gf.gale_docs.neighbour_entries = lambda prod, day, e, gale: [{**e, **x} for x in SEEN]
bodies, kept, glanced = [], {}, []
out, _, asked, noted, _, _ = go(one_gridless, limit=5, check_page=True,
                                glance=lambda prod, day, near: glanced.append(near["page"]) or near["page"] == 20,
                                store=lambda body, prod, day, doc, e: kept.update({doc: e.get("how")}))
assert asked.count(gridless) == 2 and kept[gridless] == "scan 20" and glanced == [18, 19, 20], (asked, kept, glanced)

# While its scans are checked the next rows are downloaded, and every scan is tried before the page is kept as it is;
# a run that reaches its limit ends the searches first.
SCANS = [{"page": 18 + k, "records": [f"S{k}"], "how": f"scan {18 + k}"} for k in range(4)]
gf.gale_docs.neighbour_entries = lambda prod, day, e, gale: [{**e, **x} for x in SCANS]
checked, hold = [], threading.Event()


def none_of_them(body):
    checked.append(body)
    assert hold.wait(20)
    return False


gf.lattice_in, gf.lattice_only = lambda body: body != PDF + b"0", none_of_them
bodies, kept = [], {}


def release(i):
    if i == 4:  # the scan's check is still held: the rows went on without it
        hold.set()
    return one_gridless(i)


first_row = ROWS[0][2]["doc"]
out, starts, asked, noted, _, _ = go(release, limit=8, check_page=True,
                                     store=lambda body, prod, day, doc, e: kept.update({doc: (body, e.get("how"))}))
assert out[0] == 8 and hold.is_set() and len(checked) == len(SCANS) and asked.count(first_row) == 1 + len(SCANS), (out, asked)
assert kept[first_row][0] == PDF + b"0" and kept[first_row][1].startswith("no lattice"), kept[first_row]
assert len(noted) == len(set(noted)) == 8 and min(b - a for a, b in zip(starts, starts[1:])) >= gf.GAP[0]

# Many pages with no grid: each search ends, every scan tried.
gf.lattice_in, gf.lattice_only = lambda body: False, lambda body: False
out, _, asked, noted, _, _ = go(limit=10, check_page=True)
assert out[0] == 10 and len(asked) == 10 * (1 + len(SCANS)) and sorted(noted) == sorted(set(asked)), (out, len(asked))
gf.lattice_in, gf.lattice_only, gf.gale_docs.neighbour_entries, gf.gale_docs.Gale = real

# Whether a game is on is asked in a thread of its own while pages come, and holds no page up.
real, game = gf.playing, []


def slow_game():
    game.append(threading.current_thread().name)
    time.sleep(3)


gf.playing = slow_game
began = time.time()
out, *_ = go(lambda i: time.sleep(0.1) or PDF, limit=30)
gf.playing = real
assert out[0] == 30 and set(game) == {"games"} and time.time() - began < 3 * 30, (game, out)

# 5. The planner: waits for a plan only with no row left; a row handed out since a plan began is not handed out again.
plans, release = [], threading.Event()
P = [("TGRH", D(1950, 1, 1) + datetime.timedelta(days=i), None) for i in range(200)]


def plan():
    plans.append(1)
    if len(plans) > 1:
        release.wait(20)
        return {"NEW"}, [("INDA", D(1995, 1, 1), None), *P[:170]]
    return {"OLD"}, P[:170]


asks = tmp / "asks.txt"
asks.write_text("a")
pl = gf.Planner(plan, nap=lambda s: time.sleep(0.01), asks=asks, key=("k",), path=tmp / "next.pickle")
seen = []
while len(seen) < gf.NEXT_PLAN + gf.BATCH:
    got, batch = pl()
    assert got == {"OLD"} and len(batch) == gf.BATCH
    seen += batch
pl.next.running() or time.sleep(1)
assert len(plans) == 2 and seen == P[:len(seen)], "the next plan is made while rows are left"
release.set()
pl.next.result(20)
got, batch = pl()
assert got == {"NEW"} and batch[0][0] == "INDA" and seen[-1] not in batch, batch
asks.write_text("a b")
os.utime(asks, ns=(1, 1))
pl()
assert pl.next, "a new request is planned for at once"
pl.next.result(20)
assert len(plans) == 3
left = pl.rows  # kept at each batch: the run may be killed with no chance to leave them
assert left and gf.restore(("k",), tmp / "next.pickle") == ({"NEW"}, left)
assert gf.restore(("k",), tmp / "next.pickle") is None, "taken once"
pl.save()
pl.leave()
assert gf.restore(("other",), tmp / "next.pickle") is None
first = gf.Planner(lambda: release.wait(20) and (set(), []), nap=time.sleep, left=({"NEW"}, left), asks=asks,
                   path=tmp / "none.pickle")
assert first() == ({"NEW"}, left[:gf.BATCH]), "a reloaded run starts on what was left"
first.leave()
assert not (tmp / "none.pickle").exists()


# A run that ends while planning ends the planning process, and does not plan again itself.
def reload_soon(s):
    time.sleep(0.05)
    if gf._PLANNING:
        raise gf.Reload("asked")


sleeper = gf.Planner(lambda: gf.plan_process(["sleep", "60"]), nap=reload_soon, asks=asks)
began = time.time()
try:
    sleeper()
    raise AssertionError("no reload")
except gf.Reload:
    sleeper.leave()
assert time.time() - began < 30

# A plan that runs out of time is dropped and made again, MAX_ERRORS times at most.
late = []


def slow_plan():
    late.append(1)
    if len(late) % 3:
        raise gf.subprocess.TimeoutExpired("plan", 1)
    return {"OK"}, P[:7]


again = gf.Planner(slow_plan, nap=lambda s: time.sleep(0.01), asks=asks, log=lambda text: None)
assert again() == ({"OK"}, P[:5]) and len(late) == 3
again.leave()
hopeless = gf.Planner(lambda: gf.plan_process(["sleep", "30"], timeout=0.1), nap=lambda s: time.sleep(0.01), asks=asks,
                      log=lambda text: None)
try:
    hopeless()
    raise AssertionError("planned for ever")
except gf.subprocess.TimeoutExpired:
    hopeless.leave()

# While rows are left, plans that run out of time do not end the run.
plenty = gf.Planner(hopeless.plan, nap=lambda s: time.sleep(0.01), left=({"NEW"}, P[:30]), asks=asks, log=lambda text: None)
for k in range(6):
    assert plenty() == ({"NEW"}, P[5 * k:5 * k + 5])
    time.sleep(0.3)
assert plenty.late >= gf.MAX_ERRORS
plenty.leave()

# 6. The window's count reads only what was added to the log, and all of it when the log was rewritten.
log = tmp / "log.json"
log.write_text(json.dumps({"A1": {"at": gf.iso(1000)}, "A2": {"at": gf.iso(3000)}}))
assert set(gf.noted_since(log, 2000)) == {"A2"}
gale_docs.keep("A3", {"at": gf.iso(4000)}, log)
whole, gf.gale_log.rows = gf.gale_log.rows, None
assert set(gf.noted_since(log, 2000)) == {"A2", "A3"} and set(gf.noted_since(log, 3500)) == {"A3"}
gf.gale_log.rows = whole
assert set(gf.noted_since(log, 500)) == {"A1", "A2", "A3"}, "an earlier start reads it all"
assert gale_docs.compact(log, 1) and not gale_docs.compact(log, 1)
gale_docs.keep("A4", {"at": gf.iso(5000)}, log)
assert set(gf.noted_since(log, 500)) == {"A1", "A2", "A3", "A4"}


# 7. A page asked for: the contents' own crossword first, when it is not the one held; then the page; never the held one.
class Gale:
    arts = [("OLD", "Weather", 3), ("OWN", "Crossword No. 1,234", 9), ("NEAR", "City News", 13)]

    def issues(self, prod, day):
        return [{}]

    def issue(self, prod, i):
        return {"pageDocuments": [{"pageNumber": str(p), "mediaRecordId": f"R{p}"} for p in range(1, 21)],
                "originalDocument": {}}


real_articles = gale_docs.articles
gale_docs.articles = lambda toc: [{"docId": d, "docTitle": t, "startingPage": p, "pageCount": 1} for d, t, p in Gale.arts]
day = D(1931, 5, 8)
held = {"TGRH/1931-05-08": {"doc": "OLD", "records": ["R3"]}}
e = gale_docs.lookup("TGRH", day, Gale(), kind="page-14", docs=held)
assert e["doc"] == "OWN" and [o["doc"] for o in e["others"]] == ["NEAR"] and e["others"][0]["records"] == ["R14"], e
held["TGRH/1931-05-08"] = {"doc": "OWN", "records": ["R9"]}
e = gale_docs.lookup("TGRH", day, Gale(), kind="page-14", docs=held)
assert (e["doc"], e["records"], e["held"]) == ("NEAR", ["R14"], [["R9"]]) and "others" not in e, e
assert not gale_docs.stale("TGRH", {**e, "matcher": gale_docs.matcher("TGRH", "page-14")})
# The Independent on Sunday's Beelzebub by name, where the date's own row holds the Prize Crossword's page.
Gale.arts = [("PZ", "The Prize Crossword", 3), ("SOL", "Beelzebub solutions", 5), ("BZ", "Beezebub Crossword No. 1160", 14)]
e = gale_docs.lookup("INDA", D(2012, 5, 27), Gale(), kind="beelzebub", docs={})
assert (e["doc"], e["records"], e["kind"]) == ("BZ", ["R14"], "beelzebub"), e
assert gale_docs.known_kind("beelzebub") and gale_docs.previewed("INDA", D(2012, 5, 27), "beelzebub")
# Untitled: the previews start at the page a neighbouring week's Beelzebub was on, never one a Prize row names.
beside = {"INDA/2015-09-13": {"doc": "A", "title": "Beelzebub Crossword", "page": 108},
          "INDA/2015-08-30": {"doc": "B", "title": "The Prize Crossword", "page": 40},
          "INDA/2015-09-06": {"doc": "C", "title": "The Prize Crossword", "page": 39}}
pages = gale_docs.preview_pages("INDA", D(2015, 9, 6), 150, beside, "beelzebub")
assert pages[:3] == [108, 107, 109] and 40 not in pages, pages
gale_docs.articles = real_articles
gf.REQUESTS = tmp / "requests.txt"
gf.REQUESTS.write_text("!TGRH/page-14/1931-05-08 TGRH/page-x/1931-05-08")
assert gf.requested_rows() == gf.urgent_rows() == [("TGRH", day, "page-14")]
assert gf.want("TGRH", day, {}, set(), kind="page-14") == [("TGRH", day, None, None, False, "page-14")]
# 8. The Mephisto export, unchanged, is marked current, so the next tick does not read the whole index again.
index, export = tmp / "docs.json", tmp / "mephisto.json"
index.write_text(json.dumps({"STHA/mephisto/1961-01-01": {"kind": "mephisto", "doc": "M1"}}))
assert gale_docs.export_mephisto(cache=index, out=export)
os.utime(export, (1, 1))
assert not gale_docs.export_mephisto(cache=index, out=export) and export.stat().st_mtime > 1

# 9. Dates are looked up in turn beside the downloads: one lookup at a time, once each, a slow one keeping no known page
#    waiting; one that gets a 5xx is asked again after the wait.
MISSES = {ROWS[i][1] for i in range(0, 30, 3)}
ENTRIES = {d: e for _, d, e in ROWS}


def beside_lookups(outage=()):
    """(run's result, the dates looked up, documents noted, the most lookups at once)."""
    looked, answered, now, most, failing = [], {}, [0], [0], list(outage)

    def lookup(prod, day, *ask):
        now[0] += 1
        most[0] = max(most[0], now[0])
        try:
            looked.append(day)
            time.sleep(0.02)
            if (prod, day) == gf.CONTROL:
                raise http(503)
            if day in failing:
                failing.remove(day)
                raise http(503)
            answered[day] = {"why": "none"} if day in MISSES else ENTRIES[day]
            return answered[day]
        finally:
            now[0] -= 1

    def plan_of(got):
        return [(p, d, e if i >= 28 else answered.get(d)) for i, (p, d, e) in enumerate(ROWS[:30])
                if "why" not in answered.get(d, {}) and e["doc"] not in got]

    out, _, _, noted, _, _ = go(limit=20, plan_of=plan_of, lookup_of=lookup, keep=lambda *a: None)
    return out, looked, noted, most[0]


wanted = {e["doc"] for _, d, e in ROWS[:30] if d not in MISSES}
out, looked, noted, most = beside_lookups()
assert out[0] == 20 and set(noted) == wanted and most == 1 and len(looked) == len(set(looked)), (out, looked, noted, most)
hurt = ROWS[4][1]
out, looked, noted, most = beside_lookups([hurt])
assert out[0] == 20 and set(noted) == wanted and most == 1 and looked.count(hurt) == 2, (out, looked, noted, most)
held = threading.Event()
rows9 = [(p, d, None if i == 0 else e) for i, (p, d, e) in enumerate(ROWS[:4])]
out, _, asked, _, _, _ = go(lambda i: (held.set() if i == 2 else None, PDF)[1], limit=4, plan_of=lambda g: rows9,
                            lookup_of=lambda p, d, *a: held.wait(20) and ENTRIES[d])
assert out[0] == 4 and asked[-1] == ROWS[0][2]["doc"], (out, asked)
print("ok")
