#!/usr/bin/env python3
"""Fetch anagrammer.com's dated crossword answer pages into a raw cache.

Usage:
  python3 tools/fetch_anagrammer.py --list dates.txt            # lines: "<series> <YYYY-MM-DD>"
  python3 tools/fetch_anagrammer.py --dates times:2016-03-10 telegraph:2008-01-06
  python3 tools/fetch_anagrammer.py --parse cached.html.gz      # print the (clue, answer) rows

Source. https://www.anagrammer.com/crossword/answers/<id>/<Name>/<Mon-DD-YYYY> lists every clue and
answer of one dated puzzle, alphabetically, with no clue numbers, directions or grid. Series: Telegraph
Cryptic 24 (Sundays too), Toughie 23, Times Cryptic 21, Guardian Cryptic 4. robots.txt allows reading
with a 10 s crawl delay; the site's own bot wall answers plain HTTP fetches with 403, so the pages are
read through a real Chrome over CDP (tools/chrome_cdp.py says where): ONE tab, opened once
and reused, one page per DELAY seconds (never below 10).

Cache. downloads.ANAGRAMMER/<id>/<YYYY-MM-DD>.html.gz holds the page's DOM as loaded, gzipped, byte for
byte (nothing is cut out); a later worker parses from it with parse_rows(). downloads.ANAGRAMMER/
manifest.jsonl gets one line per page tried ({series, date, status, rows, ...}); a date the site has no
page for is recorded there as status "missing" (and not retried). Nothing in the cache is ever deleted.
A saved page is skipped, so a rerun resumes.

STOPS (exit 2) at the first sign of a block: HTTP 403/429/5xx, a challenge or CAPTCHA page, an unknown
page with no clue table and no "not found" marker, or Chrome unreachable. It never retries round a block.
A page with fewer than SHORT rows is saved but flagged "short" in the manifest. "blocks" there counts the
page's alphabetical runs: more than one means the page mixes puzzles (Times 2018 on adds the Quick Cryptic).
"""
import argparse
import asyncio
import datetime
import gzip
import html
import json
import os
import re
import sys
import time
from pathlib import Path

import chrome_cdp
import downloads

BASE = "https://www.anagrammer.com/crossword/answers"
SERIES = {  # key: (site id, URL name)
    "telegraph": (24, "The_Telegraph_-_Cryptic"),
    "toughie": (23, "The_Telegraph_-_Toughie"),
    "times": (21, "The_Times_-_Cryptic"),
    "guardian": (4, "The_Guardian_-_Cryptic_crossword"),
}
CACHE = downloads.ANAGRAMMER
MIN_DELAY = 10.0
SHORT = 15
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
CHALLENGE = re.compile(r"just a moment|captcha|verify you are human|attention required|access denied|"
                       r"cf-challenge|are you a robot|unusual traffic|too many requests", re.I)


class Stop(Exception):
    """A block or outage: end the run, do not work round it."""


class Unreachable(Stop):
    """No tab to be had or the connection to it is gone: says nothing about the page asked for."""


def page_url(series, iso):
    sid, name = SERIES[series]
    d = datetime.date.fromisoformat(iso)
    return f"{BASE}/{sid}/{name}/{MONTHS[d.month - 1]}-{d.day:02d}-{d.year}"


def cache_path(series, iso):
    return CACHE / str(SERIES[series][0]) / f"{iso}.html.gz"


def parse_rows(page):
    """[(clue, answer)] from one saved page, in page order."""
    out = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", page, flags=re.S):
        tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, flags=re.S)
        if len(tds) != 2:
            continue
        clue, ans = (html.unescape(re.sub(r"<[^>]+>", "", t)).strip() for t in tds)
        if clue and ans:
            out.append((clue, ans))
    return out


def blocks(rows):
    """How many alphabetical runs the clue column makes. A page can carry two puzzles' clues, each sorted
    on its own (times 2018-03-20: 24 Quick Cryptic clues then the 28 of the Cryptic), so the rebuild must
    split on these breaks, not take every row as one puzzle."""
    keys = [c.lower() for c, _ in rows]
    return 1 + sum(1 for a, b in zip(keys, keys[1:]) if b < a) if keys else 0


def classify(status, title, text, page):
    """'ok' (a clue table), 'missing' (the site has no such page); raises Stop on anything else."""
    if status in (401, 403, 429) or (status or 0) >= 500:
        raise Stop(f"HTTP {status}")
    if CHALLENGE.search(title or "") or CHALLENGE.search((text or "")[:1500]):
        raise Stop(f"challenge page: {title!r}")
    if parse_rows(page):
        return "ok"
    if (status == 404 or re.search(r"page not found|whoops", title or "", re.I)
            or "No answers available for this date" in (text or "")):
        return "missing"
    raise Stop(f"unrecognised page (status {status}, title {title!r})")


class Browser:
    def __init__(self):
        self.ws = None
        self.tab = None
        self.n = 0

    async def open(self):
        import websockets
        try:
            tabs = chrome_cdp.pages()
            if len(tabs) >= 2:
                raise Unreachable(f"Chrome already has {len(tabs)} tabs open; the limit is 2")
            self.tab = json.loads(chrome_cdp.http("/json/new?about:blank", "PUT"))
            self.ws = await websockets.connect(chrome_cdp.websocket_url(self.tab), max_size=50_000_000)
        except Unreachable:
            raise
        except Exception as e:
            await self.close()
            raise Unreachable(f"Chrome unreachable: {e}")
        await self.call("Page.enable")
        await self.call("Network.enable")

    async def call(self, method, params=None, status=None):
        self.n += 1
        mine = self.n
        await self.ws.send(json.dumps({"id": mine, "method": method, "params": params or {}}))
        while True:
            m = json.loads(await asyncio.wait_for(self.ws.recv(), 60))
            if status is not None and m.get("method") == "Network.responseReceived":
                p = m["params"]
                if p.get("type") == "Document":
                    status["code"] = p["response"]["status"]
            if m.get("id") == mine:
                return m

    async def get(self, url):
        """(http status, title, visible text, DOM html) of url, once it has loaded."""
        import websockets
        st = {}
        try:
            await self.call("Page.navigate", {"url": url}, st)
            for _ in range(10):
                await asyncio.sleep(3)
                r = await self.call("Runtime.evaluate", {"expression": "document.readyState+'|'+document.title",
                                                         "returnByValue": True}, st)
                v = r["result"]["result"]["value"]
                if v.startswith("complete") and "moment" not in v.lower():
                    break
            ev = {"returnByValue": True}
            page = (await self.call("Runtime.evaluate", dict(ev, expression="document.documentElement.outerHTML"), st))["result"]["result"]["value"]
            text = (await self.call("Runtime.evaluate", dict(ev, expression="document.body.innerText"), st))["result"]["result"]["value"]
            title = (await self.call("Runtime.evaluate", dict(ev, expression="document.title"), st))["result"]["result"]["value"]
        except (ConnectionError, websockets.exceptions.ConnectionClosed) as e:
            raise Unreachable(f"Chrome unreachable: {e!r}")
        except Exception as e:
            raise Stop(f"Chrome failed: {e!r}")
        return st.get("code"), title, text, page

    async def close(self):
        try:
            if self.ws:
                await self.ws.close()
            if self.tab:
                chrome_cdp.http("/json/close/" + self.tab["id"], timeout=10)
        except Exception:
            pass


def done_dates():
    """{(series key, iso)} already saved or recorded missing."""
    ids = {v[0]: k for k, v in SERIES.items()}
    out = set()
    man = CACHE / "manifest.jsonl"
    if man.exists():
        for line in man.read_text().splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("status") in ("ok", "short", "missing"):
                out.add((r["series"], r["date"]))
    return out


def read_list(path):
    items = []
    for line in Path(path).read_text().splitlines():
        line = line.split("#")[0].split()
        if len(line) == 2 and line[0] in SERIES:
            items.append((line[0], line[1]))
    return items


async def run(items, delay):
    delay = max(delay, MIN_DELAY)
    CACHE.mkdir(parents=True, exist_ok=True)
    lock = CACHE / "run.lock"
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
    except FileExistsError:
        pid = lock.read_text().strip()
        if pid.isdigit() and Path(f"/proc/{pid}").exists():
            print(f"another fetch is running (pid {pid})")
            return 0
        lock.write_text(str(os.getpid()))
    done = done_dates()
    todo = [(s, d) for s, d in items if (s, d) not in done and not cache_path(s, d).exists()]
    print(f"{len(items)} listed, {len(items) - len(todo)} already done, {len(todo)} to fetch, "
          f"about {len(todo) * (delay + 4) / 3600:.1f} h", flush=True)
    br = Browser()
    code = 0
    try:
        await br.open()
        last = 0.0
        for i, (series, iso) in enumerate(todo):
            wait = last + delay - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            last = time.monotonic()
            url = page_url(series, iso)
            status, title, text, page = await br.get(url)
            kind = classify(status, title, text, page)
            rec = {"series": series, "date": iso, "status": kind, "http": status,
                   "at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")}
            if kind == "ok":
                rows = len(parse_rows(page))
                rec["rows"] = rows
                rec["blocks"] = blocks(parse_rows(page))
                if rows < SHORT:
                    rec["status"] = "short"
                p = cache_path(series, iso)
                p.parent.mkdir(parents=True, exist_ok=True)
                tmp = p.with_name(p.name + f".{os.getpid()}.tmp")
                tmp.write_bytes(gzip.compress(page.encode("utf-8")))
                os.replace(tmp, p)
            with open(CACHE / "manifest.jsonl", "a") as f:
                f.write(json.dumps(rec) + "\n")
            print(f"[{i + 1}/{len(todo)}] {series} {iso} {rec['status']} {rec.get('rows', '')}", flush=True)
    except Stop as e:
        print(f"STOPPED: {e}", flush=True)
        code = 2
    finally:
        await br.close()
        try:
            lock.unlink()
        except OSError:
            pass
    return code


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--list", help="file of '<series> <YYYY-MM-DD>' lines, fetched in that order")
    ap.add_argument("--dates", nargs="*", default=[], help="series:YYYY-MM-DD ...")
    ap.add_argument("--delay", type=float, default=10.0, help="seconds between pages (floor 10)")
    ap.add_argument("--parse", help="print the rows of one cached .html.gz page")
    a = ap.parse_args()
    if a.parse:
        raw = Path(a.parse).read_bytes()
        page = (gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw).decode("utf-8")
        for clue, ans in parse_rows(page):
            print(f"{ans}\t{clue}")
        return 0
    items = read_list(a.list) if a.list else []
    items += [tuple(x.split(":")) for x in a.dates]
    if not items:
        ap.error("nothing to fetch")
    return asyncio.run(run(items, a.delay))


if __name__ == "__main__":
    sys.exit(main())
