#!/usr/bin/env python3
"""tools/source_discovery.py and tools/source_probes.py against a fake transport: no network.

Era skips, recheck due-ness after a restart, a blocked host's stop, a robots ban, the judges on fixture
pages, the one-run lock, and found.json to a coverage claim.
"""
import datetime
import json
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import source_discovery as sd
import source_probes as sp

UTC = datetime.timezone.utc
NOW = datetime.datetime(2026, 12, 12, 3, 0, tzinfo=UTC)
sp.known_identifiers = lambda: {"old-item"}
sp.group_title = lambda title: (title or "").startswith("The Guardian")


def fail(msg):
    print("FAIL", msg)
    sys.exit(1)


def check(cond, msg):
    if not cond:
        fail(msg)


class Fake:
    """get(url) answers from `pages` (a status 200 body by substring) and records the asks."""

    def __init__(self, pages=None, blocked=(), robots=""):
        self.pages, self.blocked, self.robots, self.asked, self.searched = pages or {}, blocked, robots, [], []

    def get(self, url):
        if url.endswith("/robots.txt"):
            return sp.Reply(200, self.robots)
        self.asked.append(url)
        if any(b in url for b in self.blocked):
            raise sp.Blocked("HTTP 403")
        for needle, body in self.pages.items():
            if needle in url:
                return sp.Reply(200, body)
        return sp.Reply(404, "")

    def search(self, query):
        self.searched.append(query)
        return sp.Reply(200, "")


def ia_page(*items):
    return json.dumps({"response": {"docs": [{"identifier": i, "date": d, "title": t} for i, d, t in items]}})


T1990 = sp.Target("cryptic", "1990-01-01", "1990-12-31", "dates", ("1990-01-01", "1990-12-31"))
T1950 = sp.Target("cryptic", "1950-01-07", "1950-12-30", "dates", ("1950-01-07", "1950-12-30"))
ia = [p for p in sp.PROBES if p.name == "ia_new_items"]
play = [p for p in sp.PROBES if p.name == "wayback_guardian_play"]

# ---- targets: a run is cut into a calendar year or a 100-number block ----------------------------------
check(sd.cut_run("dates", "1949-06-01", "1951-02-03") == [("1949-06-01", "1949-12-31"), ("1950-01-01", "1950-12-31"),
                                                          ("1951-01-01", "1951-02-03")], "date blocks")
check(sd.cut_run("numbers", 1250, 1420) == [(1250, 1299), (1300, 1399), (1400, 1420)], "number blocks")
with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    (d / "no_source.json").write_text(json.dumps({
        "listener": {"unit": "numbers", "count": 90, "runs": [[3100, 3190]], "dates": [["1990-01-01", "1991-06-01"]]},
        "cryptic": {"unit": "dates", "count": 3, "runs": [["1990-01-02", "1991-01-05"]]}}))
    tg = sd.targets(d / "no_source.json")
    check([t.series for t in tg] == ["listener", "listener", "cryptic", "cryptic"] or tg[0].series == "listener", tg)
    check(any(t.series == "listener" and t.first == 3100 and t.dates[0] == "1990-01-01" for t in tg), tg)
    check(any(t.series == "cryptic" and t.first == "1991-01-01" and t.last == "1991-01-05" for t in tg), tg)
    check(sd.targets(d / "missing.json") == [], "a missing input is no targets")

# ---- the era: a source outside the target's years is never asked, and recorded once --------------------
with tempfile.TemporaryDirectory() as d:
    state = Path(d)
    fake = Fake()
    sd.run(state, fake, [T1950], probes=play, now=NOW)
    check(not [u for u in fake.asked if "web.archive.org/web/" in u], f"era skip asked {fake.asked}")
    rows = sd.load_ledger(state)
    check(any(r["status"] == "out-of-era" for r in rows.values()), "out-of-era row recorded")
    n = len((state / sd.LEDGER).read_text().splitlines())
    sd.run(state, fake, [T1950], probes=play, now=NOW + datetime.timedelta(days=400))
    check(len((state / sd.LEDGER).read_text().splitlines()) == n, "an out-of-era skip is recorded once")

# ---- a hit goes to found.json; a restart runs only what is due ----------------------------------------------
with tempfile.TemporaryDirectory() as d:
    state = Path(d)
    woke = []
    fake = Fake({"advancedsearch": ia_page(("TheGuardian1990-03-01", "1990-03-01T00:00:00Z", "The Guardian , 1990-03-01"),
                                           ("old-item", "1990-01-01", "The Guardian , 1990-01-01"))})
    out = sd.run(state, fake, [T1990], probes=ia, now=NOW, wake=woke.append)
    check(out["hits"] and len(woke) == 1, f"hit and one wake: {out}")
    found = json.loads((state / "found.json").read_text())["rows"]
    check(found[0]["keys"] == ["1990-03-01"] and found[0]["handoff"] == "ia-editions", found)
    ledger = sd.load_ledger(state)
    hit = next(r for r in ledger.values() if r["status"] == "hit")
    check(hit["next_at"] is None, "a hit is never asked again")
    before = len(fake.asked)
    out = sd.run(state, fake, [T1990], probes=ia, now=NOW + datetime.timedelta(days=5), wake=woke.append)
    check(len(fake.asked) == before and len(woke) == 1, "a restart asks nothing that is not due, no second wake")

# ---- a miss is asked again after its recheck, not before; a bumped version is due at once ---------------------
with tempfile.TemporaryDirectory() as d:
    state = Path(d)
    fake = Fake({"advancedsearch": ia_page(("old-item", "1990-01-01", "The Guardian , 1990-01-01"))})
    sd.run(state, fake, [T1990], probes=ia, now=NOW)
    first = len(fake.asked)
    sd.run(state, fake, [T1990], probes=ia, now=NOW + datetime.timedelta(days=29))
    check(len(fake.asked) == first, "a miss stands for its recheck_days (30)")
    sd.run(state, fake, [T1990], probes=ia, now=NOW + datetime.timedelta(days=31))
    check(len(fake.asked) > first, "a miss is asked again once its recheck has passed")
    again = len(fake.asked)
    bumped = [p._replace(v=2) for p in ia]
    sd.run(state, fake, [T1990], probes=bumped, now=NOW + datetime.timedelta(days=31))
    check(len(fake.asked) > again, "a probe's new version is due at once")
    pr = ia[0]
    check(sd.next_at(30, "error", NOW, None) == sd.now_iso(NOW + datetime.timedelta(days=1)), "error: 1 day")
    check(sd.next_at(30, "blocked", NOW, {"blocks": 9}) == sd.now_iso(NOW + datetime.timedelta(days=30)), "blocked caps at 30")
    check(sd.next_at(30, "blocked", NOW, {"blocks": 1}) == sd.now_iso(NOW + datetime.timedelta(days=4)), "blocked doubles")
    check(sd.next_at(30, "out-of-era", NOW, None) is None and pr.v == 1, "out-of-era never")

# ---- a blocked host stops being asked in the run, and the block is a ledger fact ------------------------------
with tempfile.TemporaryDirectory() as d:
    state = Path(d)
    two = [sp.Target("cryptic", "1990-01-01", "1990-12-31", "dates", ("1990-01-01", "1990-12-31")),
           sp.Target("listener", "3100", "3199", "numbers", ("1990-01-01", "1991-12-31"))]
    two = [two[0], two[1]._replace(first=3100, last=3199)]
    fake = Fake(blocked=("advancedsearch",))
    out = sd.run(state, fake, two, probes=ia, now=NOW)
    check(len([u for u in fake.asked if "advancedsearch" in u]) == 1, f"one ask to a blocked host: {fake.asked}")
    rows = [r for r in sd.load_ledger(state).values() if r["status"] == "blocked"]
    check(len(rows) == 1 and rows[0]["next_at"], rows)

# ---- robots.txt: a host that bans us is not asked ------------------------------------------------------------------
with tempfile.TemporaryDirectory() as d:
    state = Path(d)
    fake = Fake({"advancedsearch": ia_page()}, robots="User-agent: *\nDisallow: /\n")
    sd.run(state, fake, [T1990], probes=ia, now=NOW)
    check(not [u for u in fake.asked if "advancedsearch" in u], "robots ban respected")
    rows = list(sd.load_ledger(state).values())
    check(any(r["probe"] == "robots" and r["status"] == "blocked" for r in rows), "ban recorded")

# ---- one run at a time ----------------------------------------------------------------------------------------------
with tempfile.TemporaryDirectory() as d:
    import fcntl
    state = Path(d)
    held = open(state / "lock", "a+")
    fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
    check(sd.run(state, Fake(), [T1990], probes=ia, now=NOW) is None, "a second run exits when the lock is held")
    held.close()

# ---- seeds: paywalled leads and the ruled-out sources are written once ----------------------------------------------
with tempfile.TemporaryDirectory() as d:
    state = Path(d)
    sd.run(state, Fake(), [], probes=[], now=NOW)
    sd.run(state, Fake(), [], probes=[], now=NOW)
    rows = list(sd.load_ledger(state).values())
    check(sum(r["status"] == "paywalled" for r in rows) == len(sp.PAYWALLED), "paywalled seeds once")
    check(sum(r["probe"] == "ruled-out" for r in rows) == len(sp.SEEDED_MISSES), "ruled-out seeds once")
    check(len((state / sd.LEADS).read_text().splitlines()) == len(sp.PAYWALLED), "paywalled leads once")

# ---- the judges on fixture pages -------------------------------------------------------------------------------------
probe = ia[0]
v = probe.judge(probe, T1990, sp.Ask("q", "u", "http"),
                sp.Reply(200, ia_page(("Other1990", "1990-05-05", "Some Unrelated Magazine"))))
check(v.status == "miss", v)
v = probe.judge(probe, sp.Target("listener", 3100, 3199, "numbers", ("1990-01-01", "1991-12-31")), sp.Ask("q", "u", "http"),
                sp.Reply(200, ia_page(("Listener-3105", "1990-02-02", "Listener 3105"))))
check(v.status == "candidate" and not v.keys, f"a numbered series' item is a lead, not a hit: {v}")

# Wayback playback: a page naming the block's numbers with clue lines is a hit, without clues a lead.
ev = sp.Target("everyman", 2780, 2799, "numbers", ("2002-01-01", "2002-06-01"))
play_p = play[0]
clues = "\n".join(f"{i}. Clue text here ({i % 9 + 3})" for i in range(1, 30))
v = play_p.judge(play_p, ev, sp.Ask("k", "https://web.archive.org/x", "http"), sp.Reply(200, f"Everyman 2,785\n2785\n{clues}"))
check(v.status == "hit" and 2785 in v.keys and v.handoff == "wayback-crossword", v)
v = play_p.judge(play_p, ev, sp.Ask("k", "u", "http"), sp.Reply(200, "Everyman 2785 index"))
check(v.status == "candidate", v)
check(play_p.judge(play_p, ev, sp.Ask("k", "u", "http"), sp.Reply(404, "")).status == "miss", "404 is a miss")
ev44 = sp.Target("everyman", 2800, 2899, "numbers", ("2001-01-01", "2002-12-31"))
vignette = f'<OPTION VALUE="/guardian/0,2844,,00.html">The Guardian</OPTION>\n{clues}'
check(play_p.judge(play_p, ev44, sp.Ask("k", "u", "http"), sp.Reply(200, vignette)).status == "miss", "a number in a link is no puzzle")
check([a.url for a in play_p.asks(play_p, ev)][0].startswith("https://web.archive.org/web/2002id_/"), "playback asks")

# CDX: crossword captures are leads; the host that refuses is blocked.
nation = sp.Target("nation", 2000, 2099, "numbers", ("2000-01-01", "2001-12-31"))
cdx = next(p for p in sp.PROBES if p.name == "wayback_cdx_papers")
body = json.dumps([["timestamp", "original"], ["20000101000000", "http://thenation.com/doc/20000101/crossword"],
                   ["20000102000000", "http://thenation.com/doc/20000102/editorial"]])
v = cdx.judge(cdx, nation, sp.Ask("k", "u", "http"), sp.Reply(200, body))
check(v.status == "candidate" and len(v.evidence) == 1, v)
check(cdx.judge(cdx, nation, sp.Ask("k", "u", "http"), sp.Reply(403, "")).status == "blocked", "403 is blocked")
check(cdx.asks(cdx, nation)[0].url.startswith("https://web.archive.org/cdx/search/cdx?"), "cdx url")

# Fan blog: a post titled with the number that prints the clues is a hit for that number; one with answers or
# commentary alone is a miss.
CLUES = "<p>" + "</p><p>".join(f"{i} Some clue ({i % 9 + 1},4)" for i in range(1, 29)) + "</p>"
wp = next(p for p in sp.PROBES if p.name == "wp_fifteensquared")
lt = sp.Target("listener", 4800, 4899, "numbers", ("2022-01-01", "2024-01-01"))
posts = json.dumps([{"link": "https://www.fifteensquared.net/2023/x", "title": {"rendered": "Listener 4,805: Name by Setter"},
                     "content": {"rendered": "<p>1. LIES (2) solver commentary</p>"}}])
v = wp.judge(wp, lt, sp.Ask("Listener 4805", "u", "http"), sp.Reply(200, posts))
check(v.status == "miss" and "prints no clues" in v.evidence[0], ("a post without clues is no hit", v))
check(wp.judge(wp, lt, sp.Ask("Listener 4806", "u", "http"), sp.Reply(200, posts)).status == "miss", "other number is a miss")
check(not sp.in_era(wp, T1950), "fifteensquared starts 2008: its era skips 1950")


def titled(*titles):
    return json.dumps([{"link": f"https://www.fifteensquared.net/{i}", "title": {"rendered": t},
                        "content": {"rendered": CLUES}} for i, t in enumerate(titles)])


# A hit needs the right series and the whole number: 737 is not the tail of Times 27,737 or Financial Times 17,737,
# and a Times Jumbo number is not a Times (daily) one.
jumbo = sp.Target("timesjumbo", 734, 741, "numbers", ("2011-01-01", "2011-12-31"))
check([a.key for a in wp.asks(wp, jumbo)][0] == "Times Jumbo 734", [a.key for a in wp.asks(wp, jumbo)])
false_posts = titled("Financial Times 17,737     MUDD", "Cryptic crossword No 27,737 by Soup", "Times 27,737 by Mudd",
                     "Times Quick Cryptic 737 by Teazel", "Spectator 2737: 19x24 inches", "Azed 2737")
check(wp.judge(wp, jumbo, sp.Ask("Times Jumbo 737", "u", "http"), sp.Reply(200, false_posts)).status == "miss", "false posts")
v = wp.judge(wp, jumbo, sp.Ask("Times Jumbo 737", "u", "http"), sp.Reply(200, titled("Times Jumbo Cryptic 737 by Mudd")))
check(v.status == "hit" and v.keys == (737,), v)
# A post dated long after the block is another puzzle's, its number mistyped: a lead to look at, no hit.
for day, status in (("2012-03-01T09:00:00", "hit"), ("2013-08-01T09:00:00", "candidate")):
    dated = json.dumps([{**json.loads(titled("Times Jumbo Cryptic 737 by Mudd"))[0], "date": day}])
    v = wp.judge(wp, jumbo, sp.Ask("Times Jumbo 737", "u", "http"), sp.Reply(200, dated))
    check(v.status == status, (day, v))
daily = sp.Target("times", 27700, 27799, "numbers", ("2019-01-01", "2019-12-31"))
check(wp.judge(wp, daily, sp.Ask("Times 737", "u", "http"), sp.Reply(200, titled("Times 27,737 by Mudd"))).status == "miss", "737 is not 27,737")
check(wp.judge(wp, daily, sp.Ask("Times 27737", "u", "http"), sp.Reply(200, titled("Times 27,737 by Mudd"))).status == "hit", "27,737")
check(wp.judge(wp, daily, sp.Ask("Times 17737", "u", "http"), sp.Reply(200, titled("Financial Times 17,737"))).status == "miss", "other paper")
azed = sp.Target("azed", 2700, 2799, "numbers", ("2024-01-01", "2024-12-31"))
check(wp.judge(wp, azed, sp.Ask("Azed 737", "u", "http"), sp.Reply(200, titled("Azed 2737"))).status == "miss", "737 is not 2737")
check(wp.judge(wp, azed, sp.Ask("Azed 2737", "u", "http"), sp.Reply(200, titled("Azed 2737", "Azed No. 2,737"))).status == "hit", "azed 2737")

# found.json rows of a probe version since superseded claim nothing.
with tempfile.TemporaryDirectory() as d:
    saved = sp.FOUND
    sp.FOUND = Path(d) / "found.json"
    sp.FOUND.write_text(json.dumps({"rows": [
        {"probe": "wp_fifteensquared", "series": "timesjumbo", "handoff": "fan-blog", "keys": [737], "evidence": [], "at": "t"},
        {"probe": "wp_fifteensquared", "series": "azed", "handoff": "fan-blog", "keys": [2073], "evidence": [], "at": "t",
         "v": wp.v}]}))
    check([r["series"] for r in sp.found_rows()] == ["azed"], sp.found_rows())
    sp.FOUND = saved

# Web search: parse Bing's click-through links; known domains are never leads; a new domain naming the block is.
import base64
real = "https://example.org/old-guardian-crosswords/1990"
href = "https://www.bing.com/ck/a?u=a1" + base64.urlsafe_b64encode(real.encode()).decode().rstrip("=")
page = (f'<li class="b_algo"><h2><a href="{href}">Guardian crossword 1990 archive</a></h2><p>The Guardian cryptic crossword '
        f'of 12 March 1990 and more</p></li>'
        '<li class="b_algo"><h2><a href="https://www.theguardian.com/crosswords">Guardian</a></h2><p>Guardian 1990</p></li>')
res = sp.parse_results(page)
check(res[0][0] == real and len(res) == 2, res)
web = next(p for p in sp.PROBES if p.name == "web_search_numbered")
v = web.judge(web, T1990, sp.Ask("q", "", "browser"), sp.Reply(200, page))
check(v.status == "candidate" and real in v.evidence[0] and len(v.evidence) == 1, v)
check(sp.known_domain("https://www.archive.org/x") and not sp.known_domain(real), "known domains")
ddg = ('<a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.net%2Fa">T</a>'
       '<a class="result__snippet">The Guardian 1990</a>')
check(sp.parse_results(ddg)[0][0] == "https://example.net/a", sp.parse_results(ddg))

# Browser asks are capped by the run and go through transport.search, never get().
with tempfile.TemporaryDirectory() as d:
    state = Path(d)
    fake = Fake()
    sd.run(state, fake, [T1990], probes=[web], now=NOW)
    check(fake.searched and not [u for u in fake.asked if "bing" in u], f"searches {fake.searched}")
    check(all(q.startswith('"Guardian crossword"') for q in fake.searched), fake.searched)

# No browser: one search tried, no row for any web ask, the other probes run, and all stay due.
class NoBrowser(Fake):
    def search(self, query):
        self.searched.append(query)
        raise sp.Unavailable("Chrome unreachable: refused")


with tempfile.TemporaryDirectory() as d:
    state = Path(d)
    fake = NoBrowser({"advancedsearch": ia_page()})
    out = sd.run(state, fake, [T1990], probes=[web] + ia, now=NOW)
    check(len(fake.searched) == 1, f"one search with no browser: {fake.searched}")
    check(not [r for r in sd.load_ledger(state).values() if r["probe"] == web.name], "no row for an unsearched ask")
    check([u for u in fake.asked if "advancedsearch" in u] and out["asked"], "the other probes run")
    again = NoBrowser()
    sd.run(state, again, [T1990], probes=[web], now=NOW)
    check(len(again.searched) == 1, "the asks are still due")

# An error row an unreachable Chrome left in the ledger is due at once, whatever its next_at says.
old = {"status": "error", "v": web.v, "next_at": "2027-01-01T00:00:00+00:00",
       "evidence": ["Chrome unreachable: <urlopen error [Errno 111] Connection refused>"]}
check(sd.due(old, web, NOW), "an unreachable-Chrome row is due")
check(not sd.due(dict(old, evidence=["HTTP 503"]), web, NOW), "another error waits for next_at")

# ---- found.json becomes a coverage claim ------------------------------------------------------------------------------
import coverage as cov
with tempfile.TemporaryDirectory() as d:
    saved = sp.FOUND
    sp.FOUND = Path(d) / "found.json"
    sp.FOUND.write_text(json.dumps({"rows": [{"probe": "ia_new_items", "series": "cryptic", "handoff": "ia-editions",
                                               "keys": ["1990-03-01", "1990-03-02", "1990-03-03"], "evidence": ["x"], "at": "t"}]}))
    led = cov.Ledger("cryptic", "print dates")
    led.exists, led.filed = {"1990-03-01", "1990-03-02", "1990-03-03"}, {"1990-03-02"}
    led.claims["1990-03-03"] = ("archive.org", "not-read")
    cov.claim_discovered({"cryptic": led})
    check(led.claims["1990-03-01"] == ("discovered", "ia-editions"), led.claims)
    check("1990-03-02" not in led.claims, "a filed key is not claimed")
    check(led.claims["1990-03-03"] == ("archive.org", "not-read"), "an actionable claim stands")
    check(cov.CAUSES[("discovered", "ia-editions")].actionable
          and cov.CAUSES[("discovered", "ia-editions")].owner == "tools/fetch_archive_org_editions.py", "cause row")
    check(all(("discovered", c) in cov.CAUSES for c in sp.HANDOFFS), "a CAUSES row per hand-off")
    sp.FOUND = saved

sd.self_test()
print("ok   source discovery")
