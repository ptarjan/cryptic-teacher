#!/usr/bin/env python3
# Does tools/gale_fetch.py keep a hand's pace (a jittered gap, never more
# than WINDOW_MAX in WINDOW seconds, a rest after the learned session cap),
# record each refusal (login page, HTML, non-PDF) and how long until a
# download works again, learn its cap from them, stop at a captcha or short
# PDF, after every probe fails, and after MAX_ERRORS errors in a row (but
# ride out one, and an outage of the network shorter than two hours), skip documents already got, and give up after IDLE_MAX
# waits? Does it plan the Listener after the Times and before the other
# papers, and fetch a Listener report from its own issue?
#
#     python3 tests/test_gale_fetch.py
#
# Gale, the Mac and the clock are stand-ins: nothing is asked of Gale or the
# Mac, nobody is woken, nothing is written outside a temp dir.
import _path  # puts tools/ on sys.path
import os
import sys
import atexit
import shutil
import tempfile
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
tmp = tempfile.mkdtemp()
atexit.register(shutil.rmtree, tmp, True)
sys.argv[1:] = [tmp]

import bisect, datetime, errno, http.client, json, random, socket, ssl, sys, types, urllib.error, urllib.parse
from pathlib import Path
import gale_fetch as gf

tmp = Path(sys.argv[1])
fetched = tmp / "fetched.json"


class Clock:
    def __init__(self):
        self.t, self.slept = 1_000_000.0, []

    def __call__(self):
        return self.t

    def sleep(self, s):
        assert s >= 0, s
        self.slept.append(s)
        self.t += s


_n = [0]


def limits_file(refusals=(), spans=()):
    _n[0] += 1
    path = tmp / f"limits{_n[0]}.json"
    path.write_text(json.dumps({"refusals": [{"in_window": r} for r in refusals],
                                "recoveries": [{"since_window_start": s} for s in spans]}))
    return path


def pacer(clock, seed=1):
    return gf.Pacer(clock=clock, sleep=clock.sleep, rand=random.Random(seed))


PDF = b"%PDF-1.4 " + b"x" * gf.MIN_PDF


def rows(n):
    day = datetime.date(1982, 12, 1)
    return [(day + datetime.timedelta(days=i), {"doc": f"CS{400000000 + i}", "title": f"No {i}", "page": 20,
                                                 "records": ["R1"]}) for i in range(n)]


def text_of(body):
    return " ".join(e["doc"] for _, e in rows(2000))  # every citation names its doc


def harness(n_rows=2000, bodies=None, got=(), refusals=()):
    """run() over `n_rows` rows on a fake clock; `bodies(i)` is the i-th
    fetch's answer (bytes, or an exception to raise); `refusals` the
    in_window of each refusal already recorded."""
    clock, starts, stored = Clock(), [], []
    limits = limits_file(refusals)
    fetched = tmp / f"fetched{_n[0]}.json"
    all_rows = rows(n_rows)
    have = set(got)

    def fetch(url):
        starts.append(clock())
        b = (bodies or (lambda i: PDF))(len(starts) - 1)
        clock.t += 2.0  # a download takes a while
        if isinstance(b, Exception):
            raise b
        return b

    def store(body, prod, day, doc, e):
        stored.append(f"GALE_{doc}.pdf")
        have.add(doc)

    told.clear()
    kw = dict(pacer=pacer(clock), fetch=fetch, store=store, got_of=lambda: set(have),
              plan_of=lambda g: [("TTDA", d, e) for d, e in all_rows if e["doc"] not in g], log=lambda *a: None,
              fetched=fetched, text_of=text_of, limits=limits, tell=told.append)
    return clock, starts, stored, kw


told = []


# 1. Pace: gaps of at least GAP[0], never more than WINDOW_MAX starts in any
#    WINDOW; at the window's cap (CAP_SEED, or 90% of the fewest downloads a
#    refusal came after) it waits out the window (WINDOW_SEED, or the
#    shortest a recovery showed), then counts afresh.
assert gf.learned(limits_file([480, 520], [5 * 3600.0])) == (432, 5 * 3600.0)
assert gf.learned(limits_file()) == (None, gf.WINDOW_SEED)
clock, starts, stored, kw = harness(refusals=[400])
cap = gf.learned(kw["limits"])[0]
n, why = gf.run(limit=900, **kw)
assert n == 900 and len(stored) == 900, (n, len(stored))
gaps = [b - a for a, b in zip(starts, starts[1:])]
assert min(gaps) >= gf.GAP[0], min(gaps)
most = max(bisect.bisect_left(starts, t + gf.WINDOW) - i for i, t in enumerate(starts))
assert most <= gf.WINDOW_MAX, most
rests = [g for g in gaps if g >= 3600]
assert cap == 360 and len(rests) == 2 and all(r <= gf.WINDOW_SEED for r in rests), (len(rests), rests, cap)
per3 = len(starts) / ((starts[-1] - starts[0] - sum(rests)) / 180)
assert 5 <= per3 <= gf.WINDOW_MAX, per3
assert len(set(round(g, 3) for g in gaps)) > 100, "the gap is jittered"
assert len(set(stored)) == 900, "no document twice"
print(f"pace: {per3:.1f} downloads per 3 min, max {most} in any {gf.WINDOW:.0f}s, {len(rests)} rests")
# Downloads made elsewhere count: with a cap of 450 (a refusal at 500), a
# window seeded with the browser's 440 lets 10 more through, then waits out
# the window.
clock, starts, stored, kw = harness(refusals=[500])
gf.new_window(kw["limits"], clock() - 3600, 440)
gf.run(limit=12, **kw)
gaps = [b - a for a, b in zip(starts, starts[1:])]
assert max(range(len(gaps)), key=gaps.__getitem__) == 9 and max(gaps) >= gf.WINDOW_SEED - 3600 - 600, gaps
assert json.loads(kw["limits"].read_text())["window"]["before"] == 0, "a new window after the wait"
# With no cap (no refusal yet) nothing waits and the window is never ended,
# however long: a refusal then records the whole count.
clock, starts, stored, kw = harness()
gf.new_window(kw["limits"], clock() - 10 * 3600, 440)
gf.run(limit=30, **kw)
assert max(b - a for a, b in zip(starts, starts[1:])) < 3600
assert gf.in_window(kw["limits"], kw["fetched"], clock())[1] == 470
# A reload asked (tools/hot_reload.py) ends the run between two downloads, never in one.
clock, starts, stored, kw = harness()
try:
    gf.run(limit=30, reload=lambda: len(stored) >= 4, **kw)
    raise AssertionError("the reload was not raised")
except gf.Reload:
    assert len(stored) == 4 == len(starts), (len(stored), len(starts))

# 2. Stops at a captcha or a short PDF, having stored only before it.
for bad, said in ((b"<html>Please complete the CAPTCHA</html>", "captcha"),
                  (b"%PDF-1.4 tiny", "only")):
    clock, starts, stored, kw = harness(bodies=lambda i, bad=bad: bad if i == 2 else PDF)
    try:
        gf.run(limit=10, **kw)
        raise AssertionError(f"ran on past {said}")
    except gf.Stop as e:
        assert said in str(e), (said, str(e))
    assert len(stored) == 2 and len(starts) == 3, (said, stored, starts)
    assert not told, told

# 2b. A login page, other HTML or a non-PDF that a fresh session gets past
#     at once is a logout: only noted, nobody told, no wait.
for bad, said in ((b"<!DOCTYPE html><html><form>Password</form></html>", "login page"),
                  (b"<html><body>Service unavailable</body></html>", "HTML page"),
                  (b'{"error": "nope"}', "not a PDF")):
    clock, starts, stored, kw = harness(bodies=lambda i, bad=bad: bad if i == 2 else PDF)
    n, _ = gf.run(limit=10, **kw)
    kept = json.loads(kw["limits"].read_text())
    assert n == 10 and not kept["refusals"] and said in kept["relogins"][0]["why"] and not told, (said, kept, told)
    assert gf.PROBE_EVERY not in clock.slept
# Refused in a fresh session too: a refusal, recorded with the window's
# count, the room told; probed every PROBE_EVERY, each refused probe's time
# kept, until one works; that recovery starts a new window.
clock, starts, stored, kw = harness(bodies=lambda i: b"<html>Too many requests</html>" if 3 <= i <= 6 else PDF)
n, _ = gf.run(limit=10, **kw)
kept = json.loads(kw["limits"].read_text())
r, rec = kept["refusals"][0], kept["recoveries"][0]
assert n == 10 and r["in_window"] == 3 and r["head"] and len(told) == 2, (n, r, told)
assert r["mean_gap_last_20"] >= gf.GAP[0] and r["last_10min"] == 3, r
assert rec["probes"] == 3 and rec["waited"] >= 3 * gf.PROBE_EVERY and rec["last_refused_at"] < rec["ok_at"], rec
assert clock.slept.count(gf.PROBE_EVERY) == 3 and kept["window"]["start"] == rec["ok_at"], kept
assert gf.learned(kw["limits"]) == (gf.CAP_FLOOR, rec["since_window_start"])
# Refused through every probe: it stops, the refusal kept, no recovery.
clock, starts, stored, kw = harness(bodies=lambda i: b"<html>Too many requests</html>" if i >= 3 else PDF)
try:
    gf.run(limit=10, **kw)
    raise AssertionError("ran on past a refusal no probe got past")
except gf.Stop as e:
    assert "still refused" in str(e), e
kept = json.loads(kw["limits"].read_text())
assert len(kept["refusals"]) == 1 and not kept["recoveries"] and len(starts) == 5 + gf.PROBE_MAX, (kept, starts)
# HTTP 429 from Gale, in a fresh session too, is a refusal.
clock, starts, stored, kw = harness(bodies=lambda i: gf.Stop("Gale answered HTTP 429", refused=True, status=429,
                                                             head=b"slow down") if i in (1, 2) else PDF)
n, _ = gf.run(limit=3, **kw)
assert n == 3 and json.loads(kw["limits"].read_text())["refusals"][0]["status"] == 429
assert gf.verdict(PDF, "CS999", text_of=lambda b: "link.gale.com/apps/doc/CS111/TTDA") is not None, "wrong doc"
assert gf.verdict(PDF, "CS111", text_of=lambda b: "link.gale.com/apps/doc/CS111/TTDA") is None
assert gf.verdict(PDF, "CS111", text_of=lambda b: "\n\n\n") is None, "a scanned issue (blank first pages) is not a wrong doc"

# 3. One error is ridden out (after a backoff); MAX_ERRORS in a row stop it.
clock, starts, stored, kw = harness(bodies=lambda i: urllib.error.URLError("reset") if i == 1 else PDF)
n, _ = gf.run(limit=5, **kw)
assert n == 5 and len(starts) == 6 and gf.BACKOFF in clock.slept, (n, starts, clock.slept)
clock, starts, stored, kw = harness(bodies=lambda i: urllib.error.URLError("down") if i >= 1 else PDF)
try:
    gf.run(limit=10, **kw)
    raise AssertionError("ran on past repeated errors")
except gf.Stop as e:
    assert f"{gf.MAX_ERRORS} errors in a row" in str(e), e
assert len(starts) == 1 + gf.MAX_ERRORS and len(stored) == 1, (starts, stored)

# 3a. Errors in a row that are all failures to connect are an outage: after MAX_ERRORS it waits OFFLINE_WAITS, in a
#     fresh session, and stops only when they are used up, some two hours on. One answered error among them, and it
#     stops as in 3. A lookup's failures count and wait the same. A reload ends a long wait.
def five(url):
    return urllib.error.HTTPError(url, 500, "boom", None, None)


class Curl(OSError):  # as curl_cffi's: an OSError with curl's code, and a response whose status is 0 when none came
    def __init__(self, code, status=0):
        super().__init__(f"Failed to perform, curl: ({code})")
        self.code, self.response = code, types.SimpleNamespace(status_code=status)


for ex in (Curl(6), Curl(7), Curl(28), Curl(35), Curl(56), TimeoutError("timed out"), ConnectionRefusedError(),
           http.client.RemoteDisconnected("closed"), urllib.error.URLError(ConnectionResetError()),
           urllib.error.URLError(socket.gaierror(-3, "no DNS")), urllib.error.URLError(ssl.SSLEOFError()),
           urllib.error.URLError(OSError(errno.ENETUNREACH, "unreachable"))):
    assert gf.unreachable(ex), repr(ex)
for ex in (Curl(60), Curl(28, 503), Curl(18, 200), five("u"), urllib.error.HTTPError("u", 404, "x", None, None),
           urllib.error.URLError("unknown url type"), urllib.error.URLError(ssl.SSLCertVerificationError()),
           http.client.IncompleteRead(b""), OSError(errno.ENOSPC, "disk full"), FileNotFoundError(), ValueError("no")):
    assert not gf.unreachable(ex), repr(ex)

SHORT = [gf.BACKOFF * i for i in range(1, gf.MAX_ERRORS)]


def waits(clock):
    return [s for s in clock.slept if s in (*SHORT, *gf.OFFLINE_WAITS)]


def by_lookup(kw, answer):
    """Rows whose documents are looked up first; `answer(i)`: the i-th lookup's error, or None when it is answered."""
    asked = []

    def look(prod, day):
        asked.append(kw["pacer"].clock())
        ex = answer(len(asked) - 1)
        if ex:
            raise ex
        return dict(next(e for d, e in rows(3) if d == day))

    kw.update(plan_of=lambda g: [("TTDA", d, None) for d, e in rows(3) if e["doc"] not in g], lookup_of=look)
    return asked


# The outage of 2026-12-28, then two more failures: it recovers. After it the next error is a first one again.
cut = [Curl(28), Curl(35), Curl(35), Curl(7), Curl(6)]
for looked in (False, True):
    said = []
    if looked:
        clock, starts, stored, kw = harness(n_rows=3)
        by_lookup(kw, lambda i: cut[i] if i < len(cut) else None)
    else:
        clock, starts, stored, kw = harness(bodies=lambda i: cut[i - 1] if 1 <= i <= len(cut) else PDF)
    n, _ = gf.run(limit=3, **{**kw, "log": said.append})
    assert n == 3 and len(stored) == 3, (looked, n, stored)
    assert waits(clock) == [*SHORT, *gf.OFFLINE_WAITS[:3]], (looked, clock.slept)
    assert sum("long wait" in line for line in said) == 3, said
    assert not told, told
clock, starts, stored, kw = harness(bodies=lambda i: Curl(35) if i < 4 or i == 5 else PDF)
gf.run(limit=2, **kw)
assert waits(clock) == [*SHORT, *gf.OFFLINE_WAITS[:2], SHORT[0]], clock.slept

# An outage that does not end: every wait is used, then Stop (main wakes the room on it), about two hours on.
for looked in (False, True):
    clock, starts, stored, kw = harness(n_rows=3, bodies=lambda i: Curl(28))
    if looked:
        starts = by_lookup(kw, lambda i: Curl(28))
    try:
        gf.run(limit=2, **kw)
        raise AssertionError("ran on through an outage past OFFLINE_WAITS")
    except gf.Stop as e:
        assert "no connection to the archive" in str(e) and ("lookup" in str(e)) == looked, e
    assert waits(clock) == [*SHORT, *gf.OFFLINE_WAITS] and len(starts) == gf.MAX_ERRORS + len(gf.OFFLINE_WAITS), clock.slept
    assert 1.75 * 3600 <= starts[-1] - starts[0] <= 2.25 * 3600, starts
    assert min(b - a for a, b in zip(starts, starts[1:])) >= gf.BACKOFF, starts

# An HTTP 403 among them, whichever place it has: the stop after MAX_ERRORS, with no long wait.
for place in range(gf.MAX_ERRORS):
    for looked in (False, True):
        mixed = [Curl(28)] * gf.MAX_ERRORS
        mixed[place] = urllib.error.HTTPError("u", 403, "HTTP 403", None, None)
        clock, starts, stored, kw = harness(n_rows=3, bodies=lambda i: mixed[i])
        if looked:
            starts = by_lookup(kw, lambda i: mixed[i])
        try:
            gf.run(limit=2, **kw)
            raise AssertionError("ran on past errors that were not all failures to connect")
        except gf.Stop as e:
            assert f"{gf.MAX_ERRORS} errors in a row" in str(e), e
        assert waits(clock) == SHORT and len(starts) == gf.MAX_ERRORS, (place, looked, clock.slept)

# A reload asked during a long wait is raised out of it (main's nap), and nothing more is asked of the archive.
clock, starts, stored, kw = harness(bodies=lambda i: Curl(7))


def nap(s, clock=clock):
    if s in gf.OFFLINE_WAITS:
        raise gf.Reload("reload asked")
    clock.sleep(s)


kw["pacer"].sleep = nap
try:
    gf.run(limit=2, **kw)
    raise AssertionError("a reload did not end the long wait")
except gf.Reload:
    assert len(starts) == gf.MAX_ERRORS, starts

# 3b. One document that always 500s is skipped (and recorded, so never offered
#     again); the next is fetched. 500s on different documents still stop.
bad = rows(3)[1][1]["doc"]
clock, starts, stored, kw = harness(n_rows=3)
inner = kw["fetch"]
kw["fetch"] = lambda url: (_ for _ in ()).throw(five(url)) if bad in url else inner(url)
kw["broken"] = tmp / f"broken{_n[0]}.json"
n, _ = gf.run(limit=2, **kw)
assert stored == [f"GALE_{d}.pdf" for d in (rows(3)[0][1]["doc"], rows(3)[2][1]["doc"])], stored
assert [b["doc"] for b in gf.load(kw["broken"])["docs"]] == [bad], gf.load(kw["broken"])
clock, starts, stored, kw = harness(n_rows=5, bodies=lambda i: five("u") if i >= 1 else PDF)
kw["broken"] = tmp / f"broken{_n[0]}b.json"
turn = [0]


def rotating(g):
    turn[0] += 1
    todo = [("TTDA", d, e) for d, e in rows(5) if e["doc"] not in g]
    return todo[turn[0] % 3:] + todo[:turn[0] % 3]


kw["plan_of"] = rotating
try:
    gf.run(limit=10, **kw)
    raise AssertionError("ran on past 500s on different documents")
except gf.Stop as e:
    assert f"{gf.MAX_ERRORS} errors in a row" in str(e), e

# 3d. A 4xx for one row, at its lookup or its download, is that row's: set aside for the run, asked once, and the next
#     goes on. MAX_ERRORS different rows in a row is the address: it stops. A row that works between them starts the
#     count again. (401, 403, 429: 3a and 6b.)
def four(refuses, looked, n_rows=8):
    clock, starts, stored, kw = harness(n_rows=n_rows)
    asked, said = [], []

    def answer(i):
        asked.append(i)
        if i in refuses:
            raise urllib.error.HTTPError("u", 404, "HTTP 404", None, None)

    if looked:
        def look(prod, day):
            i = next(i for i, (d, _) in enumerate(rows(n_rows)) if d == day)
            answer(i)
            return dict(rows(n_rows)[i][1])

        kw.update(plan_of=lambda g: [("TTDA", d, None) for d, e in rows(n_rows) if e["doc"] not in g], lookup_of=look)
    else:
        inner = kw["fetch"]

        def fetch(url):
            answer(next(i for i, (_, e) in enumerate(rows(n_rows)) if e["doc"] in url))
            return inner(url)

        kw["fetch"] = fetch
    kw["log"] = said.append
    return clock, stored, asked, said, kw


def docs_of(*which):
    return [f"GALE_{rows(8)[i][1]['doc']}.pdf" for i in which]


for looked in (False, True):
    clock, stored, asked, said, kw = four({1}, looked)
    n, _ = gf.run(limit=4, **kw)
    assert stored == docs_of(0, 2, 3, 4) and asked.count(1) == 1, (looked, stored, asked)
    assert sum("set aside for this run" in line for line in said) == 1, said
    assert not [s for s in clock.slept if s in (*SHORT, *gf.OFFLINE_WAITS)], clock.slept
    clock, stored, asked, said, kw = four({1, 2, 4, 5}, looked)
    n, _ = gf.run(limit=4, **kw)
    assert stored == docs_of(0, 3, 6, 7), (looked, stored)
    clock, stored, asked, said, kw = four(set(range(1, 8)), looked)
    try:
        gf.run(limit=8, **kw)
        raise AssertionError("ran on past a 4xx on row after row")
    except gf.Stop as e:
        assert "different rows in a row" in str(e), e
    assert asked == list(range(1 + gf.MAX_ERRORS)) and stored == docs_of(0), (looked, asked, stored)

# 3c. A skip is provisional. (a) One document 5xx x3, then the next downloads:
#     it stays in broken. (b) A 5xx x3 and then B 5xx x3 with no download between
#     is Gale failing broadly: A is taken back out of broken, B not recorded, the
#     run probes (a 5xx probe is still refused) and carries on once one works.
a_doc, b_doc = rows(3)[0][1]["doc"], rows(3)[1][1]["doc"]
clock, starts, stored, kw = harness(n_rows=3, bodies=lambda i: five("u") if i < gf.MAX_ERRORS else PDF)
kw["broken"] = tmp / f"broken{_n[0]}c.json"
gf.run(limit=2, **kw)
assert [b["doc"] for b in gf.load(kw["broken"])["docs"]] == [a_doc], gf.load(kw["broken"])
assert not json.loads(kw["limits"].read_text()).get("refusals"), "one broken doc is not a refusal"
two = 2 * gf.MAX_ERRORS
clock, starts, stored, kw = harness(n_rows=3, bodies=lambda i: five("u") if i <= two else PDF)  # probe 1 (i == two) 5xx too
kw["broken"] = tmp / f"broken{_n[0]}d.json"
n, _ = gf.run(limit=2, **kw)
kept = json.loads(kw["limits"].read_text())
assert b_doc in " ".join(stored) and n == 2, (n, stored)
assert not gf.load(kw["broken"]).get("docs"), gf.load(kw["broken"])
assert len(kept["refusals"]) == 1 and kept["refusals"][0]["status"] == 500, kept
assert len(kept["recoveries"]) == 1 and kept["recoveries"][0]["probes"] == 2, kept
assert clock.slept.count(gf.PROBE_EVERY) == 2 and len(told) == 2, (clock.slept, told)

# 3d. Two documents in a row that always 5xx (two Listener pages, 2026-12-27) while a page got before still comes:
#     both parked, no refusal, no probe, the run goes on. The control page failing too is still Gale's limit (3c).
#     A parked page is asked again after a wait that grows, and forgotten once it comes.
both = [e["doc"] for _, e in rows(3)[:2]]
good = ("TTDA", *rows(2000)[-1])
for works in (True, False):
    clock, starts, stored, kw = harness(n_rows=3)
    inner, asked_good = kw["fetch"], []

    def answer(url, inner=inner, seen=asked_good, works=works, clock=clock):
        if good[2]["doc"] in url:
            seen.append(url)
            if works or len(seen) > 1:
                return PDF
            raise five(url)
        if any(b in url for b in both) and (works or not asked_good or len(clock.slept) and gf.PROBE_EVERY not in clock.slept):
            raise five(url)
        return inner(url)

    kw.update(fetch=answer, control_of=lambda: good, broken=tmp / f"broken{_n[0]}e.json")
    n, _ = gf.run(limit=1, **kw)
    refusals = json.loads(kw["limits"].read_text()).get("refusals") if kw["limits"].exists() else None
    if works:
        assert n == 1 and stored == [f"GALE_{rows(3)[2][1]['doc']}.pdf"] and not refusals, (n, stored, refusals)
        assert [b["doc"] for b in gf.load(kw["broken"])["docs"]] == both and gf.PROBE_EVERY not in clock.slept
        assert len(asked_good) == 1, asked_good
    else:
        assert len(refusals) == 1 and gf.PROBE_EVERY in clock.slept, (refusals, clock.slept)
        assert not gf.load(kw["broken"]).get("docs"), gf.load(kw["broken"])
park_log = tmp / "park.json"
at = datetime.datetime(2026, 12, 27, 7, tzinfo=datetime.timezone.utc).timestamp()
for tries, days in enumerate(gf.BROKEN_RETRY_DAYS, 1):
    gf.park(park_log, {"doc": "X1", "at": gf.iso(at)})
    assert [b["tries"] for b in gf.load(park_log)["docs"]] == [tries]
    assert gf.parked(park_log, at + days * 86400 - 60) == {"X1"} and gf.parked(park_log, at + days * 86400 + 60) == set()
assert gf.known_good(docs={}) is None

# 4. Resumable: a document already got (inbox, set aside, Fetched, the
#    log) is never fetched again.
first = [e["doc"] for _, e in rows(5)]
clock, starts, stored, kw = harness(n_rows=5, got=first[:3])
kw["plan_of"] = lambda g: [("TTDA", d, e) for d, e in rows(5)]  # even if the plan still lists them
n, _ = gf.run(limit=2, **kw)
assert stored == [f"GALE_{d}.pdf" for d in first[3:]], stored

# 5. No linked row: IDLE_MAX bounded waits, then it ends.
clock, starts, stored, kw = harness(n_rows=0)
n, why = gf.run(**kw)
assert n == 0 and clock.slept == [gf.IDLE] * gf.IDLE_MAX and "waits" in why, (n, clock.slept, why)

# 6. A row not looked up yet is looked up first; one Gale has no crossword
#    for is passed over, never fetched.
clock, starts, stored, kw = harness(n_rows=3)
asked = []
kw["plan_of"] = lambda g: [("TTDA", d, None) for d, e in rows(3) if e["doc"] not in g]
kw["lookup_of"] = lambda prod, day: asked.append(day) or (
    {"why": "no crossword in the issue's contents"} if day == rows(3)[1][0]
    else dict(next(e for d, e in rows(3) if d == day)))
n, _ = gf.run(limit=2, **kw)
assert stored == [f"GALE_{rows(3)[i][1]['doc']}.pdf" for i in (0, 2)], stored
assert len(starts) == 2, "a row with no crossword costs no download"

# 6b. A lookup answered HTTP 5xx is a Gale outage: waited out (5, 10, 20 min, ...),
#     not counted among the MAX_ERRORS; only one outlasting OUTAGE_WAITS stops
#     it. A 4xx on MAX_ERRORS different rows in a row stops it too (3d).
def lookups(code, fail):
    clock, starts, stored, kw = harness(n_rows=3)
    seen = []
    kw["plan_of"] = lambda g: [("TTDA", d, None) for d, e in rows(3) if e["doc"] not in g]

    def look(prod, day):
        if (prod, day) == gf.CONTROL:  # the control lookup fails while Gale is down
            if len(seen) <= fail:
                raise urllib.error.HTTPError("u", code, f"HTTP {code}", None, None)
            return {"why": "Gale has no issue that day"}
        seen.append(day)
        if len(seen) <= fail:
            raise urllib.error.HTTPError("u", code, f"HTTP {code}", None, None)
        return dict(next(e for d, e in rows(3) if d == day))
    kw["lookup_of"] = look
    return clock, stored, kw


oclock, ostored, okw = lookups(504, 4)
n, _ = gf.run(limit=2, **okw)
assert n == 2 and oclock.slept[:4] == list(gf.OUTAGE_WAITS[:4]), (n, oclock.slept)
oclock, ostored, okw = lookups(504, 99)
try:
    gf.run(limit=2, **okw)
    raise AssertionError("ran on through an outage past OUTAGE_WAITS")
except gf.Stop as e:
    assert "Gale answered 5xx" in str(e), e
assert [x for x in oclock.slept if x in gf.OUTAGE_WAITS] == list(gf.OUTAGE_WAITS)
for code, said in ((404, "different rows"), (401, "errors in a row"), (403, "errors in a row"), (429, "errors in a row")):
    oclock, ostored, okw = lookups(code, 99)
    try:
        gf.run(limit=2, **okw)
        raise AssertionError(f"ran on past repeated {code}")
    except gf.Stop as e:
        assert said in str(e), e

# 6c. A 5xx on one day while the control lookup answers is that day's alone:
#     set aside (kept as a "why" entry), no wait, and the next row goes on.
clock, starts, stored, kw = harness(n_rows=3)
kept = {}
bad = rows(3)[0][0]
kw["plan_of"] = lambda g: [("TTDA", d, kept.get(gf.key("TTDA", d))) for d, e in rows(3)
                           if e["doc"] not in g and not (gf.key("TTDA", d) in kept and "doc" not in kept[gf.key("TTDA", d)])]


def alone(prod, day):
    if (prod, day) == gf.CONTROL:
        return {"why": "Gale has no issue that day"}
    if day == bad:
        raise urllib.error.HTTPError("u", 500, "HTTP 500", None, None)
    return dict(next(e for d, e in rows(3) if d == day))


kw["lookup_of"] = alone
kw["keep"] = lambda k, e: kept.__setitem__(k, e)
n, _ = gf.run(limit=2, **kw)
assert n == 2 and not [x for x in clock.slept if x in gf.OUTAGE_WAITS], (n, clock.slept)
assert kept[gf.key("TTDA", bad)]["why"] == gf.DAY_ALONE and "doc" not in kept[gf.key("TTDA", bad)], kept

# 6d. The Independent on Sunday wants nothing past its last print issue.
import datetime as _dt
import gale_inbox
assert max(gale_inbox.sunday_wanted("INDA", _dt.date(2026, 11, 1), laid=set())) <= gale_inbox.LAST_PRINTED["INDA"]

# 7. Each download is written to the log (6c's run: row 0 was set aside).
assert set(gf.load(kw["fetched"])) == {rows(3)[i][1]["doc"] for i in (1, 2)}

# 8. The session is browsed as a person does: the portal, its Times link
#    landing on Gale, then each document's page before its Download, every
#    request with the Referer of the page it was clicked on; only the
#    portal's certificate goes unverified; 401/403/429 is a refusal.
import gale_docs, gale_http
START = "https://go.gale.com/ps/start.do?p=TTDA&u=alberta_portal&sid=geolinks"
sent = []


def transport(answers):
    def get(url, headers, verify):
        sent.append((url, headers, verify))
        if url.endswith("/collections"):
            return 200, b"<html>", url
        if "auth.php" in url:
            return 200, b"<html>", START
        return answers(url)
    return get


day, e = rows(1)[0]
url = gale_docs.download_url("TTDA", day, e)
page = gale_docs.page_url("TTDA", e["doc"])
assert "id=GALE%7CCS400000000" in page and page.startswith(gale_docs.GALE + "/i.do?"), page
s = gf.Session(transport=transport(lambda u: (200, PDF if "BulkPDF" in u else b"<html>doc", u)))
assert s.download(url) == PDF
assert [u for u, _, _ in sent] == [f"{gale_docs.PORTAL}/collections", f"{gale_docs.PORTAL}/actions/auth.php?db=ttda",
                                   page, url], sent
assert [v for _, _, v in sent] == [False, False, True, True], sent
assert sent[0][1] == {} and sent[1][1]["Referer"] == f"{gale_docs.PORTAL}/collections"
assert sent[1][1]["Sec-Fetch-Site"] == "same-origin"
assert sent[2][1] == {"Referer": START, "Sec-Fetch-Site": "same-origin"}, sent[2]
assert sent[3][1] == {"Referer": page, "Sec-Fetch-Site": "same-origin"}, sent[3]
assert gale_http.fetch_site(f"{gale_docs.PORTAL}/collections", START) == "cross-site"
assert gale_http.fetch_site("https://link.gale.com/apps/x", START) == "same-site"
sent.clear()
s = gf.Session(transport=transport(lambda u: (403, b"<html>blocked", u) if "BulkPDF" in u else (200, b"<html>", u)))
try:
    s.download(url)
    raise AssertionError("a 403 was not a refusal")
except gf.Stop as stop:
    assert stop.refused and stop.status == 403 and stop.head == b"<html>blocked", stop
try:
    gf.Session(transport=transport(lambda u: (500, b"", u))).download(url)
    raise AssertionError("a 500 was not an error")
except urllib.error.HTTPError as err:
    assert err.code == 500
try:
    gf.Session(transport=lambda u, h, v: (200, b"<html>", "https://go.gale.com/ps/login.do"))
    raise AssertionError("a login landing opened a session")
except gf.Stop as stop:
    assert not stop.refused and "did not open" in str(stop)

# 9. Another paper's rows: its session opens through its own portal link
#    (a session on one archive 500s on another's), its Download names its
#    product, store and the log are told the product, and its downloads
#    count in the one window with the Times' (Gale's cap is per IP).
sent.clear()
gf.Session(prod="TGRH", transport=transport(lambda u: (200, b"<html>", u)))
assert sent[1][0] == f"{gale_docs.PORTAL}/actions/auth.php?db=tgrh", sent
tday, te = rows(1)[0]
turl = gale_docs.download_url("TGRH", tday, te)
assert gf.prod_of(turl) == "TGRH" and gf.prod_of(url) == "TTDA"
assert "Daily Telegraph" in urllib.parse.unquote(urllib.parse.parse_qs(urllib.parse.urlsplit(turl).query)
                                                 ["citationTextJson"][0])
assert gf.fetched_dir("TGRH") == str(gf.TGRH_STAGING) and gf.fetched_dir("TTDA") == gf.FETCHED_DIR
assert gf.fetched_dir("TGRH", None, datetime.date(1965, 3, 7)) == str(gf.TGRH_STAGING)
assert gf.fetched_dir("INDA", None, datetime.date(2008, 6, 1)) == f"{gf.GALE_ROOT}/Independent on Sunday/Fetched"
assert gf.fetched_dir("INDA", None, datetime.date(2008, 5, 31)) == f"{gf.GALE_ROOT}/Independent/Fetched"
assert gf.fetched_dir("LSNR") == f"{gf.GALE_ROOT}/Listener/Fetched"
clock, starts, stored, kw = harness(n_rows=4)
mixed = [("TTDA" if i < 2 else "TGRH", d, e) for i, (d, e) in enumerate(rows(4))]
kw["plan_of"] = lambda g: [r for r in mixed if r[2]["doc"] not in g]
got_prods = []
kw["store"] = lambda body, prod, day, doc, e: got_prods.append(prod)
n, _ = gf.run(limit=4, **kw)
assert got_prods == ["TTDA", "TTDA", "TGRH", "TGRH"], got_prods
log = gf.load(kw["fetched"])
assert [log[e["doc"]].get("prod") for _, _, e in mixed] == [None, None, "TGRH", "TGRH"], log
assert gf.in_window(kw["limits"], kw["fetched"], clock())[1] == 4

# 10. The plan: the Times' rows first; the other papers' only once fewer
#     than REPLAN Times rows are left, in OTHERS' order; a date Gale has
#     no crossword for, or whose document is got, is left out.
import dir_cache, gale_inbox, gale_listener
D = datetime.date
saved = {k: getattr(gale_inbox, k) for k in ("wanted", "aside_days", "staged_matches", "other_wanted", "misfiled", "sunday_wanted", "prize_wanted")}
saved_wanted = gale_listener.wanted
gale_listener.wanted = lambda: []
dir_cache.load = lambda *a: None
import gale_jumbo
gale_jumbo.wanted = lambda: []  # tested below
import gale_mephisto
gale_mephisto.wanted = lambda: []  # the Mephisto rows are not under test here
import gale_solutions
_solutions_wanted = gale_solutions.wanted
gale_solutions.wanted = lambda docs=None, prods=None: []  # tested at the end of this block
_solution_days = gale_jumbo.solution_days
_sd = _solution_days()
assert _sd[:2] == [D(1998, 1, 31), D(1998, 2, 7)] and D(1999, 6, 5) in _sd[:18] and D(1999, 11, 27) in _sd[:18], _sd[:18]
assert _sd[18] == D(1997, 1, 1) and len(_sd) == len(set(_sd)) and _sd[-1] == D(2004, 1, 1) and _sd[-2] == D(2004, 1, 3) and _sd[-1] < _sd[-2]
assert gale_jumbo.number_on(D(1998, 1, 31)) == 149 and gale_jumbo.number_on(D(1999, 6, 5)) == 230 and gale_jumbo.number_on(D(1998, 1, 30)) is None
assert gale_docs.jumbo_solution_article(["Crossword", "Solution to Jumbo 149"], 149) == 1
assert gale_docs.MATCHER["jumbo-solution"] >= 2 and gale_docs.stale("TTDA", {"kind": "jumbo-solution", "matcher": 1, "why": "x"})
gale_jumbo.solution_days = lambda: []  # tested below
gale_inbox.aside_days = lambda: {}
gale_inbox.staged_matches = lambda: {}
gale_inbox.misfiled = lambda prod="TGRH": []  # it reads the media manifest, absent here
gale_inbox.sunday_wanted = lambda prod: []  # tested below
gale_inbox.prize_wanted = lambda: []
gale_inbox.other_wanted = lambda prod: {"TGRH": [D(2000, 1, 4), D(2000, 1, 3)], "FTHA": [D(2010, 1, 4)]}.get(prod, [])
saved_tld = gf.times_listener_days
gf.REQUESTS = Path("/nonexistent/requests.txt")  # not the machine's real request list
gf.HOLDS = Path("/nonexistent/holds.txt")  # nor its holds
gf.times_listener_days = lambda docs: []  # the Saturday Listener articles are tested below
docs ={"TGRH/2000-01-03": {"why": "no crossword in the issue's contents", "matcher": gale_docs.MATCHER["TGRH"]}, "FTHA/2010-01-04": {"doc": "HS1"}}
gale_docs.load = lambda *a: docs
gale_inbox.wanted = lambda: [(D(2001, 1, 2), "no-scan")]
assert gf.plan(set(), 0) == [("TTDA", D(2001, 1, 2), None), ("TGRH", D(2000, 1, 4), None),
                             ("FTHA", D(2010, 1, 4), {"doc": "HS1"})], gf.plan(set(), 0)
assert ("FTHA", D(2010, 1, 4), {"doc": "HS1"}) not in gf.plan({"HS1"}, 0)
docs["TTDA/2001-01-02"] = {"why": "no crossword in the issue's contents", "matcher": 1}
assert [r[0] for r in gf.plan(set(), 0)] == ["TGRH", "FTHA", "TTDA"], "a date asked again after a miss goes last"
docs["TGRH/2000-01-04"] = {"why": gale_docs.NO_CROSSWORD, "matcher": 1}
assert [r[0] for r in gf.plan(set(), 0)] == ["TGRH", "FTHA", "TTDA"], "but in its place where such lookups find one"
del docs["TTDA/2001-01-02"], docs["TGRH/2000-01-04"]
gale_inbox.prize_wanted = lambda: [D(1997, 3, 9)]
assert ("INDA", D(1997, 3, 9), None, None, False, "inda-prize") in gf.plan(set(), 0), "the Independent on Sunday's Prize is planned"
assert gf.fetched_dir("INDA", "inda-prize", D(1997, 3, 9)).endswith("/Independent on Sunday Prize/Fetched")
gale_inbox.prize_wanted = lambda: []
# --only drops other products' asked dates, but not one marked urgent with "!".
gf.REQUESTS = Path(tempfile.mkdtemp()) / "requests.txt"
gf.REQUESTS.write_text("INDA/1995-01-02 !INDA/1995-01-03\n")
assert gf.requested_rows() == [("INDA", D(1995, 1, 2)), ("INDA", D(1995, 1, 3))]
assert gf.urgent_rows() == [("INDA", D(1995, 1, 3))], gf.urgent_rows()
assert gf.plan(set(), 0, {"TGRH"})[0] == ("INDA", D(1995, 1, 3), None), gf.plan(set(), 0, {"TGRH"})
assert ("INDA", D(1995, 1, 2), None) not in gf.plan(set(), 0, {"TGRH"})
assert [r[1] for r in gf.plan(set(), 0)[:2]] == [D(1995, 1, 3), D(1995, 1, 2)], "an urgent date goes before the asked ones"
gf.REQUESTS.write_text("!INDA/1995-01-02 !INDA/1995-01-03 !INDA/1995-01-04 !TGRH/1995-01-05 !TGRH/1995-01-06\n")
assert [r[0] for r in gf.plan(set(), 0)[:5]] == ["INDA", "TGRH", "INDA", "TGRH", "INDA"], "asked papers take turns"
# The Prize Crossword waits behind the papers' own rows, unless its Sunday is asked for.
gale_inbox.prize_wanted, gale_inbox.sunday_wanted = (lambda: [D(1997, 3, 9)]), (lambda prod: [D(1998, 3, 1)] if prod == "TGRH" else [])
for asked_for, first in (("", "TGRH"), ("INDA/inda-prize/1997-03-09", "INDA")):
    gf.REQUESTS.write_text(asked_for)
    assert [r[0] for r in gf.plan(set(), 0, {"INDA", "TGRH"})][0] == first, (asked_for, gf.plan(set(), 0, {"INDA", "TGRH"}))
# A repeat lookup is ranked by its own kind and weekday: the Beelzebub's Sundays keep their place, the Independent's
# weekdays and the Mephisto do not.
gf.REQUESTS.write_text("INDA/1995-01-02 INDA/1995-01-01 !STHA/1995-01-08\n")
docs.update({f"INDA/1995-01-0{n}": {"why": gale_docs.NO_CROSSWORD, "matcher": 1} for n in (1, 2)})
assert [r[1] for r in gf.plan(set(), 0, {"INDA"})] == [D(1995, 1, 8), D(1995, 1, 1), D(1997, 3, 9), D(1995, 1, 2)], gf.plan(set(), 0, {"INDA"})
del docs["INDA/1995-01-01"], docs["INDA/1995-01-02"]
gale_inbox.prize_wanted, gale_inbox.sunday_wanted = (lambda: []), (lambda prod: [])
gf.REQUESTS = Path("/nonexistent/requests.txt")
# The Sunday papers' rows are not gated by the Times' backlog: they follow its
# rows at once, whatever their number.
gale_inbox.sunday_wanted = lambda prod: {"TGRH": [D(2000, 12, 31), D(2000, 12, 24)], "INDA": [D(2016, 12, 25)]}.get(prod, [])
_sp = gf.plan(set(), 0)
assert [r[:2] for r in _sp[:5]] == [("TTDA", D(2001, 1, 2)), ("TGRH", D(2000, 12, 31)), ("TGRH", D(2000, 12, 24)),
                                    ("INDA", D(2016, 12, 25)), ("TGRH", D(2000, 1, 4))] or \
    [r[:2] for r in _sp[:5]][1:4] == [("TGRH", D(2000, 12, 31)), ("TGRH", D(2000, 12, 24)), ("INDA", D(2016, 12, 25))], _sp
# The Times Jumbo rows (kind "jumbo", their own cache key) come after the
# Sunday Telegraph's and before the Independent on Sunday's (6eee53dfe1a: IoS
# runs after the Jumbos), then the Telegraph redo and other papers' rows.
gale_jumbo.wanted = lambda: [D(2000, 2, 5), D(2000, 1, 29)]
_jp = gf.plan(set(), 0)
assert [r[:2] for r in _jp[1:7]] == [("TGRH", D(2000, 12, 31)), ("TGRH", D(2000, 12, 24)), ("TTDA", D(2000, 2, 5)),
                                      ("TTDA", D(2000, 1, 29)), ("INDA", D(2016, 12, 25)), ("TGRH", D(2000, 1, 4))], _jp
assert _jp[3][3:] == (None, False, "jumbo"), _jp[3]
docs["TTDA/jumbo/2000-02-05"] = {"doc": "JU1", "title": "Jumbo Crossword 269", "page": 38, "records": ["R"], "kind": "jumbo",
                                 "matcher": gale_docs.MATCHER["jumbo"]}
assert [r[:2] for r in gf.plan(set(), 0)].count(("TTDA", D(2000, 2, 5))) == 1
assert ("TTDA", D(2000, 2, 5)) not in [r[:2] for r in gf.plan({"JU1"}, 0)], "a Jumbo page got is left out"
del docs["TTDA/jumbo/2000-02-05"]
assert gf.fetched_dir("TTDA", "jumbo", D(2000, 2, 5)) == gf.TIMES_JUMBO_DIR
gale_jumbo.wanted = lambda: []
gale_jumbo.solution_days = lambda: [D(2000, 2, 12)]
_sp = [r for r in gf.plan(set(), 0) if r[3:] == (None, False, "jumbo-solution")]
assert [r[:2] for r in _sp] == [("TTDA", D(2000, 2, 12))], _sp
assert gf.key("TTDA", D(2000, 2, 12), kind="jumbo-solution") == "TTDA/jumbo-solution/2000-02-12"
assert gf.fetched_dir("TTDA", "jumbo-solution", D(2000, 2, 12)) == gf.TIMES_JUMBO_SOLUTIONS_DIR
assert gf.TIMES_JUMBO_SOLUTIONS_DIR.endswith("/TimesJumbo/Solutions") and gf.TIMES_JUMBO_SOLUTIONS_DIR != gf.TIMES_JUMBO_DIR
import downloads
assert str(downloads.TIMES_JUMBO_SOLUTIONS).endswith("TimesJumbo/Solutions")
gale_jumbo.solution_days = lambda: []
gale_inbox.wanted = lambda: [(D(2001, 1, 2) - datetime.timedelta(days=i), "no-scan") for i in range(gf.REPLAN)]
assert ("INDA", D(2016, 12, 25), None) in gf.plan(set(), 0), "Sundays do not wait for the Times"
gale_inbox.wanted = lambda: [(D(2001, 1, 2), "no-scan")]
gale_inbox.sunday_wanted = lambda prod: []
gale_inbox.wanted = lambda: [(D(2001, 1, 2) - datetime.timedelta(days=i), "no-scan") for i in range(gf.REPLAN)]
assert {r[0] for r in gf.plan(set(), 0)} == {"TTDA"}, "other papers wait while the Times has a plan's worth"
# --only: no other product's row, and none counts toward REPLAN, so the named
# paper's own backlog is not hidden behind rows that are left out.
assert gf.plan(set(), 0, {"TGRH"}) == [("TGRH", D(2000, 1, 4), None)], gf.plan(set(), 0, {"TGRH"})
# main hands it to every plan of the run, not only the first; a reload keeps it.
_kept = (gf.run, gf.plan, gf.learned, gf.in_window, gf.gale_docs.compact, os.environ.get("CT_AUTO_RELOAD"), gf.planned)
_asked = []


def _run(*a, **kw):
    kw["planner"]()
    kw["planner"]()
    return 0, "stub"


gf.run, gf.planned = _run, lambda skip=0, only=None: _asked.append(only) or (set(), [])
gf.learned, gf.in_window, gf.gale_docs.compact = lambda *a: (None, 3600), lambda *a: (0, 0), lambda *a: False
os.environ["CT_AUTO_RELOAD"] = "0"
assert gf.main(["--only", "TGRH"]) == 0 and _asked == [{"TGRH"}, {"TGRH"}], _asked
gf.run, gf.plan, gf.learned, gf.in_window, gf.gale_docs.compact = _kept[:5]
gf.planned = _kept[6]
os.environ.pop("CT_AUTO_RELOAD") if _kept[5] is None else os.environ.update(CT_AUTO_RELOAD=_kept[5])


def shell_runs(*flags):
    """What tools/gale_fetch.sh asks of tools/gale_fetch.py when its first run ends to be reloaded (rc 75), and the exit status."""
    import subprocess
    with tempfile.TemporaryDirectory() as tmp:
        tree, bin_ = Path(tmp) / "tree", Path(tmp) / "bin"
        (tree / "tools").mkdir(parents=True)
        bin_.mkdir()
        shutil.copy("gale_fetch.sh", tree / "tools")
        (tree / "tools" / "nightly_worktree.sh").write_text("")
        (bin_ / "git").write_text("#!/bin/sh\nexit 0\n")
        (bin_ / "python3").write_text(f"""#!/bin/sh
[ "$1" = tools/gale_fetch.py ] || exit 0
echo "$*" >> {tmp}/runs
[ "$(wc -l < {tmp}/runs)" -gt 1 ] || exit 75
exit 3
""")
        for f in bin_.iterdir():
            f.chmod(0o755)
        done = subprocess.run(["bash", "tools/gale_fetch.sh", *flags], cwd=tree, capture_output=True, text=True, timeout=60,
                              env={**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}"})
        return (Path(tmp) / "runs").read_text().splitlines(), done.returncode


assert shell_runs("--only", "TGRH") == (["tools/gale_fetch.py --only TGRH"] * 2, 3), "a reload drops the flags"
# The Listener's rows come after the Times' and before the other papers',
# each with its number and whether it is the report; a report is cached
# under its own key, and one got is left out.
gale_inbox.wanted = lambda: [(D(2001, 1, 2), "no-scan")]
gale_listener.wanted = lambda: [(D(1955, 6, 2), 1309, False), (D(1955, 6, 2), 1309, True)]
rep_e = {"doc": "GM9", "title": "Report on Crossword No. 1,309", "page": 40, "records": ["R"], "day": "1955-06-16",
         "matcher": gale_docs.MATCHER["LSNR"]}
docs["LSNR/report/1309"] = rep_e
assert gf.plan(set(), 0) == [("TTDA", D(2001, 1, 2), None), ("LSNR", D(1955, 6, 2), None, 1309, False),
                             ("LSNR", D(1955, 6, 2), rep_e, 1309, True), ("TGRH", D(2000, 1, 4), None),
                             ("FTHA", D(2010, 1, 4), {"doc": "HS1"})], gf.plan(set(), 0)
assert ("LSNR", D(1955, 6, 2), rep_e, 1309, True) not in gf.plan({"GM9"}, 0)
gale_listener.wanted = lambda: []
# A fetched page staged for a date is passed, unless an older matcher
# picked it (gale_docs.stale): then it is looked up again, and fetched over
# when the new pick is another document.
day = D(2006, 5, 23)
gale_inbox.wanted = lambda: [(day, "no-scan")]
gale_inbox.staged_matches = lambda: {day: [{"how": "fetched", "docId": "IF1"}]}
gale_inbox.other_wanted = lambda prod: []
times = lambda got: gf.plan(got, 0)
docs["TTDA/2006-05-23"] = {"doc": "IF1", "title": "Crossword Today's Weather", "page": 2}
assert times({"IF1"}) == [("TTDA", day, None)], times({"IF1"})
docs["TTDA/2006-05-23"] = {"doc": "IF2", "title": "The Times Crossword 23,296", "page": 87,
                           "matcher": gale_docs.MATCHER["TTDA"]}
assert times({"IF1"}) == [("TTDA", day, docs["TTDA/2006-05-23"])], times({"IF1"})
docs["TTDA/2006-05-23"] = {"doc": "IF1", "title": "The Times Crossword 23,296", "page": 87}
assert times({"IF1"}) == [], "the cryptic, fetched, is passed"
# The Saturday Times' Listener articles (1991-03-23 to 2014): their own kind,
# keyed apart from the daily crossword's, never superseding it, after the
# magazine Listener's rows and before the other papers'.
gf.times_listener_days = saved_tld
gale_inbox.wanted = lambda: []
days = gf.times_listener_days({})
assert days[0] == D(1991, 3, 23) and days[-1] <= D(2014, 12, 31) and all(d.weekday() == 5 for d in days)
assert len(days) == 1241, len(days)
assert gf.times_listener_days({"TTDA/1991-03-23": {"why": "Gale has no issue that day"}})[0] == D(1991, 3, 30)
assert gf.key("TTDA", D(2006, 8, 12), kind="listener") == "TTDA/listener/2006-08-12" != gf.key("TTDA", D(2006, 8, 12))
assert gf.want("TTDA", D(2006, 8, 12), {}, set(), kind="listener") == [("TTDA", D(2006, 8, 12), None, None, False, "listener")]
le = {"doc": "IF0000000194", "title": "The Listener Crossword 3890", "page": 70, "records": ["R"], "kind": "listener",
      "matcher": gale_docs.MATCHER["listener"]}
assert gf.want("TTDA", D(2006, 8, 12), {"TTDA/listener/2006-08-12": le}, set(), kind="listener") == \
    [("TTDA", D(2006, 8, 12), le, None, False, "listener")]
assert gf.want("TTDA", D(2006, 8, 12), {"TTDA/listener/2006-08-12": le}, {"IF0000000194"}, kind="listener") == []
# the daily page of that date is a different row, and a Listener entry does not make it superseded
assert gf.want("TTDA", D(2006, 8, 12), {"TTDA/listener/2006-08-12": le}, set()) == [("TTDA", D(2006, 8, 12), None)]
assert not gf.superseded(D(2006, 8, 12), [{"how": "fetched", "docId": "IF0000000194"}], {"TTDA/listener/2006-08-12": le})
plan_all = gf.plan(set(), 0)
tl = [r for r in plan_all if r[2:] and r[-1] == "listener"]
assert len(tl) == len(days) and {r[0] for r in tl} == {"TTDA"}, len(tl)
gale_listener.wanted = lambda: [(D(1955, 6, 2), 1309, False)]
gale_inbox.other_wanted = lambda prod: [D(2000, 1, 4)] if prod == "TGRH" else []
# Other papers come only while the plan has fewer than REPLAN rows, so give the
# Saturday list a few rows (the full 1241 would fill the plan and leave no TGRH).
gf.times_listener_days = lambda docs: days[:3]
order = [r[0] if not r[3:] or r[-1] != "listener" else "TTL" for r in gf.plan(set(), 0)]
gf.times_listener_days = saved_tld
assert order[0] == "LSNR" and order.index("TTL") < order.index("TGRH"), order[:3]
gale_listener.wanted = lambda: []
# its Fetched folder is its own, and file_page only keeps it (no edition, no magazine layout)
assert gf.fetched_dir("TTDA", "listener") == f"{gf.GALE_ROOT}/Listener/Times/Fetched" != gf.fetched_dir("TTDA")
kept = []
real_put, real_ssh = gf.put, gf.ssh
gf.put = lambda body, name, folder=gf.FETCHED_DIR: kept.append((name, folder))
gale_inbox_lay = gale_inbox.lay_out_fetched
gale_inbox.lay_out_fetched = lambda *a, **k: kept.append("laid out")
gf.file_page(b"%PDF", "TTDA", D(2006, 8, 12), "IF0000000194", le)
assert kept == [("GALE_IF0000000194.pdf", f"{gf.GALE_ROOT}/Listener/Times/Fetched")], kept
# A Times page asked for by number on an unfiled Listener's day is the Listener reader's too; another puzzle's is not.
_index, _filed = gale_listener.index, gale_listener.filed_numbers
gale_listener.index = lambda *a, **k: [{"number": 3389, "title": "Waterstone's", "date": D(1996, 12, 21)}]
gale_listener.filed_numbers = lambda *a: set()
_asked = {"asked": 59, "title": "Crossword", "page": 59}
assert gf.for_listener("TTDA", D(1996, 12, 21), _asked)
assert gf.for_listener("TTDA", D(1996, 12, 21), {**_asked, "title": "Listener Crossword No 3389"})
assert not gf.for_listener("TTDA", D(1996, 12, 21), {**_asked, "title": "The Times Crossword No 20,357"})
assert not gf.for_listener("TTDA", D(1996, 12, 21), {**_asked, "title": "Christmas Jumbo Crossword"})
assert not gf.for_listener("TTDA", D(1996, 12, 23), _asked) and not gf.for_listener("TGRH", D(1996, 12, 21), _asked)
assert not gf.for_listener("TTDA", D(1996, 12, 21), {"title": "Crossword"})
kept.clear()
gf.file_page(b"%PDF", "TTDA", D(1996, 12, 21), "IF0502196944", _asked)
assert kept == [("GALE_IF0502196944.pdf", gf.FETCHED_DIR), ("GALE_IF0502196944.pdf", gf.TIMES_LISTENER_DIR), "laid out"], kept
gale_listener.filed_numbers = lambda *a: {3389}
assert not gf.for_listener("TTDA", D(1996, 12, 21), _asked)
gale_listener.index, gale_listener.filed_numbers = _index, _filed
gf.put, gale_inbox.lay_out_fetched = real_put, gale_inbox_lay
# The solution editions of unanswered puzzles come ahead of the Times' backlog and every generic row,
# whether or not that date's own puzzle is filed; a date in `got` or known absent is left out.
gale_solutions.wanted = lambda docs=None, prods=None: [("TGRH", D(1970, 6, 20)), ("FTHA", D(2003, 5, 26)), ("TGRH", D(1970, 6, 27))]
docs["TGRH/1970-06-27"] = {"why": gale_docs.NO_CROSSWORD, "guessed": True, "matcher": gale_docs.MATCHER["TGRH"]}
docs["FTHA/2003-05-26"] = {"doc": "HS2", "matcher": gale_docs.MATCHER["FTHA"]}
_sol = gf.plan(set(), 0)
assert _sol[:2] == [("TGRH", D(1970, 6, 20), None), ("FTHA", D(2003, 5, 26), docs["FTHA/2003-05-26"])], _sol[:3]
assert ("TGRH", D(1970, 6, 27), None) not in _sol
assert ("FTHA", D(2003, 5, 26), docs["FTHA/2003-05-26"]) not in gf.plan({"HS2"}, 0)
# A miss from before the page guess is asked again for a solution, and by no other plan.
_old = {"TGRH/1970-06-27": {"why": gale_docs.NO_CROSSWORD, "matcher": gale_docs.MATCHER["TGRH"]}}
assert gf.want("TGRH", D(1970, 6, 27), _old, set()) == []
assert gf.want("TGRH", D(1970, 6, 27), _old, set(), guess=True) == [("TGRH", D(1970, 6, 27), None)]
# A miss with pages of its issue never previewed is asked again, once; a Telegraph weekday's goes by the page guess.
_miss = {"why": gale_docs.NO_CROSSWORD, "guessed": True, "matcher": gale_docs.MATCHER["STHA"]}
assert gf.want("STHA", D(1964, 7, 5), {"STHA/1964-07-05": _miss}, set()) == [("STHA", D(1964, 7, 5), None)]
assert gf.want("STHA", D(1964, 7, 5), {"STHA/1964-07-05": {**_miss, "previewed": [30], "whole": True}}, set()) == []
assert gf.want("STHA", D(1964, 7, 5), {"STHA/1964-07-05": {**_miss, "previewed": [30]}}, set()) == [("STHA", D(1964, 7, 5), None)]
# --solutions narrows them to one product or period.
assert [r[:2] for r in gf.solution_rows(set(), docs, {"TGRH"})] == [("TGRH", D(1970, 6, 20))]
assert [r[:2] for r in gf.solution_rows(set(), docs, None, (2003, 2003))] == [("FTHA", D(2003, 5, 26))]
gale_solutions.wanted = lambda docs=None, prods=None: []
for k, v in saved.items():
    setattr(gale_inbox, k, v)
gale_listener.wanted = saved_wanted

# 11. A Listener row is looked up with its number (a report by lookup_report)
#     and fetched from the issue its entry names: a report's from its own
#     issue, two weeks after its puzzle's.
clock, starts, stored, kw = harness(n_rows=0)
lday = D(1955, 6, 2)
asked, urls, kept = [], [], []
kw["plan_of"] = lambda g: [r for r in [("LSNR", lday, None, 1309, False), ("LSNR", lday, None, 1309, True)]
                           if not ({"GM1", "GM2"} <= g)]
kw["lookup_of"] = lambda prod, day, number, report: asked.append((prod, day, number, report)) or (
    {"doc": "GM2", "title": "Report on Crossword No. 1,309", "page": 40, "records": ["R"], "day": "1955-06-16"}
    if report else {"doc": "GM1", "title": "Crossword No. 1,309", "page": 42, "records": ["R"]})
kw["fetch"] = lambda url: urls.append(url) or PDF
kw["text_of"] = lambda body: "GM1 GM2"
kw["store"] = lambda body, prod, day, doc, e: kept.append((prod, day, doc))
n, _ = gf.run(limit=2, **kw)
assert asked == [("LSNR", lday, 1309, False), ("LSNR", lday, 1309, True)], asked
assert kept == [("LSNR", lday, "GM1"), ("LSNR", D(1955, 6, 16), "GM2")], kept
cites = [urllib.parse.unquote(urllib.parse.unquote(u)) for u in urls]
assert "Listener, 16 June 1955" in cites[1] and "Listener, 2 June 1955" in cites[0], cites
assert gf.key("LSNR", lday, 1309, True) == "LSNR/report/1309" and gf.key("LSNR", lday) == "LSNR/1955-06-02"
req = Path(tempfile.mkdtemp()) / "requests.txt"
lsnr = req.parent / "lsnr.txt"
lsnr.write_text("!LSNR/1931-10-14 XXXX/1931-10-15")
assert gf.requested_rows(lsnr) == gf.urgent_rows(lsnr) == [("LSNR", D(1931, 10, 14))], gf.requested_rows(lsnr)
assert gf.requested_days(req) == []
req.write_text("1981-06-20 bad 1930-04-18\n1981-06-20\n")
assert gf.requested_days(req) == [D(1981, 6, 20), D(1930, 4, 18)], gf.requested_days(req)
req.write_text("1981-06-20 INDA/1995-01-01 NOPE/1995-01-08 INDA/bad 1930-04-18\n")
kinds = req.with_name("kinds.txt")
kinds.write_text("!INDA/inda-prize/1997-03-09 INDA/nothing/1997-03-09 !TTDA/listener/1994-11-26")
assert gf.requested_rows(kinds) == gf.urgent_rows(kinds) == [("INDA", D(1997, 3, 9), "inda-prize"),
                                                             ("TTDA", D(1994, 11, 26), "listener")], gf.requested_rows(kinds)
assert gf.requested_rows(req) == [("TTDA", D(1981, 6, 20)), ("INDA", D(1995, 1, 1)), ("TTDA", D(1930, 4, 18))], gf.requested_rows(req)
assert gf.requested_days(req) == [D(1981, 6, 20), D(1930, 4, 18)]
# The rows come from a planning process, asked with this run's own --skip and --only; one that fails is planned here.
import pickle
asked = []


def planning(cmd, check, timeout, began):
    asked.append(cmd[2:3] + cmd[4:])
    Path(cmd[3]).write_bytes(pickle.dumps(({"A1"}, [("INDA", datetime.date(1995, 1, 1), None)])))


assert gf.planned(2, {"TGRH", "INDA"}, run=planning) == ({"A1"}, [("INDA", datetime.date(1995, 1, 1), None)])
assert asked == [["--plan-to", "--skip", "2", "--only", "INDA,TGRH"]], asked


def killed(cmd, check, timeout, began):
    raise gf.subprocess.CalledProcessError(-9, cmd)


saved_now, said = gf.plan_now, []
gf.plan_now = lambda skip, only: ("here", skip, only)
assert gf.planned(0, None, log=said.append, run=killed) == ("here", 0, None) and "CalledProcessError" in said[0], said
gf.plan_now = saved_now
# run() takes its documents and rows from a planner when it has one, and passes over a row already got.
c = Clock()
got_rows = [({"A1"}, [("TTDA", datetime.date(1995, 1, 2), {"doc": "a1"})])]
n, why = gf.run(None, False, pacer=pacer(c), fetch=None, store=lambda *a: None, planner=lambda: got_rows.pop() if got_rows else (set(), []),
                log=lambda *a: None, fetched=tmp / "none.json", limits=limits_file(), tell=lambda t: None, broken=tmp / "nb.json")
assert n == 0 and "no row to fetch" in why and not got_rows, (n, why)
hold = req.parent / "holds.txt"
assert gf.held_products(hold) == set()
hold.write_text("INDA  # reader not ready\n# FTHA\n")
assert gf.held_products(hold) == {"INDA"}, gf.held_products(hold)

# 12. A page with no grid: the scans round it, then the other candidate
#     articles' pages and theirs, each fetched once, the first with a grid kept.
class Pages:
    def issues(self, prod, day):
        return [{"date": f"1{day:%Y%m%d}"}]

    def issue(self, prod, i):
        return {"pageDocuments": [{"pageNumber": str(p), "mediaRecordId": f"R{p}"} for p in range(1, 80)]}


sun = D(1969, 7, 6)
first = {"doc": "FP1", "title": "Daphne Du Maurier Crossword Competition", "page": 55, "records": ["R55"],
         "others": [{"doc": "FP2", "title": "Crossword", "page": 64, "records": ["R64"]}]}
scans = list(gf.grid_scans("STHA", sun, first, Pages()))
got_pages = [e["records"][0] for e in scans]
assert got_pages[:7] == ["R54", "R56", "R53", "R57", "R52", "R58", "R64"], got_pages
near = scans[6]
assert (near["doc"], near["page"], "others" in near) == ("FP2", 64, False), near
assert near["how"].startswith("candidate 2 of 2 (Crossword)"), near["how"]
got_pages = [e["records"][0] for e in gf.grid_scans(
    "STHA", sun, {**first, "others": [{**first["others"][0], "records": ["R56"], "page": 56}]}, Pages())]
assert got_pages.count("R56") == 1, got_pages
# A guessed Telegraph page: every candidate's own page first, then only the even pages round each.
guess = {"doc": "G1", "title": "Crossword", "page": 16, "records": ["R16"], "how": "page guess",
         "others": [{"doc": "G2", "title": "Crossword", "page": 20, "records": ["R20"], "how": "page guess"}]}
got_pages = [e["records"][0] for e in gf.grid_scans("TGRH", D(1937, 3, 6), guess, Pages())]
assert got_pages == ["R20", "R14", "R18", "R22"], got_pages

# 13. have_docs: a document fetched with no grid found by an older matcher is
#     not got (it is fetched again); by the current matcher, or with a grid, it is.
saved = gf.media_manifest.rows, gf.FETCHED, gale_inbox.SET_ASIDE
gf.FETCHED, gale_inbox.SET_ASIDE = tmp / "none.json", tmp / "none-aside.json"
cur = gf.gale_docs.MATCHER["STHA"]
gale_inbox._EDITIONS_MEMO.clear()  # read once a process
gf.media_manifest.rows = lambda name: [
    {"edition": "S/1975-03-16", "sources": [{"docId": "FP0000000010", "grid": True}]},
    {"edition": "S/1975-03-16", "sources": [{"docId": "FP0000000010", "lattice": False}]},
    {"edition": "S/1969-07-06", "sources": [{"docId": "FP0000000020", "lattice": False, "prod": "STHA", "matcher": cur}]},
    {"edition": "S/1980-11-30", "sources": [{"docId": "FP0000000030", "lattice": True, "prod": "STHA", "matcher": cur - 1}]},
    {"edition": "S/1983-12-04", "sources": [{"docId": "FP0000000040", "lattice": False, "prod": "STHA", "matcher": cur - 1}]},
    {"edition": "S/1983-12-04", "sources": [{"docId": "FP0000000041", "lattice": True, "prod": "STHA", "matcher": cur}]}]
assert gf.have_docs() == {"FP0000000020", "FP0000000030", "FP0000000040", "FP0000000041"}, gf.have_docs()
gf.media_manifest.rows, gf.FETCHED, gale_inbox.SET_ASIDE = saved
gale_inbox._EDITIONS_MEMO.clear()
# 14. plan_now reads of each edition only the keys it uses, and of --only's products only their own lists:
#     the rows and their order are those of a plan of every product read whole, cut to --only.
_cur = gf.gale_docs.MATCHER
_sources = lambda **s: [{"date": "x", "grid": True, "page": 3, "how_page": "y", "file": f"GALE_{s['docId']}.pdf", **s}]
_history = [{"at": 1.0, "files": "h", **r} for r in (
    {"edition": "GaleTimes2001UKEnglish/2001-01-02", "sources": _sources(docId="IF01", how=gale_inbox.FETCHED_HOW)},
    {"edition": "GaleTimes2001UKEnglish/2001-01-03", "sources": _sources(docId="IF02", how="hand")},
    {"edition": "GaleTelegraph2000UKEnglish/2000-01-04",
     "sources": _sources(docId="GM01", cited="How to Crack the Cryptic Crossword")},
    {"edition": "GaleTelegraph2000UKEnglish/2000-01-05", "sources": None},
    {"edition": "GaleTelegraph2000UKEnglish/2000-01-06", "sources": []},
    {"edition": "GaleFT2010UKEnglish/2010-01-04", "sources": _sources(docId="HS01", lattice=False, prod="FTHA", matcher=0)},
    {"edition": "GaleFT2010UKEnglish/2010-01-05", "sources": _sources(docId="HS02", lattice=True, prod="FTHA", matcher=0)})]
_docs = {"TTDA/2001-01-02": {"doc": "IF03", "matcher": _cur["TTDA"]}, "TTDA/2001-01-04": {"why": "Gale has no issue that day"},
         "TGRH/2000-01-04": {"doc": "GM02", "matcher": _cur["TGRH"]}, "FTHA/2010-01-04": {"doc": "HS01", "matcher": _cur["FTHA"]},
         "FTHA/2010-01-05": {"doc": "HS02", "matcher": _cur["FTHA"]}, "TGRH/1970-06-20": {"why": gale_docs.NO_CROSSWORD}}
_requests = Path(tempfile.mkdtemp()) / "requests.txt"
_requests.write_text("!TTDA/1999-02-02 TTDA/1999-02-03 !INDA/1995-01-03 TGRH/2000-01-05\n")
_stubs = [(gale_inbox, "wanted", lambda: [(D(2001, 1, n), "no-scan") for n in (2, 3, 4, 5)]),
          (gale_inbox, "aside_days", lambda: {D(2001, 1, 5): ["why"]}),
          (gale_inbox, "SET_ASIDE", tmp / "none-aside.json"), (gf, "FETCHED", tmp / "none.json"),
          (gf, "BROKEN", tmp / "none-broken.json"), (gf, "REQUESTS", _requests), (gf, "REPLAN", 10 ** 9),
          (gf.gale_docs, "load", lambda cache=None: _docs), (gale_inbox.archive_coverage, "corpus", lambda series: ({}, {})),
          (gale_solutions, "wanted", _solutions_wanted),
          (gale_solutions, "unsolved", lambda series: {"times": ["2000-12-01"], "telegraph": ["1999-12-28", "1970-06-13"],
                                                       "ftcryptic": ["2009-12-28"], "independent": ["2009-12-26"]}.get(series, [])),
          (gale_solutions, "checking", lambda series: []),
          (gale_jumbo, "solution_days", lambda: [D(2000, 2, 12)]), (gale_jumbo, "wanted", lambda: [D(2000, 2, 5)]),
          (gale_mephisto, "wanted", lambda: [D(1996, 3, 3)]), (gale_listener, "wanted", lambda: [(D(1955, 6, 2), 1309, False)]),
          (gf.media_manifest, "rows", lambda name: list(_history)), (gf.media_manifest, "each_row", lambda name: iter(_history))]
_kept = [(m, k, getattr(m, k)) for m, k, _ in _stubs]
for m, k, v in _stubs:
    setattr(m, k, v)
gale_inbox._EDITIONS_MEMO.clear()
_got = gf.have_docs()
_whole = gf.plan(_got, 0)
assert {r[0] for r in _whole} >= {"TTDA", "TGRH", "FTHA", "INDA", "STHA", "TLSH", "LSNR"}, {r[0] for r in _whole}
assert gf.plan_now(0, None) == (_got, _whole[:gf.PLAN_ROWS]) and not gale_inbox._EDITIONS_MEMO
# The urgent rows lead. One's date may come again from its paper's own backlog, and that row is cut like any other.
_urgent = gf.urgent_rows()
assert [r[:2] for r in _whole[:len(_urgent)]] == _urgent, (_whole[:3], _urgent)
gf.PLAN_ROWS, _plan_rows = len(_whole), gf.PLAN_ROWS
for only in ({"TGRH", "INDA", "FTHA", "STHA", "TLSH"}, {"TGRH"}, {"FTHA", "TTDA"}, {"LSNR"}, {"INDA"}):
    got_rows = gf.plan_now(0, only)[1]
    assert got_rows == [r for i, r in enumerate(_whole) if r[0] in only or i < len(_urgent)], (only, got_rows[:9])
gf.PLAN_ROWS = _plan_rows
for m, k, v in _kept:
    setattr(m, k, v)
gale_inbox._EDITIONS_MEMO.clear()
# With no Mac host configured, put() saves through the mounted media share, whole or not at all;
# with one, it goes over ssh.
saved_host, saved_ssh = gf.HOST, gf.ssh
sent = []
gf.ssh = lambda command, **kw: sent.append(command)
folder = str(tmp / "mount" / "Mephisto" / "Fetched")
gf.HOST = ""
gf.put(b"%PDF-body", "GALE_FP1.pdf", folder)
assert sent == [] and Path(folder, "GALE_FP1.pdf").read_bytes() == b"%PDF-body"
assert [p.name for p in Path(folder).iterdir()] == ["GALE_FP1.pdf"], "no .part left behind"
gf.put(b"%PDF-new", "GALE_FP1.pdf", folder)
assert Path(folder, "GALE_FP1.pdf").read_bytes() == b"%PDF-new"
gf.HOST = "someone@mac"
gf.put(b"x", "GALE_FP2.pdf", folder)
assert len(sent) == 1 and "GALE_FP2.pdf" in sent[0] and not Path(folder, "GALE_FP2.pdf").exists()
gf.HOST, gf.ssh = saved_host, saved_ssh

# --lookups-only: the dates a matcher older than now found no crossword in are
# looked up, one that now has a find downloads nothing, and it ends.
miss = {"why": gf.gale_docs.NO_CROSSWORD, "matcher": 9}
docs = {"TGRH/1939-12-28": miss, "TGRH/1940-01-03": miss, "TGRH/1940-01-04": {**miss, "matcher": 10},
        "TGRH/1940-01-05": {"why": "Gale has no issue that day", "matcher": 9},
        "TGRH/1940-01-06": {"doc": "IO1", "title": "Crossword", "matcher": 9}, "TTDA/1940-01-03": {**miss, "matcher": 1}}
todo = [(p, d.isoformat()) for p, d, _ in gf.miss_rows("TGRH", docs)]
assert todo == [("TGRH", "1939-12-28"), ("TGRH", "1940-01-03")], todo
clock, starts, stored, kw = harness()


def look(prod, day):
    docs[f"{prod}/{day.isoformat()}"] = {"doc": "IO2", "title": "No. 4,428", "matcher": 10}
    return docs[f"{prod}/{day.isoformat()}"]


kw.update(lookup_of=look, plan_of=lambda g: gf.miss_rows("TGRH", docs), got_of=set, lookups_only=True)
n, why = gf.run(**kw)
assert (n, why, starts, stored) == (2, "no stale miss left", [], []), (n, why, starts, stored)

# A TGRH page is staged here, never put on the Mac: its folder whole, with the
# PDF and a manifest of every other file; a second page of a date gets its own.
import hashlib
import gale_inbox, ocr_remote
stage = gf.TGRH_STAGING = tmp / "staging"
assert gf.staged_docs() == set() and gf.staged_bytes() == 0
saved = gf.put, gale_inbox.note_edition, ocr_remote.call
gf.put = gale_inbox.note_edition = lambda *a, **k: (_ for _ in ()).throw(AssertionError("wrote past staging"))
ocr_remote.call = lambda name, data: ({"pages": [{"found": True, "lattice": True, "width": 4, "height": 5, "bytes": 3}]},
                                      b"jpg")
day = datetime.date(1939, 12, 28)
for doc in ("IO0708474344", "IO0708474345"):
    gf.file_page(PDF, "TGRH", day, doc, {"doc": doc, "title": "No. 4,428", "page": 10})
gf.put, gale_inbox.note_edition, ocr_remote.call = saved
folder = stage / "GaleTelegraph1939UKEnglish" / "1939-12-28"
files = json.loads((folder / "manifest.json").read_text())["files"]
assert sorted(f["name"] for f in files) + ["manifest.json"] == sorted(p.name for p in folder.iterdir() if p.name != "manifest.json") + ["manifest.json"]
assert {"GALE_IO0708474344.pdf", "leaf_0000.jpg", "pages.json"} <= {f["name"] for f in files}
for f in files:
    body = (folder / f["name"]).read_bytes()
    assert (f["size"], f["sha256"]) == (len(body), hashlib.sha256(body).hexdigest()), f
assert sorted(p.name for p in folder.parent.iterdir()) == ["1939-12-28", "1939-12-28~IO0708474345"]
assert gf.staged_docs() == {"IO0708474344", "IO0708474345"} and gf.staged_bytes() > 2 * len(PDF)
(stage / gf.RECEIVED).write_text("IO0700000001\n")
assert "IO0700000001" in gf.staged_docs()

# While staging holds STAGING_MAX, no TGRH page is downloaded; once it drops, it is.
clock, starts, stored, kw = harness(n_rows=1)
kw["plan_of"] = lambda g: [("TGRH", d, e) for d, e in rows(1) if e["doc"] not in g]
saved_max, gf.STAGING_MAX = gf.STAGING_MAX, 100
(stage / "blob").write_bytes(b"x" * 200)
for p in stage.glob("*/*/*"):
    p.unlink()


def drain(s):
    assert not starts, "downloaded while staging was full"
    (stage / "blob").unlink(missing_ok=True)


kw["pacer"] = gf.Pacer(clock=clock, sleep=drain, rand=random.Random(1))
n, _ = gf.run(limit=1, **kw)
assert n == 1 and len(starts) == 1
gf.STAGING_MAX = saved_max
print("test_gale_fetch: ok")
