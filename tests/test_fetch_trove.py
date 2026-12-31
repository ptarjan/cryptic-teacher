#!/usr/bin/env python3
# Does tools/fetch_trove.py retry a timed-out or 5xx request within the
# article's time, give up on one article with a line naming it, carry on, and
# stop when every article fails? Does it stop at Trove's bot check: one
# request, nothing computed or sent after it, fetching parked? Offline: the
# opener is stubbed.
#
#     python3 tests/test_fetch_trove.py
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import urllib.error
from pathlib import Path

TOOLS = str(Path(__file__).resolve().parent.parent / "tools")
sys.path.insert(0, TOOLS)
import fetch_trove as ft
ft.BACKOFF = 0
import tempfile
from _check import plain as check, fails
tv = ft.Trove(tempfile.mkdtemp(), 0, 600)
calls = []
def script(*steps):
    it = iter(steps); calls.clear()
    def op(url, headers):
        calls.append(url); s = next(it)
        if isinstance(s, Exception): raise s
        return s
    tv._open = op

script(socket.timeout("timed out"), (500, b"x"), (200, b"fine"))
check("timeout then 500 then ok", tv.get("/a")[1] == b"fine" and len(calls) == 3)
script(*[(500, b"boom")] * 4)
try: tv.get("/tile/9"); msg = ""
except ft.Transient as e: msg = str(e)
check("persistent 500 raises Transient naming url and status", "HTTP 500" in msg and "/tile/9" in msg)
import http.cookiejar
def cookie(name):
    return http.cookiejar.Cookie(0, name, "x", None, False, "trove.nla.gov.au", False, False,
                                 "/", True, False, None, False, None, None, {})
tv.jar.set_cookie(cookie("app_affinity")); tv.jar.set_cookie(cookie("JSESSIONID"))
script((503, b"down"), (200, b"fine"))
tv.get("/c")
check("a 5xx drops only the backend-affinity cookie",
      [c.name for c in tv.jar] == ["JSESSIONID"])
script(urllib.error.URLError("timed out"), (403, b"no"))
try: tv.get("/b"); msg = ""
except ft.Transient: msg = "transient"
except RuntimeError as e: msg = str(e)
check("4xx is not retried and stays loud", "HTTP 403" in msg and len(calls) == 2)
# Trove's bot check is a refusal: nothing else is sent, the reason is recorded once.
import contextlib, io
CHECK = (Path(__file__).resolve().parent / "fixtures" / "trove-anubis-challenge.html").read_bytes()
sent = []
class Reply:
    status = 200
    def read(self): return CHECK
class Opener:
    def open(self, request, timeout=None):
        sent.append(request.full_url)
        if len(sent) > 1 or not request.full_url.endswith("/newspaper/article/7"):
            raise AssertionError(f"request after the check: {request.full_url}")
        return Reply()
real_opener, ft.urllib.request.build_opener = ft.urllib.request.build_opener, lambda *a: Opener()
ref = tempfile.mkdtemp()
with open(os.path.join(ref, "jar.txt"), "w") as f:
    f.write("# Netscape HTTP Cookie File\ntrove.nla.gov.au\tFALSE\t/\tFALSE\t0\told-pass\tx\n")
tv2 = ft.Trove(ref, 0, 600)
check("the saved jar's cookies are not loaded", list(tv2.jar) == [])
def refused(fn):
    try: fn()
    except ft.Refused as e: return str(e)
    return ""
why = refused(lambda: tv2.fetch_article(7))
check("the bot check raises Refused after one request", "not a bot" in why and len(sent) == 1)
check("the reason is recorded", ft.refusal(ref) == why)
check("no second request from this or a new fetcher",
      refused(lambda: tv2.get("/again")) == why and refused(lambda: ft.Trove(ref, 0, 600).fetch_article(8)) == why
      and len(sent) == 1)
check("a parked queue plans no unit and ends one quietly",
      ft.plan(ref, ref) == [] and ft.fetch_unit({"article": "8", "rel": "article/8"}, ref, ref, 0) == "current"
      and ft.fetch_unit({"zones": "8", "rel": "zones/8"}, ref, ref, 0) == "current" and len(sent) == 1)
done = []
def parked_or_cached(aid):
    if aid == "8":
        tv2.fetch_article(aid)
    done.append(aid)
with contextlib.redirect_stdout(io.StringIO()) as buf:
    nfail, stopped = ft.each_article(tv2, ["8", "9"], parked_or_cached, "article")
check("parked articles are no failure and the cached ones still run",
      (nfail, stopped, done) == (0, False, ["9"]) and "parked, 1 article(s)" in buf.getvalue() and len(sent) == 1)
ft.urllib.request.build_opener = real_opener
# `zones` fetches clue columns only for articles the ledger leaves pending
# without them, at most N a run, and one failure stops nothing.
import io, json, pathlib, contextlib
d = pathlib.Path(tempfile.mkdtemp()); out, zones = d / 'trove', d / 'trove-clues'
for aid in ('1', '2', '3', '4', '5'):
    (out / aid).mkdir(parents=True); (out / aid / 'meta.json').write_text('{}')
(zones / '3').mkdir(parents=True); (zones / '3' / 'zone0.png').write_bytes(b'')
rows = [{'article': '1', 'pending': 'no grid'}, {'article': '2', 'id': 'canberra-1'},
        {'article': '3', 'pending': 'no grid'}, {'article': '4', 'pending': 'no grid'},
        {'article': '5', 'pending': 'no grid'}, {'article': '6', 'pending': 'no grid'}]
(out / 'filed.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))
seen = []
def fake(tv_, out_, zones_, aid):
    seen.append(aid)
    if aid == '1':
        raise OSError('HTTP 503')
real_fetch_zones, ft.fetch_zones = ft.fetch_zones, fake
# Article 4 lists one clue zone and holds it: complete, so not pending.
(out / '4' / 'meta.json').write_text(json.dumps({'zones': [{'x': 0}]}))
(zones / '4').mkdir(parents=True); (zones / '4' / 'zone0.png').write_bytes(b'')
# Article 5 lists three clue zones (and a grid), has one cached: partial, so
# pending; article 3 (no zones listed) keeps its one image and is complete.
(out / '5' / 'meta.json').write_text(json.dumps({'zones': [{'x': 0}, {'x': 1}, {'x': 2}], 'grid': {'x': 1}}))
(zones / '5').mkdir(parents=True); (zones / '5' / 'zone0.png').write_bytes(b'')
want = ft.pending_zones(str(out), str(zones))
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    nfail, stopped = ft.fetch_all_zones(tv, str(out), str(zones), want, 2)
check("zones: only pending articles without zones, capped, past a failure",
      want == ['1', '5'] and (nfail, stopped) == (1, False) and seen == ['1', '5']
      and '503' in buf.getvalue())
# A partial article's fetch downloads only the zones it lacks, and keeps the one it holds.
ft.fetch_zones = real_fetch_zones
cut = []
class Img:
    def save(self, f, format): f.write(b'png')
tv.crop = lambda page, z, pad: (cut.append(z['x']) or Img(), None)
(out / '5' / 'meta.json').write_text(json.dumps({'zones': [{'page': 1, 'x': 0}, {'page': 1, 'x': 1}, {'page': 1, 'x': 2}],
                                                 'grid': {'page': 1, 'x': 1}}))
ft.fetch_zones(tv, str(out), str(zones), '5')
check("zones: a partial article fetches only its missing zone and is then complete",
      cut == [2] and sorted(os.listdir(zones / '5')) == ['zone0.png', 'zone2.png']
      and ft.zones_complete(str(out), str(zones), '5') and ft.pending_zones(str(out), str(zones)) == ['1'])
# Past its ITEM_SECONDS an article's failed request is not retried.
tv.deadline = 0
script(*[(500, b"boom")] * 4)
try: tv.get("/late"); msg = ""
except ft.Transient as e: msg = str(e)
check("no retry past the article's deadline", "after 1 tries" in msg and len(calls) == 1)
# Articles failing back to back stop the run instead of failing through it.
def down(aid):
    raise ft.Transient("HTTP 503")
with contextlib.redirect_stdout(io.StringIO()) as buf:
    nfail, stopped = ft.each_article(tv, [str(i) for i in range(50)], down, "article")
check("FAILURES_IN_A_ROW failures stop the run",
      (nfail, stopped) == (ft.FAILURES_IN_A_ROW, True) and "Trove looks down" in buf.getvalue())
# `fetch` with no ids reads every cached listing, skips cached articles before
# any request, and --seconds starts none past its end.
tout = pathlib.Path(tempfile.mkdtemp())
(tout / "index").mkdir()
(tout / "index" / "1980.jsonl").write_text('{"id": "7"}\n{"id": "8"}\n')
(tout / "index" / "1981.jsonl").write_text('{"id": "9"}\n{"id": "8"}\n')
(tout / "7").mkdir(); (tout / "7" / "meta.json").write_text("{}")
def trove(*args):
    r = subprocess.run([sys.executable, str(pathlib.Path(TOOLS) / "fetch_trove.py"), *args, "--out", str(tout)],
                       capture_output=True, text=True, timeout=60)
    return r.returncode, r.stdout + r.stderr
rc, log = trove("fetch", "--seconds", "1e-9")
check("fetch: every listing, cached skipped, --seconds leaves the rest",
      rc == 0 and "2 article(s) to fetch" in log and "2 article(s) left for the next run" in log
      and "0 requests" in log)
for a in ("8", "9"):
    (tout / a).mkdir(); (tout / a / "meta.json").write_text("{}")
rc, log = trove("fetch")
check("fetch: nothing new costs no request", rc == 0 and "0 article(s) to fetch" in log and "0 requests" in log)
# A cryptic's solution is in the next day's article of its own series, never the Quick's or the other cryptic's.
import datetime, trove_pairs as tp
day1 = {"1": "English cryptic 747C By CUSTOS ACROSS", "2": "Australian cryptic 33 ACROSS", "3": "QUICK CROSSWORD",
        "4": "Crossword solution"}
hits = lambda d: sorted(day1.items()) if d == datetime.date(1989, 2, 1) else []
got = lambda own: [a for a, _, _ in tp.candidates(hits, own, datetime.date(1989, 1, 31))]
check("pairing: each series takes its own next-day article",
      got(tp.series_key("English cryptic 746C By HENDRA")) == ["1", "4"]
      and got(tp.series_key("Australian cryptic 32")) == ["2", "4"] and got("quick") == ["3"]
      and got(tp.series_key("CRYPTIC CROSSWORD ACROSS")) == ["4"] and got(None) == ["1", "2", "4"]
      and tp.candidates(hits, "english cryptic", datetime.date(1989, 2, 5)) == [])
# A solution grid of the other size than the puzzle's is refused (the Quick's 13x13 against a 15x15 cryptic).
from PIL import Image, ImageDraw
def lit_grid(n, pitch=30):
    im = Image.new("L", (n * pitch + 20,) * 2, 255)
    dr = ImageDraw.Draw(im)
    for r in range(n):
        for c in range(n):
            x, y = 10 + c * pitch, 10 + r * pitch
            if r % 2 and c % 2:
                dr.rectangle([x, y, x + pitch, y + pitch], fill=0)
            else:
                dr.text((x + 9, y + 7), "AB"[(r + c) % 2], fill=0)
    for k in range(n + 1):
        dr.line([10 + k * pitch, 10, 10 + k * pitch, 10 + n * pitch], fill=0, width=2)
        dr.line([10, 10 + k * pitch, 10 + n * pitch, 10 + k * pitch], fill=0, width=2)
    return im
g13, g15 = lit_grid(13), lit_grid(15)
check("size: a 13x13 is refused for a 15x15 puzzle and a 15x15 for a 13x13, each kept for its own",
      ft.wrong_size(g13, 15) and ft.wrong_size(g15, 13) and not ft.wrong_size(g13, 13) and not ft.wrong_size(g15, 15)
      and not ft.looks_like_grid(g13, 15))
check("size: a puzzle of unknown size refuses nothing", not ft.wrong_size(Image.new("L", (300, 300), 255), 15))

# The grid is the zone with a grid in it, not the squarest one: 850601's zones, whose Across 1-15 column is 465x469.
def text_column(w, h):
    im = Image.new("L", (w, h), 255)
    dr = ImageDraw.Draw(im)
    dr.rectangle([0, 0, 8, h], fill=0)  # the column rule beside it
    for y in range(20, h - 20, 34):
        for x in range(30, w - 30, 19):
            dr.text((x, y), "Ab", fill=0)
    return im
zs = [{"page": 1, "x": x, "y": y, "w": w, "h": h} for x, y, w, h in (
    (2052, 4644, 897, 77), (2052, 4723, 465, 53), (2052, 4773, 465, 469), (2519, 4723, 440, 1389), (2956, 5378, 464, 737))]
def pick(zones, pictures):
    return ft.grid_zone(zones, lambda z: (pictures.get(z["x"], text_column(z["w"], z["h"])), 7))[0]
check("grid zone: a near-square column of clues is no grid, so no zone is and all stay clues", pick(zs, {}) is None)
real = {"page": 1, "x": 9, "y": 9, "w": 320, "h": 320}
check("grid zone: the smaller zone that holds a ruled grid beats the larger column of clues",
      pick(zs + [real], {9: lit_grid(15, 20)}) == real)
check("grid zone: a ruled grid counts, a blank box does not",
      ft.is_grid(lit_grid(15)) and not ft.is_grid(Image.new("L", (460, 460), 255)))
frameless = Image.new("L", (460, 460), 255)
for r in range(1, 15, 2):
    for c in range(1, 15, 2):
        ImageDraw.Draw(frameless).rectangle([5 + c * 30, 5 + r * 30, 35 + c * 30, 35 + r * 30], fill=0)
check("grid zone: black squares alone are a grid", ft.is_grid(frameless))

# A solution sought on the date's other articles is sought in the puzzle's own series only.
sd = Path(tempfile.mkdtemp())
(sd / "index").mkdir()
(sd / "index" / "1989.jsonl").write_text("".join(json.dumps({"id": i, "date": "Saturday 08 April 1989", "title": t}) + "\n" for i, t in (
    ("10", "English cryptic 808 ACROSS"), ("11", "Australian cryptic 90 ACROSS"), ("12", "QUICK CROSSWORD"),
    ("13", "Crossword solution"))))
(sd / "10").mkdir()
(sd / "10" / "meta.json").write_text(json.dumps({"title": "08 Apr 1989 - English cryptic 808 - Trove"}))
check("siblings: an English cryptic's are its own series and solution pages, not the Australian cryptic or the Quick",
      ft.siblings(str(sd), "10") == ["13"] and ft.siblings(str(sd), "10", "australian cryptic") == ["11", "13"]
      and ft.siblings(str(sd), "10", "quick") == ["12"])

# An image the new one replaces is moved aside, never overwritten or deleted.
keep = sd / "zone1_full.png"
g13.save(keep)
ft.keep_old(str(keep), g13)
same = [q.name for q in sd.glob("zone1_full.png*")]
ft.keep_old(str(keep), g15)
check("keep_old: the same image stays, a different one is moved aside",
      same == ["zone1_full.png"] and not keep.exists() and (sd / "zone1_full.png.replaced-1").exists())
shutil.rmtree(sd, ignore_errors=True)
if fails:
    sys.exit(1)

# The fetch plan and the filer's article list list the Trove dirs only until
# the trove-dates / trove-titles / trove-zones manifests are complete; then
# they ask the manifests alone.
t = Path(tempfile.mkdtemp())
try:
    (t / "trove" / "index").mkdir(parents=True)
    (t / "trove" / "7").mkdir()
    (t / ".manifest").mkdir()
    (t / "trove" / "index" / "1980.jsonl").write_text('{"id": "7"}\n{"id": "8"}\n')
    (t / "trove" / "7" / "meta.json").write_text("{}\n")
    (t / "trove" / "filed.jsonl").write_text('{"article": "7", "pending": "x"}\n{"article": "8", "pending": "x"}\n')
    (t / ".manifest" / "trove-dates.jsonl").write_text('{"article": "8"}\n{"article": "9"}\n{"article": "10"}\n')
    (t / ".manifest" / "trove-titles.jsonl").write_text(
        '{"article": "7", "title": "a"}\n{"article": "9", "title": "b"}\n')
    (t / ".manifest" / "trove-zones.jsonl").write_text('{"article": "7", "readings": true}\n')
    q = """import fetch_trove as ft, file_trove_puzzles as t, downloads
print([u["rel"] for u in ft.plan()], [d.name for d in t.article_dirs(downloads.TROVE)])"""

    def plans():
        r = subprocess.run(["python3", "-c", q], cwd=TOOLS, capture_output=True, text=True,
                           env={**os.environ, "CT_DOWNLOADS": str(t)})
        return r.stdout.rstrip("\n")

    before = plans()
    for m in ("trove-dates", "trove-titles", "trove-zones"):
        (t / ".manifest" / f"{m}.complete").write_text("{}\n")
    after = plans()
    if before != "['zones/7', 'article/8'] ['7']":
        print(f"FAIL Trove plans listed: {before}")
        sys.exit(1)
    if after != "['article/8', 'article/10'] ['7', '9']":
        print(f"FAIL Trove plans off the manifests: {after}")
        sys.exit(1)
    print("ok   Trove plans off the manifests once complete")
finally:
    shutil.rmtree(t, ignore_errors=True)

# Does the want list put priority 1 (no answers) before priority 2 (a model's answers a printed key would
# check), each oldest first, and read a row with no priority column as 1?
with tempfile.TemporaryDirectory() as _d:
    _want = os.path.join(_d, "want.tsv")
    with open(_want, "w", encoding="utf-8") as _f:
        _f.write("id\tedition\thow\tstatus\tpriority\n"
                 "canberra-750101\ttrove/111/1975-01-02\tx\tb\t2\n"
                 "canberra-760101\ttrove/222/1976-01-02\tx\tb\t1\n"
                 "canberra-740101\ttrove/333/1974-01-02\tx\tb\t2\n"
                 "canberra-770101\ttrove/444/1977-01-02\n")
    _ids = [p for p, _ in ft.wanted_puzzles(_want)]
    _arts = [a for a, _ in ft.wanted_articles(_want)]
check("puzzles: priority 1 first, each oldest first", _ids == ["canberra-760101", "canberra-770101", "canberra-740101", "canberra-750101"])
check("articles: the same order", _arts == ["222", "444", "333", "111"])
if fails:
    sys.exit(1)
