#!/usr/bin/env python3
"""The queue's fetch source "nation": archive.org's page scans of The Nation (collection pub_nation) and the
filing of the crosswords they hold (tools/nation_scans.py), one issue a unit (tools/edition_queue.py --fetch nation).

Fetch units sit behind every scan and read in the queue's order and run one at a time (FETCHERS["nation"]), the
filing in a niced child, so they take what the other work leaves.

A plan() lists, off two small files and no network:
  - {"listing": True}   the collection's issue list, searched again every LISTING_SECONDS (scan_fetch.nation_ids, paged);
  - {"day": D}          an issue whose crossword pages are fetched, that nation_scans.py has not read at this VERSION, and
                        whose next issue (the one printing its solution) is fetched too, or does not exist;
  - {"item": I}         an issue not yet fetched, the oldest first.
An issue is fetched as one text and, only when the text names a crossword puzzle (scan_fetch.NATION_HIT), its
word positions and the crossword pages' images, one leaf at a time, never the
jp2.zip. Requests are DELAY seconds apart. An issue whose text is not public, or names no puzzle, keeps
nothing but its ledger row (the text is deleted again), so the disk grows with the puzzles only.

Files under downloads.NATION_SCANS:
  index.json    the first pass (`scan_fetch.py nation`, which listed only part of 1865-1949): its issues are not fetched
                again here, but are read again at each VERSION
  ids.json      the collection's issue list and when it was made
  issues.jsonl  one row an issue fetched here (scan_fetch.LEDGER)
  filed.tsv     day, VERSION, the outcome line of nation_scans.py file-one: one row a day read
  <item>/       djvu.xml.gz, pages.json, leaf_NNNN.jpg as scan_fetch makes them
"""
import fcntl
import json
import os
import subprocess
import shutil
import sys
import time
import urllib.error
from datetime import date
from pathlib import Path

import downloads
import scan_fetch

#: What fetch_unit reaches besides this module (tests check it).
MODULES = ("downloads", "local_config", "scan_fetch")
TOOLS = Path(__file__).resolve().parent
LISTING = "ids.json"
FILED = "filed.tsv"
LISTING_SECONDS = 7 * 86400
#: Bump to read every issue again (a reader fix landed): a day is read once per VERSION.
VERSION = "2"
MIN_FREE_GB = 30
#: Seconds a filing child may run (the queue kills a fetch unit at FETCHERS["nation"]["seconds"], a little longer).
FILE_SECONDS = 1500
FILE_EXITS = (0, 1, 3)


def log(line):
    print(line, flush=True)


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf8"))
    except FileNotFoundError:
        return None


def read_listing(root):
    """(ids, when it was made) of the collection's issue list, (None, 0) when there is none."""
    got = read_json(Path(root) / LISTING)
    return (got["ids"], got["at"]) if got else (None, 0)


def filed_days(root):
    """The days nation_scans.py has read at this VERSION."""
    out = set()
    try:
        with open(Path(root) / FILED, encoding="utf8") as f:
            for line in f:
                parts = line.rstrip("\n").split("\t")
                if len(parts) >= 2 and parts[1] == VERSION:
                    out.add(parts[0])
    except FileNotFoundError:
        pass
    return out


def plan(root=None):
    """The fetch units due (tools/edition_queue.py), most urgent first, off the caches alone. A plan that cannot
    be made (the media share is down) is no units, not an error in the queue's own plan."""
    root = Path(root or downloads.NATION_SCANS)
    try:
        return _plan(root)
    except Exception as e:  # the queue's own plan goes on without these units
        log(f"nation fetch plan: {type(e).__name__}: {e}")
        return []


def _plan(root):
    ids, at = read_listing(root)
    units = []
    if ids is None or time.time() - at >= LISTING_SECONDS:
        units.append({"rel": "_listing", "listing": True, "reason": "item listing stale"})
    if ids is None:
        return units
    import nation_scans
    first = read_json(root / "index.json") or {}
    rows = {r["item"]: r for r in scan_fetch.ledger_rows(root)}
    seen = set(first) | set(rows)
    fetched_days = {scan_fetch.issue_date(i) for i in seen}
    listed_days = sorted({scan_fetch.issue_date(i) for i in ids})
    filed = filed_days(root)
    # The first pass's issues too: its refusals were of the code before VERSION 2, and a day is read once a VERSION.
    docs = [d for d in first.values() if isinstance(d, dict) and d.get("date")] + list(rows.values())
    for day, doc in sorted(scan_fetch.best_per_date(docs).items()):
        if not doc.get("pages") or day in filed:
            continue
        then = date.fromisoformat(day)
        nxt = next((d for d in listed_days if 0 < (date.fromisoformat(d) - then).days <= nation_scans.NEXT_WITHIN), None)
        if nxt is None or nxt in fetched_days:
            units.append({"rel": f"file/{day}", "day": day, "reason": "not filed"})
    pending = sorted((i for i in ids if i not in seen), key=lambda i: (scan_fetch.issue_date(i), i))
    return units + [{"rel": f"item/{i}", "item": i, "reason": "not fetched"} for i in pending]


def down(e):
    """Whether error `e` shows archive.org down rather than this item failing."""
    if isinstance(e, urllib.error.HTTPError):
        return e.code >= 500
    return isinstance(e, (urllib.error.URLError, TimeoutError, ConnectionError))


def fetch_unit(unit, root=None):
    """In a queue unit's own process: do what plan()'s `unit` names. Returns "fetched", "busy" (another unit has the
    source), "failed" (logged), "outage" (archive.org looks down) or "disk" (under MIN_FREE_GB free)."""
    root = Path(root or downloads.NATION_SCANS)
    lockdir = Path(os.path.expanduser("~/.cache"))
    lockdir.mkdir(parents=True, exist_ok=True)
    lock = open(lockdir / "nation_scans.lock", "a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return "busy"
    except OSError:
        pass
    if unit.get("day"):
        return file_day(root, unit["day"])
    if shutil.disk_usage(root).free / 1e9 < MIN_FREE_GB:
        log(f"under {MIN_FREE_GB} GB free in {root}; no fetch")
        return "disk"
    time.sleep(scan_fetch.DELAY)  # each unit is a process of its own: the pacing between units
    try:
        if unit.get("listing"):
            ids = scan_fetch.nation_ids()
            if not ids:
                log("the issue listing came back empty; kept the old one")
                return "failed"
            old = read_listing(root)[0] or []
            scan_fetch.write(str(root / LISTING), json.dumps({"at": time.time(), "ids": sorted(set(ids) | set(old))}).encode())
            log(f"{len(ids)} issues listed")
            return "fetched"
        item = unit["item"]
        doc = scan_fetch.fetch_item(item, str(root), scan_fetch.want_nation, scan_fetch.NATION_HIT)
        try:
            (root / item / "djvu.txt").unlink()  # the xml holds the words; a miss keeps no text
        except FileNotFoundError:
            pass
        scan_fetch.append_row(str(root), {"item": item, "date": scan_fetch.issue_date(item), "public": doc.get("public", True),
                                          "pages": doc.get("pages") or [], "leaves": doc.get("leaves")})
        log(f"{item}: {len(doc.get('pages') or [])} crossword pages" if doc.get("public", True) else f"{item}: not public")
        return "fetched"
    except (urllib.error.URLError, OSError, ValueError, KeyError, TypeError, AttributeError, TimeoutError) as e:
        log(f"{unit['rel']}: {type(e).__name__}: {e}; left for the next run")
        return "outage" if down(e) else "failed"


def file_day(root, day):
    """Read one fetched issue's puzzle in a child at the lowest priority (it loads the OCR and the filer, which
    a fetch unit must not): tools/nation_scans.py file-one. Its last line is the day's outcome."""
    env = {k: v for k, v in os.environ.items() if k != "CT_EDITION_UNIT"}
    try:
        r = subprocess.run([sys.executable, str(TOOLS / "nation_scans.py"), "file-one", day], capture_output=True,
                           text=True, timeout=FILE_SECONDS, env=env, preexec_fn=lambda: os.nice(19))
    except subprocess.TimeoutExpired:
        log(f"{day}: reading took over {FILE_SECONDS}s; left for the next run")
        return "failed"
    lines = r.stdout.strip().splitlines()
    if r.returncode not in FILE_EXITS or not lines:
        log(f"{day}: nation_scans.py file-one exited {r.returncode}: " + " | ".join(r.stderr.strip().splitlines()[-3:]))
        return "failed"
    log(lines[-1])
    with open(Path(root) / FILED, "a", encoding="utf8") as f:
        f.write(f"{day}\t{VERSION}\t{lines[-1][:300]}\n")
    return "fetched"
