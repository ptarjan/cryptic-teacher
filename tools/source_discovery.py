#!/usr/bin/env python3
"""A standing job that looks for sources of the puzzles no source is known for.

Usage:
  python3 tools/source_discovery.py run [--seconds N] [--series S] [--probe P] [--dry-run] [--no-wake]
  python3 tools/source_discovery.py status
  python3 tools/source_discovery.py leads
  python3 tools/source_discovery.py confirm PROBE SERIES FIRST LAST URL [--record]
  python3 tools/source_discovery.py --self-test

Input. tools/coverage.py `daily` writes no_source.json beside its ledger: per series the runs of the keys
left in ("none", "no-source") (print dates for a printed daily, numbers otherwise) and an estimated date
span for each run. The job reads that and nothing else of the corpus: never puzzles/.

Targets. Each run is cut into blocks (a calendar year of dates, a 100-number block): (series, first, last).
A probe (tools/source_probes.py PROBES) asks per target, or per sample key of it, never per key of a pile.

Ledger. STATE/probes.jsonl is append-only, one line a try: {probe, series, target, ask, at, status, http,
evidence, next_at, v}. The state of an ask is its last line. A run does only the asks never run, whose next_at
has passed or whose probe version v changed; a kill loses at most one request. status is hit, candidate, miss,
blocked (403/429/challenge), error (timeout, 5xx), out-of-era or paywalled. Rechecks: a miss stands for the
probe's recheck_days, an error 1 day, a blocked host 2 days doubling to 30 and the host is not asked again in
the run, a candidate 30 days; a hit, a paywalled lead and an out-of-era skip never (until v changes). Nothing
retries harder in a run: a block is a fact about the source.

Hand-off. (A found.json row carries its probe's v; one recorded by an older v is superseded, claims nothing, and
the rerun at the new v records the genuine hits again.) A hit with keys is appended to STATE/found.json; coverage.build() claims those keys as
("discovered", <handoff>), actionable, owned by the fetcher HANDOFFS names, so they show under "Found, to
retry" until that fetcher files them. Candidates and paywalled leads go to STATE/leads.jsonl. This job files
nothing itself.

Rules kept. Every page is fetched through http_fetch (HOSTS pacing, one robots.txt read a host a run, its
answer a ledger row; a host whose robots.txt bans us is blocked). Web search is the real Chrome over CDP
(tools/fetch_anagrammer.Browser: one tab, one page every MIN_DELAY seconds, stop at the first challenge),
WEB_PER_RUN pages a run; with no browser to be had they are left due, unrecorded, and the rest run. One room
wake a run, only when a new hit or a new lead domain appeared.
"""
import argparse
import asyncio
import collections
import datetime
import fcntl
import gzip
import hashlib
import json
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.robotparser
from pathlib import Path

import source_probes as sp

ROOM = "cryptic-crosswords"
LEDGER = "probes.jsonl"
LEADS = "leads.jsonl"
#: Browser searches a run may make.
WEB_PER_RUN = 150
BLOCK_NUMBERS = 100
#: Rechecks (days) of the statuses a probe's recheck_days does not set.
ERROR_DAYS, CANDIDATE_DAYS, BLOCK_DAYS, BLOCK_MAX_DAYS = 1, 30, 2, 30
USER_AGENT = "cryptic-teacher"


def now_iso(now=None):
    return (now or datetime.datetime.now(datetime.timezone.utc)).isoformat(timespec="seconds")


def parse_iso(text):
    return datetime.datetime.fromisoformat(text)


# ---- the ledger --------------------------------------------------------------------------------

def row_key(row):
    return (row["probe"], row["series"], tuple(row["target"]), row["ask"])


def load_ledger(state):
    """{(probe, series, target, ask): last row} of STATE/probes.jsonl; a torn last line is skipped."""
    out = {}
    try:
        with open(state / LEDGER, encoding="utf-8") as f:
            for line in f:
                try:
                    row = json.loads(line)
                    out[row_key(row)] = row
                except (ValueError, KeyError):
                    continue
    except OSError:
        pass
    return out


def append(path, row):
    """Append one JSON line and flush it to disk."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")
        f.flush()
        os.fsync(f.fileno())


def next_at(probe_days, status, now, prior):
    """When a row of `status` is due again (ISO), or None for never."""
    if status in ("hit", "paywalled", "out-of-era"):
        return None
    if status == "miss":
        days = probe_days
    elif status == "error":
        days = ERROR_DAYS
    elif status == "candidate":
        days = CANDIDATE_DAYS
    else:  # blocked: 2 days, doubling each time the same ask is blocked again
        days = min(BLOCK_DAYS * 2 ** (prior.get("blocks", 0) if prior else 0), BLOCK_MAX_DAYS)
    return now_iso(now + datetime.timedelta(days=days))


def due(row, probe, now):
    """Whether an ask whose last ledger row is `row` is to be run."""
    if row is None or row.get("v") != probe.v:
        return True
    if row["status"] == "error" and any(e.startswith(sp.UNREACHABLE) for e in row.get("evidence") or []):
        return True
    if row["status"] in ("hit", "paywalled", "out-of-era"):
        return False
    return not row.get("next_at") or parse_iso(row["next_at"]) <= now


# ---- targets -----------------------------------------------------------------------------------

def no_source_path():
    import coverage
    return coverage.STATE / "no_source.json"


def cut_run(unit, first, last):
    """[(first, last)] blocks of one run: a calendar year of dates, a BLOCK_NUMBERS block of numbers."""
    if unit == "numbers":
        edges = range(first // BLOCK_NUMBERS * BLOCK_NUMBERS, last + 1, BLOCK_NUMBERS)
        return [(max(first, a), min(last, a + BLOCK_NUMBERS - 1)) for a in edges]
    out, year = [], int(first[:4])
    while f"{year}-01-01" <= last:
        lo, hi = max(first, f"{year}-01-01"), min(last, f"{year}-12-31")
        if lo <= hi:
            out.append((lo, hi))
        year += 1
    return out


def block_dates(unit, run, dates, first, last):
    """The estimated print dates (first, last) of a block, interpolated across its run's own (dates)."""
    if unit != "numbers":
        return (first, last)
    if not dates:
        return None
    d1, d2 = (datetime.date.fromisoformat(d).toordinal() for d in dates)
    span = max(run[1] - run[0], 1)
    at = lambda n: datetime.date.fromordinal(round(d1 + (n - run[0]) * (d2 - d1) / span)).isoformat()
    return (at(first), at(last))


def targets(path):
    """[Target] of every block of no_source.json's runs, the biggest pile's first."""
    try:
        doc = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return []
    out = []
    for series, row in sorted(doc.items(), key=lambda kv: -kv[1].get("count", 0)):
        dates = row.get("dates") or [None] * len(row["runs"])
        for run, span in zip(row["runs"], dates):
            for a, b in cut_run(row["unit"], *run):
                out.append(sp.Target(series, a, b, row["unit"], block_dates(row["unit"], run, span, a, b)))
    return out


# ---- transport ---------------------------------------------------------------------------------

class Transport:
    """The real network: http_fetch for pages, the real Chrome (fetch_anagrammer.Browser) for searches."""

    def __init__(self):
        self.browser = None
        self.loop = None
        self.last_search = 0.0

    def get(self, url):
        import http_fetch
        try:
            r = http_fetch.polite_reply(url)
            return sp.Reply(200, r.body.decode("utf-8", "replace"))
        except urllib.error.HTTPError as err:
            if err.code in (401, 403, 429):
                raise sp.Blocked(f"HTTP {err.code}")
            if err.code >= 500:
                raise sp.Failed(f"HTTP {err.code}")
            return sp.Reply(err.code, "")
        except (urllib.error.URLError, OSError, ValueError) as err:
            raise sp.Failed(str(err))

    def search(self, query):
        import fetch_anagrammer as fa
        engines = ("https://www.bing.com/search?q=", "https://duckduckgo.com/html/?q=")
        if self.browser is None:
            self.loop = asyncio.new_event_loop()
            self.browser = fa.Browser()
            try:
                self.loop.run_until_complete(self.browser.open())
            except fa.Stop as err:
                self.browser = None
                raise sp.Unavailable(str(err))
        for engine in engines:
            wait = self.last_search + fa.MIN_DELAY - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self.last_search = time.monotonic()
            try:
                status, title, text, page = self.loop.run_until_complete(
                    self.browser.get(engine + urllib.parse.quote_plus(query)))
            except fa.Unreachable as err:
                raise sp.Unavailable(str(err))
            except fa.Stop as err:
                raise sp.Failed(str(err))
            if status in (401, 403, 429) or fa.CHALLENGE.search(title or "") or fa.CHALLENGE.search((text or "")[:1500]):
                raise sp.Blocked(f"{engine.split('/')[2]} challenge: {title!r}")
            if sp.parse_results(page):
                return sp.Reply(status or 200, page)
        return sp.Reply(200, "")

    def close(self):
        if self.browser is not None:
            self.loop.run_until_complete(self.browser.close())
            self.browser = None


# ---- the run -----------------------------------------------------------------------------------

def save_page(state, probe, ask, body):
    path = state / "pages" / probe / (hashlib.sha1(ask.encode()).hexdigest() + ".gz")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(body.encode("utf-8")))


def seed(state, ledger, now):
    """Write once the paywalled leads and the sources already ruled out (rows keyed by probe and host)."""
    stamp = now_iso(now)
    for domain, name, series, y1, y2, what in sp.PAYWALLED:
        row = {"probe": "paywalled", "series": series, "target": [y1, y2], "ask": f"{domain} {name}", "at": stamp,
               "status": "paywalled", "http": None, "evidence": [what], "next_at": None, "v": 1}
        if row_key(row) not in ledger:
            append(state / LEDGER, row)
            append(state / LEADS, {"status": "paywalled", "series": series, "years": [y1, y2], "source": name,
                                   "url": f"https://{domain}/", "note": what, "at": stamp})
            ledger[row_key(row)] = row
    for name, host, why, memo in sp.SEEDED_MISSES:
        row = {"probe": "ruled-out", "series": "*", "target": [0, 0], "ask": f"{name} {host}", "at": stamp,
               "status": "miss", "http": None, "evidence": [f"{why} ({memo})"], "next_at": None, "v": 1}
        if row_key(row) not in ledger:
            append(state / LEDGER, row)
            ledger[row_key(row)] = row


class Robots:
    """One robots.txt read a host a run; its answer is a ledger row."""

    def __init__(self, state, transport, now):
        self.state, self.transport, self.now = state, transport, now
        self.parsers = {}

    def allowed(self, url):
        host = urllib.parse.urlsplit(url).hostname
        if host not in self.parsers:
            parser = urllib.robotparser.RobotFileParser()
            status, evidence = "hit", ["read"]
            try:
                reply = self.transport.get(f"https://{host}/robots.txt")
                parser.parse(reply.body.splitlines() if reply.status == 200 else [])
            except (sp.Blocked, sp.Failed) as err:
                parser.parse([])
                status, evidence = "error", [str(err)]
            self.parsers[host] = parser
            if not parser.can_fetch(USER_AGENT, f"https://{host}/"):
                status, evidence = "blocked", ["robots.txt bans us"]
            append(self.state / LEDGER, {"probe": "robots", "series": "*", "target": [0, 0], "ask": host,
                                         "at": now_iso(self.now), "status": status, "http": None,
                                         "evidence": evidence, "next_at": None, "v": 1})
        return self.parsers[host].can_fetch(USER_AGENT, url)


def work_list(probes, tgts, ledger, now, state):
    """[(probe, target, ask, prior row)] of the asks due, and writes the out-of-era rows still missing."""
    out = []
    for probe in probes:
        for t in tgts:
            if probe.series and t.series not in probe.series:
                continue
            if not sp.in_era(probe, t):
                row = {"probe": probe.name, "series": t.series, "target": [t.first, t.last], "ask": "era",
                       "at": now_iso(now), "status": "out-of-era", "http": None, "evidence": [str(probe.era)],
                       "next_at": None, "v": probe.v}
                if due(ledger.get(row_key(row)), probe, now):
                    append(state / LEDGER, row)
                    ledger[row_key(row)] = row
                continue
            for ask in probe.asks(probe, t):
                prior = ledger.get((probe.name, t.series, (t.first, t.last), ask.key))
                if due(prior, probe, now):
                    out.append((probe, t, ask, prior))
    return out


def order(work):
    """Work interleaved round-robin across hosts, each host's list the biggest pile's targets first, then
    the oldest next_at (never run first)."""
    hosts = collections.defaultdict(list)
    for w in work:
        hosts[w[0].host or "chrome"].append(w)
    for lst in hosts.values():
        lst.sort(key=lambda w: (w[3] or {}).get("next_at") or "")
    queues = [collections.deque(v) for v in hosts.values()]
    while queues:
        for q in list(queues):
            yield q.popleft()
            if not q:
                queues.remove(q)


def lead_domains(state):
    """The domains of every lead the job has already raised."""
    out = set()
    try:
        for line in (state / LEADS).read_text().splitlines():
            for url in re.findall(r"https?://[^\s|]+", line):
                out.add(sp.domain_of(url))
    except OSError:
        pass
    return out


def record_found(state, series, probe, verdict, target, now):
    """Add (or extend) the found.json row of a hit, never delete one."""
    path = state / "found.json"
    try:
        rows = json.loads(path.read_text())["rows"]
    except (OSError, ValueError, KeyError):
        rows = []
    v = sp.probe_version(probe)
    row = next((r for r in rows if (r["probe"], r["series"], r["handoff"], r.get("v", 1))
                == (probe, series, verdict.handoff, v)), None)
    if row is None:
        row = {"probe": probe, "series": series, "handoff": verdict.handoff, "keys": [], "evidence": [],
               "at": now_iso(now), "v": v}
        rows.append(row)
    row["keys"] = sorted(set(row["keys"]) | set(verdict.keys), key=str)
    row["evidence"] = (row["evidence"] + [e for e in verdict.evidence if e not in row["evidence"]])[:50]
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"rows": rows}, indent=1))
    os.replace(tmp, path)


def run(state, transport, ledger_targets, *, seconds=3000, series=None, probe_name=None, dry=False,
        wake=None, now=None, clock=time.monotonic, probes=None):
    """One bounded pass over the asks that are due. Returns {"asked": n, "hits": [...], "leads": [...]}."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    state.mkdir(parents=True, exist_ok=True)
    lock = open(state / "lock", "a+")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lock.seek(0)
        print(f"another run holds {state / 'lock'}: {lock.read().strip() or 'unknown'}")
        return None
    lock.seek(0)
    lock.truncate()
    lock.write(f"pid {os.getpid()} since {now_iso(now)}")
    lock.flush()
    try:
        return _run(state, transport, ledger_targets, seconds, series, probe_name, dry, wake, now, clock,
                    probes or sp.PROBES)
    finally:
        fcntl.flock(lock, fcntl.LOCK_UN)
        lock.close()


def _run(state, transport, tgts, seconds, series, probe_name, dry, wake, now, clock, probes):
    ledger = load_ledger(state)
    if not dry:
        seed(state, ledger, now)
    probes = [p for p in probes if not probe_name or p.name == probe_name]
    tgts = [t for t in tgts if not series or t.series == series]
    work = work_list(probes, tgts, ledger, now, state) if not dry else [
        w for p in probes for t in tgts if (not p.series or t.series in p.series) and sp.in_era(p, t)
        for w in [(p, t, a, ledger.get((p.name, t.series, (t.first, t.last), a.key))) for a in p.asks(p, t)]
        if due(w[3], p, now)]
    print(f"{len(work)} asks due over {len(tgts)} targets")
    if dry:
        for w in list(order(work))[:40]:
            print(f"  {w[0].name} {w[1].series} {w[1].first}-{w[1].last} {w[2].key}")
        return {"asked": 0, "hits": [], "leads": [], "due": len(work)}
    robots = Robots(state, transport, now)
    seen_domains = lead_domains(state)
    started, asked, web = clock(), 0, 0
    blocked_hosts, hits, leads = set(), [], []
    no_browser = False
    for probe, t, ask, prior in order(work):
        if clock() - started > seconds:
            print("time is up: stopping")
            break
        host = probe.host or "chrome"
        if host in blocked_hosts or (probe.browser and (no_browser or web >= WEB_PER_RUN)):
            continue
        row = {"probe": probe.name, "series": t.series, "target": [t.first, t.last], "ask": ask.key,
               "at": now_iso(now), "http": None, "evidence": [], "v": probe.v}
        try:
            if ask.via == "browser":
                web += 1
                reply = transport.search(ask.key)
            elif not robots.allowed(ask.url):
                reply = None
                row.update(status="blocked", evidence=["robots.txt bans us"])
            else:
                reply = transport.get(ask.url)
            if reply is not None:
                row["http"] = reply.status
                if reply.body:
                    save_page(state, probe.name, ask.key, reply.body)
                v = probe.judge(probe, t, ask, reply)
                row.update(status=v.status, evidence=list(v.evidence))
        except sp.Unavailable as err:
            no_browser = True
            print(f"no browser, web searches left due: {err}", flush=True)
            continue
        except sp.Blocked as err:
            row.update(status="blocked", evidence=[str(err)])
        except sp.Failed as err:
            row.update(status="error", evidence=[str(err)])
        asked += 1
        if row["status"] == "blocked":
            blocked_hosts.add(host)
            row["blocks"] = (prior or {}).get("blocks", 0) + 1
        row["next_at"] = next_at(probe.recheck_days, row["status"], now, prior)
        if row["status"] == "hit":
            record_found(state, t.series, probe.name, v, t, now)
            hits.append(f"{t.series} {t.first}-{t.last}: {probe.name} -> {v.handoff}: {'; '.join(v.evidence[:2])}")
        elif row["status"] == "candidate":
            new = {sp.domain_of(u) for e in row["evidence"] for u in re.findall(r"https?://[^\s|]+", e)} - seen_domains
            append(state / LEADS, {"status": "candidate", "series": t.series, "target": [t.first, t.last],
                                   "probe": probe.name, "evidence": row["evidence"], "at": row["at"]})
            if new:
                seen_domains |= new
                leads.append(f"{t.series} {t.first}-{t.last}: {probe.name}: {', '.join(sorted(new))}")
        append(state / LEDGER, row)
        ledger[row_key(row)] = row
        print(f"  {row['status']:9} {probe.name} {t.series} {t.first}-{t.last} {ask.key[:60]}", flush=True)
    summary = {"asked": asked, "hits": hits, "leads": leads, "due": len(work)}
    if wake and (hits or leads):
        wake("Source discovery found something.\n" + "\n".join(f"- hit {h}" for h in hits)
             + "\n".join(f"- lead {x}" for x in leads))
    return summary


# ---- reports -----------------------------------------------------------------------------------

def status(state, tgts):
    ledger = load_ledger(state)
    by = collections.defaultdict(collections.Counter)
    for row in ledger.values():
        by[row["series"]][row["status"]] += 1
    blocked = sorted({r["ask"] for r in ledger.values() if r["probe"] == "robots" and r["status"] == "blocked"})
    sizes = collections.Counter(t.series for t in tgts)
    for series in sorted(set(by) | set(sizes)):
        print(f"{series}: {sizes[series]} targets; " + ", ".join(f"{n} {k}" for k, n in sorted(by[series].items())))
    print("hosts that ban us:", ", ".join(blocked) or "none")


def leads(state):
    try:
        lines = (state / LEADS).read_text().splitlines()
    except OSError:
        lines = []
    for line in lines:
        r = json.loads(line)
        print(f"{r['status']:9} {r['series']} {r.get('years') or r.get('target')} "
              f"{r.get('source') or r.get('probe')}: {r.get('note') or '; '.join(r.get('evidence', []))[:200]}")


def confirm(state, transport, probe_name, series, first, last, url, record):
    """Re-run one probe's judge on `url` by hand."""
    probe = next(p for p in sp.PROBES if p.name == probe_name)
    unit = "numbers" if first.isdigit() else "dates"
    t = sp.Target(series, int(first) if unit == "numbers" else first, int(last) if unit == "numbers" else last, unit,
                  (f"{first}", f"{last}") if unit == "dates" else None)
    reply = transport.get(url)
    v = probe.judge(probe, t, sp.Ask(url, url, "http"), reply)
    print(v)
    if record and v.status == "hit":
        record_found(state, series, probe.name, v, t, datetime.datetime.now(datetime.timezone.utc))
    return v


def self_test():
    """A fake transport over a temp state: one archive.org hit becomes a found.json row."""
    with tempfile.TemporaryDirectory() as d:
        state = Path(d)
        doc = {"response": {"docs": [{"identifier": "TheGuardian1990UKEnglish-1990-03-01", "date": "1990-03-01",
                                      "title": "The Guardian , 1990-03-01"}]}}

        class Fake:
            def get(self, url):
                return sp.Reply(200, json.dumps(doc) if "advancedsearch" in url else "")

        tgt = [sp.Target("cryptic", "1990-01-01", "1990-12-31", "dates", ("1990-01-01", "1990-12-31"))]
        out = run(state, Fake(), tgt, probes=[p for p in sp.PROBES if p.name == "ia_new_items"])
        assert out["hits"], out
        assert (state / "found.json").exists()
    print("self-test ok")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", nargs="?", choices=["run", "status", "leads", "confirm"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--seconds", type=int, default=3000)
    ap.add_argument("--series")
    ap.add_argument("--probe")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-wake", action="store_true")
    ap.add_argument("--record", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    state = sp.STATE
    tgts = targets(no_source_path()) if a.cmd in ("run", "status") else []
    if a.cmd == "status":
        return status(state, tgts)
    if a.cmd == "leads":
        return leads(state)
    transport = Transport()
    try:
        if a.cmd == "confirm":
            return confirm(state, transport, *a.args, record=a.record)
        if a.cmd == "run":
            if not tgts:
                print(f"no targets: {no_source_path()} is missing or empty")
                return 0
            wake = None
            if not a.no_wake and not a.dry_run:
                import wake_room
                wake = lambda text: wake_room.wake(text, ROOM)
            run(state, transport, tgts, seconds=a.seconds, series=a.series, probe_name=a.probe, dry=a.dry_run, wake=wake)
            return 0
        ap.print_help()
    finally:
        transport.close()


if __name__ == "__main__":
    sys.exit(main())
