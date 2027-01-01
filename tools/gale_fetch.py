#!/usr/bin/env python3
"""Download the Gale Times pages still wanted, then the Listener's, then
the other papers' (gale_inbox.OTHERS), at a hand's pace, with no model in
the loop (Paul 2026-10-11, "Mac script, at hand pace").

Times rows come in gale_inbox.next_up's order (Times No 1, then the rest as
the progress page lists them), from row SKIP + 1 (--skip). Once fewer than
REPLAN Times rows are left, the Listener's follow (gale_listener.wanted:
each printed puzzle not filed or read, and each "Report on Crossword No. N"
page with its answers that no saved page holds, earliest first), then each
other paper's unfiled dates (gale_inbox.other_wanted), paper by paper in
OTHERS' order, newest first. Each row's document is looked up here
(gale_docs.lookup, or lookup_report for a report; kept in gale_docs.CACHE,
which only this script writes). Each PDF is
Gale's own Download (gale_docs.download_url) fetched in an Alberta Research
Portal session (geo-IP: this runs on the home connection, in the container
or on the Mac, same address) and checked to be a PDF whose citation names
its document. The session is browsed as Chrome (Session): Chrome's TLS,
HTTP/2 and headers through curl_cffi when installed, each document's page
opened before its Download, each request with the Referer of the page it
was clicked on. The date is known, so nothing matches it: it is laid out
straight away as that date's edition (gale_inbox.lay_out_fetched), which
tools/gale_read.sh reads and files (the Times'; file_archive_org_puzzles.py
reads the other papers', the Telegraph and FT in those papers' runs); a
Listener page goes to gale_listener.SAVED (gale_listener.lay_out_fetched),
which the standing pass reads and files (gale_listener.plan). Each is kept
as GALE_<doc>.pdf in its paper's Fetched folder on the Mac (fetched_dir), but
the Telegraph's (TGRH), which are staged on this machine (TGRH_STAGING).
Every paper's downloads count against the one LIMITS
window: Gale's cap is per IP, not per archive.

Only the archive's own answers are waited for in turn: each page is laid out
and kept in a thread beside the next download (run's `beside`), delivered in
another (push_soon), and the queue is planned again in a process beside both
(Planner). Dates are looked up in a thread of their own while the
downloads keep their gaps (run's `looker`), and a page without a grid is
searched for by the downloading thread. The two threads' requests to the
archive are made one at a time (run's `wire`), each kind at its own pace.

Pace (Pacer): GAP seconds between downloads, jittered, an occasional
longer PAUSE, never more than WINDOW_MAX in WINDOW seconds.

Gale's download limit counts per IP/institution over time, not per portal
session (Paul's browser agent, 2026-10-11: caps hit after ~475-500
downloads; a fresh session right after one was still blocked; a cap hit at
09:29 UTC was open again by 16:00). LIMITS holds the current count window
(its start, and downloads in it made elsewhere, e.g. by the browser), each
refusal and each recovery. At the cap (none until a refusal teaches
CAP_SHARE of the fewest downloads one came after) it waits until the
window's start plus the window length (WINDOW_SEED, until a recovery
teaches a shorter one), then starts a new window.

An answer that is not the PDF (HTTP 401/403/429, a login or other HTML
page, a non-PDF) is first taken for Gale having logged the session out: a
fresh session retries it at once, and that is only recorded (relogins).
Refused again, it is a refusal: recorded (when, downloads in the window, in
the last hour and day, the status, the answer's first bytes), the room told
quietly, and one fresh-session download tried every PROBE_EVERY seconds
until one works, each refused probe's time recorded, so the reset time is
pinned to within PROBE_EVERY; that recovery starts a new window.

It stops, and wakes the room (tools/wake.sh), at a captcha, a PDF too small or
naming another document, the portal not opening a session, Gale still refusing
after every probe, or MAX_ERRORS errors in a row (each retried after a
backoff). When every error in that row is a failure to connect (no answer at
all: a timeout, a refused, reset or closed connection, no DNS; unreachable),
the network or the site is down for now: it waits OFFLINE_WAITS, longer each
time, logging each wait and trying again in a fresh session, and stops and
wakes the room only once that has gone on for about two hours. An HTTP 4xx
(but 401, 403 and 429) to one row's lookup or download is that row's: it is
set aside for the run. MAX_ERRORS different rows in a row getting one means
the address changed, and it stops. A document answering HTTP 5xx MAX_ERRORS
times in a row is skipped (BROKEN), provisionally: if the next document does
the same before any download succeeds, Gale is failing broadly, so the skip is
undone and it is treated as Gale's limit (recorded, probed every PROBE_EVERY).
Resumable: a row whose document is in the Times folder,
its Set aside folder, a Fetched folder or this script's own log (FETCHED),
or whose date is staged, set aside or filed, is skipped. With no row left it waits IDLE
seconds, at most IDLE_MAX times in a row.

    python3 tools/gale_fetch.py [--max N] [--skip N] [--dry-run] [--only PRODS] [--lookups-only PROD]
    bash tools/gale_fetch.sh            # the long run, from its own worktree
"""
import argparse
import collections
import concurrent.futures
import contextlib
import datetime
import errno
import functools
import http.client
import json
import os
import pickle
import random
import re
import shlex
import signal
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import types
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import dir_cache
import downloads
import gale_docs
import gale_log
import hot_reload
import json_merge
import local_config
import media_manifest
import wake_room
import whole_set
from gale_http import Chrome, click_headers, verifies

#: Seconds between one download's end and the next request, drawn uniformly.
GAP = (8.0, 22.0)
#: Now and then a longer look away: (chance per download, seconds range).
PAUSE = (0.05, (60.0, 180.0))
#: At most WINDOW_MAX downloads in any WINDOW seconds (the pace asked for:
#: about 15 per 3 minutes at most).
WINDOW, WINDOW_MAX = 180.0, 15
#: The count window, each refusal, recovery and re-login.
LIMITS = Path(os.path.expanduser("~/.cache/gale_inbox/limits.json"))
#: No cap until a refusal is recorded (Paul 2026-10-11: learn the limit; a
#: refusal costs no more than waiting), and how long a window lasts until a
#: recovery says (a cap at 09:29 UTC was open by 16:00). With no cap the
#: window is never ended, so a refusal records the whole count.
CAP_SEED, WINDOW_SEED = None, 6.5 * 3600
#: The learned cap is this share of the fewest downloads in a window a
#: refusal came after, and never below CAP_FLOOR.
CAP_SHARE, CAP_FLOOR = 0.9, 50
#: After a refusal, one download every PROBE_EVERY seconds, at most
#: PROBE_MAX (a day), then it stops.
PROBE_EVERY, PROBE_MAX = 1800.0, 48
#: Errors in a row (network, 5xx, a write to the Mac) before it stops;
#: each one waits BACKOFF * its number first. When all of them are failures
#: to connect it goes on to OFFLINE_WAITS instead.
MAX_ERRORS = 3
#: Seconds to wait after each successive lookup answered HTTP 5xx (a Gale
#: outage, not a fault of ours: 5, 10, 20, 40, 45 min, two hours in all)
#: before the run stops and alerts; a lookup that answers resets the count.
OUTAGE_WAITS = (300, 600, 1200, 2400, 2700)
BACKOFF = 60.0
#: Seconds to wait after each further failure to connect once MAX_ERRORS came in a row and none of them was answered
#: (10, 20, 40, 45 min; two hours in all with the backoffs and the tries) before the run stops and alerts. On
#: 2026-12-28 an outage of a few minutes had ended the run.
OFFLINE_WAITS = (600, 1200, 2400, 2700)
#: curl's codes for a request that got no answer: no DNS (5, 6), no connection (7), a timeout (28), a TLS connect that
#: failed (35), an empty reply (52), a connection lost while sending or receiving (55, 56).
CURL_OFFLINE = frozenset({5, 6, 7, 28, 35, 52, 55, 56})
#: With no row left to fetch: wait this long for a sync to move the list,
#: at most IDLE_MAX times in a row, then end.
IDLE, IDLE_MAX = 180.0, 20
#: The queue is worked out again after this many downloads (wanted() and
#: the staged dates move only with a sync): not sooner, for a plan takes about three minutes on the busy server
#: (17:27 to 17:30, 2026-12-26), as long as six downloads.
REPLAN = 45
#: Rows a plan hands over (more than REPLAN: the next plan is worked out while they are fetched, and had taken 20
#: minutes on 2026-12-27), and the rows taken from it at a time, so that a newer plan is soon followed.
PLAN_ROWS, BATCH = 400, 5
#: Rows handed out after which the next plan is made (a change of REQUESTS makes one at once): at REPLAN, half an hour of
#: downloads, one plan or another was always being made.
NEXT_PLAN = 150
#: The longest a plan keeps the other whole-set passes waiting (whole_set.turn).
PLAN_HOLDS = 180
#: Pages downloaded and not yet kept at which the next download waits for the oldest.
AHEAD = 6
#: The same until the first page is kept: a run on new code first copies it to the desktop, sixteen minutes on a busy
#: host (2026-12-27), and the pages wait here meanwhile, ~2 MB each.
AHEAD_FIRST = 30
#: Rows looked up while the ones before them download: a date without a crossword takes a minute or more to look at (up
#: to gale_docs.PREVIEWS previews), and with one lookup after another between the downloads they took over 40% of the time
#: (2026-12-28), the archive's pace for downloads left unused.
LOOK_AHEAD = 8
#: Pages whose grid is being looked for on the scans round them, beside the other downloads.
SEARCHES = 4
#: The rows a reloaded run had left, for the next to start on while its own first plan is made; not after NEXT_KEEP s.
NEXT_ROWS = Path(os.path.expanduser("~/.cache/gale_inbox/next_rows.pickle"))
NEXT_KEEP = 6 * 3600
#: Seconds a run that ends waits for the pages on their way to the desktop (those left stay staged for the next run).
PUSH_WAIT = 120
#: Seconds a planning process may take: 44 s on a quiet server, ten minutes on a stalled one.
PLAN_TIMEOUT = 3600
#: A Gale page PDF is a whole newspaper page: far more than this.
MIN_PDF = 20_000
FETCHED = Path(os.path.expanduser("~/.cache/gale_inbox/fetched.json"))
#: The daily Telegraph's and Sunday Telegraph's (TGRH) pages are never put on
#: the Mac: each is laid out here (gale_inbox.lay_out_fetched, `staging`) as
#: <item>/<date>/, whole by rename, for another machine to take and delete.
#: That machine appends each docId it has taken, one a line, to RECEIVED in
#: it. This script deletes nothing here.
TGRH_STAGING = Path(os.path.expanduser("~/.cache/gale_inbox/tgrh_staging"))
RECEIVED = "received.txt"
#: While TGRH_STAGING holds this much, no further TGRH page is downloaded.
STAGING_MAX = 2 * 10 ** 9
#: Documents Gale answered 5xx MAX_ERRORS times in a row: parked, asked again after BROKEN_RETRY_DAYS, longer each
#: time ("tries"). A skip stays pending until a later download succeeds. When a second document hits the streak
#: first, a page known to download (known_good) is asked for: it comes, and the second document is parked too; it
#: fails, or none is known, and Gale is failing broadly (its download cap, an outage): the pending one is taken
#: back out of this file, the second is not recorded, and it is handled as Gale's limit (recorded, probed).
BROKEN_RETRY_DAYS = (1, 3, 7, 14, 30)
BROKEN = Path(os.path.expanduser("~/.cache/gale_inbox/broken.json"))
HOST = os.environ.get("GALE_INBOX_HOST") or local_config.get("mac_host")
SSH = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-o", "HostKeyAlias=localhost",
       *(["-i", local_config.path("mac_ssh_key")] if local_config.get("mac_ssh_key") else [])]
GALE_ROOT = local_config.path("media_root") + "/Gale crosswords"
INBOX = f"{GALE_ROOT}/Times"
ASIDE = "Set aside"
#: Where each downloaded Times PDF is kept on the Mac (fetched_dir: each
#: paper's own).
#: The Listener's folder under GALE_ROOT.
LISTENER = "Listener"


def gale_dir(*parts):
    """A folder under the Gale folder: on the media disk, or where this machine keeps it (local_config
    page_folders)."""
    folder = downloads.GALE_CROSSWORDS.joinpath(*parts)
    kept = downloads.page_folder(folder)
    return str(kept) if kept != folder else "/".join((GALE_ROOT, *parts))


LISTENER_DIR = gale_dir(LISTENER)
FETCHED_DIR = gale_dir("Times", "Fetched")
#: The Saturday Times' Listener articles (1991-2014): kept only, not laid out
#: as an edition or a magazine page.
TIMES_LISTENER_DIR = f"{LISTENER_DIR}/Times/Fetched"
#: The Times Jumbo cryptic pages (gale_jumbo, 1997-2014): kept only, one
#: GALE_<docId>.pdf each, for the desktop's reader.
TIMES_JUMBO_DIR = gale_dir("TimesJumbo", "Fetched")
#: The Jumbo solutions (gale_docs.JUMBO_SOLUTION_KIND): their own folder, beside Fetched.
TIMES_JUMBO_SOLUTIONS_DIR = gale_dir("TimesJumbo", "Solutions")
#: The Sunday Times' Mephisto pages (gale_mephisto, STHA 1957-2006) and their
#: solution pages (gale_docs.MEPHISTO_SOLUTION_KIND), laid out as the Jumbo's.
MEPHISTO_DIR = gale_dir("Mephisto", "Fetched")
MEPHISTO_SOLUTIONS_DIR = gale_dir("Mephisto", "Solutions")
CHANNEL = os.environ.get("GALE_FETCH_CHANNEL", "web.cryptic-crosswords")
DOC = re.compile(r"[A-Z]{2}(?:[A-Z]{4})?\d{8,12}", re.IGNORECASE)


class Stop(Exception):
    """Stop the run (and say why). `refused`: an answer Gale's download
    limit may give (run learns from it), with its HTTP `status` and first
    bytes `head`."""

    def __init__(self, why, refused=False, status=None, head=b""):
        super().__init__(why)
        self.refused, self.status, self.head = refused, status, head


class Reload(Exception):
    """A reload was asked (SIGHUP, or origin/master's tools/ code moved:
    tools/hot_reload.py). Raised between downloads and out of a wait, never in
    one: the run ends RELOAD_RC and tools/gale_fetch.sh moves the tree and
    starts it again, resuming off the log."""


class Pacer:
    """When the next download may start. `clock`, `sleep` and `rand` are
    injectable so the test runs it on a fake clock."""

    def __init__(self, clock=time.time, sleep=time.sleep, rand=None):
        self.clock, self.sleep, self.rand = clock, sleep, rand or random.Random()
        self.done = collections.deque()  # start times of the last WINDOW_MAX downloads
        self.last = None  # when the last download ended

    def delay(self):
        """Seconds to wait before the next download."""
        now = self.clock()
        wait = 0.0
        if self.last is not None:
            gap = self.rand.uniform(*GAP)
            if self.rand.random() < PAUSE[0]:
                gap += self.rand.uniform(*PAUSE[1])
            wait = max(wait, self.last + gap - now)
        while self.done and self.done[0] <= now - WINDOW:
            self.done.popleft()
        if len(self.done) >= WINDOW_MAX:
            wait = max(wait, self.done[0] + WINDOW - now)
        return max(0.0, wait)

    def wait(self):
        d = self.delay()
        if d:
            self.sleep(d)
        self.done.append(self.clock())
        if len(self.done) > WINDOW_MAX:
            self.done.popleft()

    def finished(self):
        """A download ended."""
        self.last = self.clock()


def learned(path=LIMITS):
    """(cap, window seconds) from the refusals and recoveries in `path`."""
    kept = load(path)
    after = [r["in_window"] for r in kept.get("refusals", ()) if "in_window" in r]
    cap = max(CAP_FLOOR, int(CAP_SHARE * min(after))) if after else CAP_SEED
    spans = [r["since_window_start"] for r in kept.get("recoveries", ()) if "since_window_start" in r]
    return cap, min(spans, default=WINDOW_SEED)


def iso(ts):
    return datetime.datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


def stamp(text):
    return datetime.datetime.fromisoformat(text).timestamp()


def save(path, kept):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(kept, indent=1))
    tmp.replace(path)


def unrecord(path, kind, doc):
    """Drop the entries of list `kind` of `path` naming `doc`, whole or not at all."""
    kept = load(path)
    kept[kind] = [x for x in kept.get(kind, []) if x.get("doc") != doc]
    save(path, kept)


def parked(path, now):
    """{doc id} of the documents in `path` (BROKEN) whose next try is not due yet."""
    out = set()
    for b in load(path).get("docs", ()):
        days = BROKEN_RETRY_DAYS[min(b.get("tries", 1), len(BROKEN_RETRY_DAYS)) - 1]
        if now < stamp(b["at"]) + days * 86400:
            out.add(b["doc"])
    return out


def park(path, entry):
    """Record document `entry` in `path` (BROKEN), one try more than its last record there."""
    tries = [b.get("tries", 1) for b in load(path).get("docs", ()) if b["doc"] == entry["doc"]]
    unrecord(path, "docs", entry["doc"])
    record(path, "docs", {**entry, "tries": max(tries, default=0) + 1})


def known_good(fetched=FETCHED, docs=None):
    """(product, date, entry) of the newest downloaded page whose cache entry still names it, or None."""
    docs = gale_docs.load() if docs is None else docs
    got = [(v.get("at", ""), doc, v) for doc, v in gale_log.rows(fetched).items() if isinstance(v, dict) and v.get("date")]
    for _, doc, v in sorted(got, key=lambda g: g[:2], reverse=True):
        prod = v.get("prod", "TTDA")
        e = docs.get(f"{prod}/{v['date']}") or {}
        if e.get("doc", "").upper() == doc.upper() and e.get("records"):
            return prod, datetime.date.fromisoformat(v["date"]), e
    return None


def record(path, kind, entry):
    """Append `entry` to list `kind` of `path` (LIMITS), whole or not at all."""
    kept = load(path)
    kept.setdefault(kind, []).append(entry)
    save(path, kept)


def new_window(path, at, before=0):
    """Start a count window at `at`, `before` downloads in it made elsewhere."""
    kept = load(path)
    kept["window"] = {"start": iso(at), "before": before}
    save(path, kept)


def in_window(path, fetched, now):
    """(window start, downloads in it: those made elsewhere plus this
    script's since the start), a new window started at `now` when none is."""
    w = load(path).get("window")
    if not w:
        new_window(path, now)
        return now, 0
    start = stamp(w["start"])
    return start, w.get("before", 0) + len(noted_since(fetched, start))


_NOTED = {}  # path: (inode, bytes read, start, {doc id: when it was noted})


def noted_since(path, start):
    """{doc id: time} of the downloads noted in the log `path` at `start` or later. Only the lines added since the
    last call are read (10 MB, before every download: 0.35 s of CPU, 8 s of waiting for it on 2026-12-27); the
    whole log when it was rewritten (gale_docs.compact) or an earlier start is asked for."""
    try:
        st = os.stat(path)
    except OSError:
        return {}
    ino, read, since, ats = _NOTED.get(str(path), (None, 0, None, None))
    tail = None
    if ino == st.st_ino and read <= st.st_size and since <= start:
        with open(path, "rb") as f:
            f.seek(read)
            tail = f.read()
        if tail[:3] not in (b"", b'\n{"'):
            tail = None  # not what gale_docs.keep appends: another file's middle
    if tail is None:
        read, ats, new = st.st_size, {}, gale_log.rows(path)
    else:
        whole = tail[:tail.rfind(b"\n") + 1]
        read, new = read + len(whole), {}
        for line in whole.splitlines():
            if line.strip():
                try:
                    row = json.loads(line)
                    new[row["_key"]] = row["_val"]
                except (ValueError, KeyError, TypeError):
                    continue
    for doc, e in new.items():
        try:
            ats[doc] = stamp(e["at"])
        except (KeyError, ValueError, TypeError):
            ats.pop(doc, None)
    ats = {doc: at for doc, at in ats.items() if at >= start}
    _NOTED[str(path)] = (st.st_ino, read, start, ats)
    return ats


def mean_gap(fetched, now, last=20):
    """The mean seconds between this script's last `last` downloads before
    `now` (the pace a refusal came at), or None."""
    ats = []
    for e in gale_log.rows(fetched).values():
        try:
            ats.append(stamp(e["at"]))
        except (KeyError, ValueError):
            continue
    ats = sorted(t for t in ats if t <= now)[-last:]
    return round((ats[-1] - ats[0]) / (len(ats) - 1), 1) if len(ats) > 1 else None


def recent(fetched, now, seconds):
    """Downloads logged in `fetched` in the `seconds` before `now`."""
    n = 0
    for e in gale_log.rows(fetched).values():
        try:
            n += 0 <= now - stamp(e["at"]) <= seconds
        except (KeyError, ValueError):
            continue
    return n


def verdict(body, doc, text_of=None):
    """(why `body` is not the PDF of document `doc`, whether it is an answer
    a download limit may give), or None when it is the PDF."""
    if body[:5] == b"%PDF-":
        if len(body) < MIN_PDF:
            return f"a PDF of only {len(body)} bytes", False
        if text_of is None:
            import gale_inbox  # pypdf; only once a PDF came
            text_of = gale_inbox.pdf_text
        text = text_of(body)
        # A scanned issue (HS2305412114, FT 2000-07-25) has no text on its
        # first pages, only blank lines; its citation is on the last page.
        if text.strip() and doc.upper() not in text.upper():
            return "a PDF whose citation does not name the document asked for", False
        return None
    text = body[:200_000].decode("utf-8", "replace").lower()
    if re.search(r"captcha|are you a robot|verify you are human|unusual traffic", text):
        return "a captcha page", False
    if re.search(r"password|log ?in|sign ?in|authenticat", text):
        return "a login page", True
    if "<html" in text or "<!doctype" in text:
        return "an HTML page instead of a PDF", True
    return f"not a PDF ({body[:40]!r})", True


def pdf_of(fetch, url, day, doc, text_of=None):
    """The PDF `fetch(url)` answers for `doc`; raises Stop when it is not."""
    body = fetch(url)
    bad = verdict(body, doc, text_of)
    if bad:
        raise Stop(f"{day} ({doc}) came back as {bad[0]}", refused=bad[1], head=body[:300])
    return body


def outage_of(ex):
    """Whether lookup error `ex` is Gale answering HTTP 5xx: an outage to wait out."""
    return isinstance(ex, urllib.error.HTTPError) and 500 <= ex.code < 600


def row_refused(ex):
    """Whether `ex` is an HTTP 4xx about the one row asked for. 401, 403 and 429 are the login's or a refusal."""
    return isinstance(ex, urllib.error.HTTPError) and 400 <= ex.code < 500 and ex.code not in (401, 403, 429)


def unreachable(ex):
    """Whether error `ex` is a failure to connect, curl_cffi's or urllib's: no answer from the archive, not a refusal,
    an HTTP error, a certificate it would not trust or a fault of this machine's disk."""
    if isinstance(ex, urllib.error.HTTPError):
        return False
    code = getattr(ex, "code", None)
    if isinstance(code, int):  # curl_cffi's; its response has status 0 when none came
        status = getattr(getattr(ex, "response", None), "status_code", None) or 0
        return code in CURL_OFFLINE and status < 400
    if isinstance(ex, urllib.error.URLError):
        ex = ex.reason
    if isinstance(ex, ssl.SSLCertVerificationError):
        return False
    return isinstance(ex, (TimeoutError, ConnectionError, socket.gaierror, ssl.SSLError)) or (
        isinstance(ex, OSError) and ex.errno in (errno.ENETDOWN, errno.ENETUNREACH, errno.EHOSTDOWN, errno.EHOSTUNREACH))


def fetched_dir(prod, kind=None, day=None):
    """The Mac folder product `prod`'s downloaded PDFs are kept in (the
    Saturday Times' Listener articles, kind "listener": their own, as its
    Jumbo cryptics, kind "jumbo"; a
    Sunday `day` of TGRH or INDA: the Sunday paper's). TGRH's is no Mac
    folder but TGRH_STAGING, here."""
    if prod == "TGRH":
        return str(TGRH_STAGING)
    import gale_inbox
    if kind == gale_docs.LISTENER_KIND:
        return TIMES_LISTENER_DIR
    if kind == gale_docs.JUMBO_KIND:
        return TIMES_JUMBO_DIR
    if kind == gale_docs.JUMBO_SOLUTION_KIND:
        return TIMES_JUMBO_SOLUTIONS_DIR
    if kind == gale_docs.MEPHISTO_KIND:
        return MEPHISTO_DIR
    if kind == gale_docs.MEPHISTO_SOLUTION_KIND:
        return MEPHISTO_SOLUTIONS_DIR
    if prod == "TTDA":
        return FETCHED_DIR
    if kind == gale_docs.INDA_PRIZE_KIND:
        return gale_dir(gale_inbox.PRIZE.folder, "Fetched")
    if prod == "LSNR":
        return f"{LISTENER_DIR}/Fetched"
    folder = (gale_inbox.other_of(prod, day) if day else gale_inbox.OTHERS[prod]).folder
    return gale_dir(folder, "Fetched")


def prod_of(url):
    """The Gale product a Download target is in (its p=)."""
    return urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["p"][0]


class Session:
    """One Alberta Research Portal session on Gale's archive `prod`, browsed
    as a person in Chrome does: the portal's collections page, its link to
    the archive (which lands on Gale), then for each download the document's page
    and its Download, each sent with the Referer of the page it was clicked
    on. `transport` (Chrome's call signature) stands in for the network in
    the test."""

    def __init__(self, timeout=120, transport=None, prod="TTDA"):
        self.get = transport or Chrome(timeout)
        self.referer = None
        _, page = self.open(f"{gale_docs.PORTAL}/collections")
        self.referer = page
        _, url = self.open(f"{gale_docs.PORTAL}/actions/auth.php?db={gale_docs.PRODUCTS[prod][0]}")
        # Gale's start page itself carries login forms (Okta), so only the
        # address it lands on is judged.
        if "gale.com/ps/" not in url or re.search(r"login|authenticat|password", url, re.IGNORECASE):
            raise Stop(f"the portal did not open a Gale session (landed on {url})")
        self.referer = url

    def open(self, url, referer=None):
        """(body, final url) of `url`, clicked on page `referer` (default:
        the last page opened)."""
        referer = referer or self.referer
        headers = click_headers(referer, url)
        status, body, final = self.get(url, headers, verifies(url, gale_docs.PORTAL))
        if status in (401, 403, 429):
            raise Stop(f"Gale answered HTTP {status} for {url[:80]}", refused=True, status=status, head=body[:300])
        if status >= 400:
            raise urllib.error.HTTPError(final, status, f"HTTP {status}", None, None)
        return body, final

    def download(self, url):
        """The body of Download target `url` (gale_docs.download_url),
        clicked on its document's page, opened first as a person would."""
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        _, page = self.open(gale_docs.page_url(q["p"][0], q["dl"][0]))
        self.referer = page
        return self.open(url, referer=page)[0]


def ssh(command, **kw):
    return subprocess.run([*SSH, HOST, command], capture_output=True, check=True, timeout=180, **kw)


def have_docs():
    """The documents already got: those this script fetched (FETCHED, which
    note() rewrites as each lands, so this run's own count), those filed into
    an edition (the SSD gale-editions manifest gale_inbox appends to) and
    those set aside (gale_inbox.SET_ASIDE). Asked of the SSD every pass of
    run(): never a listing of the media disk's Gale folders (Paul
    2026-10-14: nothing regularly scans the spinning disk; an ssh `ls` there
    under load also killed a run).

    Not got: a document an edition's newest row says was fetched with no
    grid found on its page (its source's "lattice" false) by an older
    matcher than its product's now (gale_docs.MATCHER): a better finder may
    find the grid, so it is fetched again. One the current matcher found no
    grid for stays got, so it is not fetched over and over. A TGRH document
    staged, or received from staging (staged_docs), is got whatever its
    edition's row says."""
    import gale_inbox

    def docs(s):
        return {m.group(0).upper() for m in DOC.finditer(f"{s.get('docId') or ''} {s.get('file') or ''}")}
    got, newest = {d.upper() for d in gale_log.rows(FETCHED)}, {}
    for row in gale_inbox.edition_history():
        newest[row.get("edition")] = row
        for s in row.get("sources") or ():
            got |= docs(s)
    for row in newest.values():
        for s in row.get("sources") or ():
            if s.get("lattice") is False and (s.get("matcher") or 0) < gale_docs.FOUND_MATCHER.get(
                    s.get("prod"), gale_docs.MATCHER.get(s.get("prod"), 1)):
                got -= docs(s)
    got |= {m.group(0).upper() for f in load(gale_inbox.SET_ASIDE) for m in DOC.finditer(f)}
    return got | staged_docs()


def staged_docs(staging=None):
    """The docIds received from TGRH_STAGING (its RECEIVED file, none when
    there is none) or still staged there."""
    staging = staging or TGRH_STAGING
    try:
        got = {ln.strip().upper() for ln in (staging / RECEIVED).read_text().splitlines() if ln.strip()}
    except FileNotFoundError:
        got = set()
    return got | {p.stem.removeprefix("GALE_").upper() for p in staging.glob("*/*/GALE_*.pdf")}


def staged_bytes(staging=None):
    """The bytes TGRH_STAGING's files hold now."""
    total = 0
    for folder, _, names in os.walk(staging or TGRH_STAGING):
        for name in names:
            try:
                total += os.path.getsize(os.path.join(folder, name))
            except FileNotFoundError:  # taken while we looked
                pass
    return total


def load(path):
    """A snapshot-plus-record-lines file (gale_log.read_log), or the plain
    JSON object the older files are."""
    return gale_log.read_log(path)[0]


def note(doc, day, name, path=FETCHED, at=None, prod="TTDA"):
    gale_docs.keep(doc, {"date": day.isoformat(), "file": name, "at": iso(time.time() if at is None else at),
                         **({} if prod == "TTDA" else {"prod": prod})}, path)


#: Next-up rows passed over by default, so the run works well below
#: wherever a person or browser agent is clicking from the top (Paul
#: 2026-10-11: "start your script deeper down the list until I turn off the
#: browser"). --skip 0 once nobody else is downloading.
SKIP = int(os.environ.get("GALE_FETCH_SKIP", "0"))


#: Product: the share of repeat lookups (dates whose contents an older lookup found no crossword in) that find one,
#: on sample dates spread over the years (2026-12-26): the Telegraph 41 of 41 (its Sundays 4 of 6), the FT 6 of 6, the
#: Sunday Times 6 of 6, the Independent 1 of 6 (its Sundays, "INDA Sunday", 5 of 6), the Listener 1 of 5; a kind's
#: rows by PROD/kind, the Listener in the Times 5 of 5. With page previews (2026-12-27) the Mephisto 10 of 11, the Jumbo
#: 7 of 11. The Prize Crossword's older finder knew fewer titles, so its misses keep their place. One not here: none known.
RELOOK_FINDS = {"TGRH": 1, "FTHA": 1, "STHA": 1, "INDA": 0.2, "INDA Sunday": 1, "LSNR": 0.2, "TTDA/listener": 1,
                "TTDA/jumbo": 0.6, "INDA/inda-prize": 1, "STHA/mephisto": 0.9}


def alternating(rows):
    """`rows` with the products taking turns, each product's in its own order: one that asked for thousands does not
    keep the next one's waiting behind them all (2026-12-28: 1,200 Independent dates, no Telegraph page for hours)."""
    seen, turns = collections.Counter(), []
    for r in rows:
        turns.append((seen[r[0]], len(turns), r))
        seen[r[0]] += 1
    return [r for *_, r in sorted(turns, key=lambda t: t[:2])]


def plan(got, skip=SKIP, only=None):
    """[(product, date, cache entry or None, *ask)] to fetch: the dates a room asked for (REQUESTS); the
    editions printing the solutions of filed puzzles with no answers (gale_solutions.wanted), filed
    dates included; the Times Jumbo solutions
    (gale_jumbo.solution_days); the Times' in next_up order past its first `skip` rows (wanted, not staged, set aside
    or gone from Gale); then the Sunday papers' (gale_inbox.sunday_wanted); then the Times Jumbos
    (gale_jumbo.wanted); then, with fewer
    than REPLAN so far (dates asked again after a miss, which come last of all, not counted), the Listener's (gale_listener.wanted; ask is its (number, report)); then,
    still fewer, each OTHERS paper's other_wanted; none a document in
    `got`, none Gale has no crossword for. None: not looked up yet (run
    looks it up). `only` (product codes): no other product's row, nor does one count
    toward REPLAN, but an asked date marked urgent in REQUESTS. Nor is what
    only another product's rows come from read."""
    import gale_inbox
    docs = gale_docs.load()

    def asks(prod):
        return only is None or prod in only

    def relook(r):
        """Whether row `r` only asks again for a crossword an older lookup did not find."""
        return r[2] is None and "why" in (docs.get(key(r[0], r[1], *r[3:])) or ())

    def finds(r):
        if len(r) > 5 and r[5]:
            return RELOOK_FINDS.get(f"{r[0]}/{r[5]}", 0)
        return r[1].weekday() == 6 and RELOOK_FINDS.get(f"{r[0]} Sunday") or RELOOK_FINDS.get(r[0], 0)

    def last(r):
        """How far back a repeat lookup goes: by the share of them that find nothing (RELOOK_FINDS). 0: in its place."""
        kind = r[5] if len(r) > 5 else None
        return 0 if (r[0], r[1], *([kind] if kind else [])) in urgent or not relook(r) else 1 - finds(r)

    def few():
        return sum(not last(r) for r in out) < REPLAN
    rows, passed = [], set()  # the Times' dates with no puzzle filed, and those of them not to fetch
    if asks("TTDA"):
        rows = gale_inbox.wanted()
        aside = gale_inbox.aside_days()
        passed = {d for d, ms in gale_inbox.staged_matches().items() if not superseded(d, ms, docs)} | set(aside)
        passed |= {d for d, _ in rows if gale_inbox.not_on_gale(d, docs, aside)}
    out = []

    def take(more):
        out.extend(r for r in more if only is None or r[0] in only)

    # Dates a room asked for (REQUESTS), first, filed or not: a row only where
    # the cache is missing or stale, or its document is not yet in `got`. The papers take turns (alternating).
    # A tagged token (INDA/1995-01-01) is that product's, a Sunday in its Sunday paper (other_of).
    urgent = set(urgent_rows())
    now, then = [], []
    for row in requested_rows():
        prod, day, *kind = row
        (now if row in urgent else then).extend(want(prod, day, docs, got, kind=kind[0] if kind else None))
    out.extend(alternating(now))  # an urgent date is fetched whatever `only` says
    take(alternating(then))
    # The editions that print the answers to puzzles we hold unanswered (gale_solutions), whether or not
    # that date's own puzzle is filed: ahead of every generic backlog, so a solution is never waiting on one.
    take(solution_rows(got, docs, only))
    # The Jumbo solutions (a room asked for them, ~1,000 lookups): ahead of the Times' daily backlog,
    # which would take days to reach them. Every Jumbo day of 1997-2014: a solution runs a week or two after its puzzle.
    import gale_jumbo
    for day in gale_jumbo.solution_days() if asks("TTDA") else []:
        take(want("TTDA", day, docs, got, kind=gale_docs.JUMBO_SOLUTION_KIND))
    # The Sunday Times' Mephisto puzzles and their solutions (gale_mephisto): a room's reader waits on them.
    import gale_mephisto
    for day in gale_mephisto.wanted() if asks("STHA") else []:
        take(want("STHA", day, docs, got, kind=gale_docs.MEPHISTO_KIND))
        take(want("STHA", day, docs, got, kind=gale_docs.MEPHISTO_SOLUTION_KIND))
    for day, _ in gale_inbox.next_up(rows, passed, None)[skip:]:
        take(want("TTDA", day, docs, got))
    # The Sunday Telegraph's Sundays: ahead of the Telegraph redo rows and the gated rows below,
    # or they would wait out the Times' backlog.
    for day in gale_inbox.sunday_wanted("TGRH") if asks("TGRH") else []:
        take(want("TGRH", day, docs, got))
    # The Saturday Times' Jumbo cryptics we lack (gale_jumbo), then the Independent on Sunday's full run
    # (its test year goes first, via REQUESTS).
    for day in gale_jumbo.wanted() if asks("TTDA") else []:
        take(want("TTDA", day, docs, got, kind=gale_docs.JUMBO_KIND))
    # A paper in HOLDS waits for its reader (a room said its pages do not parse yet).
    held = held_products()
    for day in [] if "INDA" in held or not asks("INDA") else gale_inbox.sunday_wanted("INDA"):
        take(want("INDA", day, docs, got))
    # Telegraph and Independent editions laid out from an article not the puzzle's: looked up again.
    for prod in filter(asks, gale_inbox.PUZZLE_TITLE):
        for day in gale_inbox.misfiled(prod):
            take(want(prod, day, docs, got))
    # The Independent on Sunday's Prize Crossword, which no page of the Beelzebub's holds: behind the papers a reader
    # reads now (2026-12-26), but for the Sundays REQUESTS puts in a place of their own.
    for day in gale_inbox.prize_wanted() if asks("INDA") else []:
        take(want("INDA", day, docs, got, kind=gale_docs.INDA_PRIZE_KIND))
    if asks("LSNR") and few():
        import gale_listener
        for day, number, report in gale_listener.wanted():
            take(want("LSNR", day, docs, got, number, report))
    if few():
        # The Saturday Times' own Listener articles, 1991-2014.
        for day in times_listener_days(docs) if asks("TTDA") else []:
            take(want("TTDA", day, docs, got, kind=gale_docs.LISTENER_KIND))
    if few():
        for prod in filter(asks, gale_inbox.OTHERS):
            for day in gale_inbox.other_wanted(prod):
                take(want(prod, day, docs, got))
    # A date looked up before with nothing found is asked again only once no page is known or new to ask for, unless
    # such lookups find one: 260 TLS dates that do not held up every download for half an hour (2026-12-26).
    out.sort(key=last)
    return out


_PLANNING = []  # the planning process running now


def plan_process(cmd, check=True, timeout=PLAN_TIMEOUT, began=None):
    """subprocess.run for planned(), whose process stop_planning can end (then Reload). `began`: a file the process
    makes when its turn has come (tools/whole_set.py); `timeout` counts from then, not from the queue."""
    with subprocess.Popen(cmd) as p:
        _PLANNING[:] = [p]
        try:
            while began and not began.exists() and p.poll() is None:
                time.sleep(0.5)
            rc = p.wait(timeout)
        except subprocess.TimeoutExpired:
            p.kill()
            raise
        finally:
            stopped = not _PLANNING
            _PLANNING.clear()
    if stopped:
        raise Reload("the run ended while it planned")
    if check and rc:
        raise subprocess.CalledProcessError(rc, cmd)


def stop_planning():
    """End the planning process this run started, if one is running."""
    for p in list(_PLANNING):
        _PLANNING.clear()
        p.terminate()


class Planner:
    """run()'s `planner`: each call gives (the documents already got, the next BATCH rows). `plan() -> (got, rows)`
    (planned) runs in a thread, beside the downloads: again after NEXT_PLAN rows, or once REQUESTS changed, and the
    downloads wait for it only with no row left. A row handed out since shortly before a plan began is not handed out
    again from it. `left`: what an earlier run had left (restore), fetched while the first plan is made. `nap(s)`
    waits, and raises Reload when one is asked. `key`: what the run was asked for; the rows not handed out are then kept
    at each batch, so that a run killed outright leaves them too."""

    def __init__(self, plan, nap=time.sleep, left=None, asks=None, log=print, key=None, path=None):
        self.key, self.path = key, path or NEXT_ROWS
        self.plan, self.nap, self.asks, self.log = plan, nap, asks or REQUESTS, log
        self.got, self.rows = left or (set(), [])
        self.pool = concurrent.futures.ThreadPoolExecutor(1, thread_name_prefix="plan")
        self.next, self.asked = None, None
        self.late = 0  # plans in a row that ran out of time
        self.handed = NEXT_PLAN if self.rows else 0  # rows since the last plan; one an earlier run left is due at once
        self.last, self.since = collections.deque(maxlen=1 + -(-LOOK_AHEAD // BATCH)), set()  # the batches run() still holds

    def moved(self):
        try:
            return os.stat(self.asks).st_mtime_ns
        except OSError:
            return None

    def begin(self):
        self.asked, self.since = self.moved(), set().union(*self.last)
        self.next = self.pool.submit(self.plan)

    def adopt(self):
        """Go over to the plan being made, once it is there."""
        if self.next and self.next.done():
            done, self.next = self.next, None
            if isinstance(done.exception(), subprocess.TimeoutExpired):
                self.late += 1
                self.log(f"a plan took over {PLAN_TIMEOUT} s and was dropped ({self.late}/{MAX_ERRORS})")
                if self.late >= MAX_ERRORS and not self.rows:  # with rows left the downloads go on
                    raise done.exception()
                self.handed = NEXT_PLAN  # another at the next batch
                return
            self.got, rows = done.result()
            self.late = 0
            self.rows = [r for r in rows if row_key(r) not in self.since]
            self.handed = 0

    def __call__(self):
        self.adopt()
        if not self.next and (not self.rows or self.handed >= NEXT_PLAN or self.moved() != self.asked):
            self.begin()
        while not self.rows:
            if not self.next:
                self.begin()
            while not self.next.done():
                self.nap(1.0)
            self.adopt()
            if not self.late:  # a plan came, rows or none
                break
        batch, self.rows = self.rows[:BATCH], self.rows[BATCH:]
        self.last.append({row_key(r) for r in batch})
        self.since |= self.last[-1]
        self.handed += len(batch)
        self.save()
        return self.got, batch

    def save(self):
        """Keep the rows not handed out for the next run asked for the same ones (restore)."""
        if self.key is not None:
            kept = {"key": self.key, "at": time.time(), "got": self.got, "rows": self.rows}
            json_merge.write_atomic(self.path, pickle.dumps(kept), sync=False)
        whole_set.give_back()  # the logs read since the last batch: this process stood at 311 MB, only downloading

    def leave(self):
        stop_planning()
        self.pool.shutdown(wait=True, cancel_futures=True)


def row_key(row):
    """A plan row without its cache entry."""
    return (row[0], row[1], *row[3:])


def restore(key, path=None, now=None):
    """What Planner.save kept for a run asked for `key`, once: (got, rows), or None when there is none, it is older
    than NEXT_KEEP or was for other rows. A row an older matcher picked waits for the plan."""
    path = path or NEXT_ROWS
    try:
        kept = pickle.loads(path.read_bytes())
        path.unlink()
        if kept["key"] != key or (time.time() if now is None else now) - kept["at"] > NEXT_KEEP:
            return None
        rows = [r for r in kept["rows"] if r[2] is None or not gale_docs.stale(r[0], r[2])]
        return (kept["got"], rows) if rows else None
    except (OSError, pickle.UnpicklingError, EOFError, KeyError, TypeError, ValueError):
        return None


def planned(skip=SKIP, only=None, log=print, run=plan_process):
    """(the documents already got, the next PLAN_ROWS rows of plan()) worked out in a process of its own: the lookup
    cache, the editions' manifest and the filed list it reads take ~250 MB, which goes with it (2026-12-26: this
    process stood at 490 MB between plans). One that fails is planned in this process; one that runs out of PLAN_TIMEOUT raises."""
    with tempfile.TemporaryDirectory(prefix="gale-plan-") as d:
        out = Path(d) / "rows.pickle"
        cmd = [sys.executable, __file__, "--plan-to", str(out), "--skip", str(skip),
               *(["--only", ",".join(sorted(only))] if only else [])]
        try:
            run(cmd, check=True, timeout=PLAN_TIMEOUT, began=out.with_suffix(".began"))
            return pickle.loads(out.read_bytes())
        except subprocess.TimeoutExpired:  # no quicker in this process, and there it could not be stopped
            raise
        except (OSError, subprocess.SubprocessError, pickle.UnpicklingError, EOFError) as ex:
            log(f"the planning process gave no rows ({type(ex).__name__}: {ex}); planned in this one")
    _PLANNING[:] = [types.SimpleNamespace(terminate=lambda: None)]   # what stop_planning ends: here, the wait for the turn
    try:
        with whole_set.turn("the Gale downloader's plan, in its own process", wanted=lambda: bool(_PLANNING)):
            return plan_now(skip, only)
    finally:
        _PLANNING.clear()


def plan_now(skip=SKIP, only=None):
    """planned()'s answer, worked out in this process."""
    import gale_inbox
    with gale_inbox.brief_editions():
        got = have_docs() | parked(BROKEN, time.time())
        return got, plan(got, skip, only)[:PLAN_ROWS]


def solution_rows(got, docs=None, prods=None, years=None):
    """plan's rows for the editions printing the solutions of unanswered filed puzzles
    (gale_solutions.wanted), `prods` and `years` (first, last) narrowing them to one product or period."""
    import gale_solutions
    docs = gale_docs.load() if docs is None else docs
    out = []
    for prod, day in gale_solutions.wanted(docs=docs, prods=prods):
        if (not prods or prod in prods) and (not years or years[0] <= day.year <= years[1]):
            out += want(prod, day, docs, got, guess=True)
    return out


#: Dates a room wants fetched ahead of the queue, any whitespace between:
#: a bare ISO date is the Times'; PROD/date (INDA/1995-01-01, the gale_docs
#: cache-key form) another Gale product's (never rewritten here; a date with
#: nothing to fetch costs nothing once looked up); PROD/kind/date
#: (INDA/inda-prize/1997-03-09) its row of a gale_docs.KINDS kind (the Independent on Sunday's two puzzles are asked
#: apart: INDA/inda-prize/date the Prize Crossword, INDA/beelzebub/date the Beelzebub where the date's plain row saved
#: the other page); TGRH/page-14/1931-05-08 a page of an issue whose
#: saved page was the wrong one (gale_docs.asked_page), kept beside that one; PROD/scan-14/date that very
#: scan, grid or not (a spread's clue page). A leading "!" marks a date
#: urgent: a run narrowed by --only fetches it too, whatever its product.
#: Fetched urgent first, the products taking turns (alternating), each in file order.
REQUESTS = Path(os.path.expanduser("~/.cache/gale_inbox/requests.txt"))


#: Products whose full run waits, one code per line (# comments): a room
#: whose reader cannot parse that paper yet asks for a hold, and deletes the
#: line when it can. Requested dates (REQUESTS) still fetch.
HOLDS = Path(os.path.expanduser("~/.cache/gale_inbox/holds.txt"))


def held_products(path=None):
    """{product} named in HOLDS; empty if no file."""
    try:
        text = (path or HOLDS).read_text()
    except OSError:
        return set()
    return {w for line in text.splitlines() for w in line.split("#")[0].split()}


def requested_rows(path=None):
    """[(product, date)] in REQUESTS, in file order, once each; none if no
    file. A bare date is the Times' (TTDA); an unknown product or kind is
    skipped. A row naming a kind is (product, date, kind)."""
    import gale_inbox
    try:
        words = (path or REQUESTS).read_text().split()
    except OSError:
        return []
    seen, out = set(), []
    for w in (word.lstrip("!") for word in words):
        if w not in seen:
            seen.add(w)
            head, _, d = w.rpartition("/")
            prod, _, kind = head.partition("/")
            try:
                if prod and prod not in ("TTDA", "LSNR", *gale_inbox.OTHERS) or kind and not gale_docs.known_kind(kind):
                    continue
                out.append((prod or "TTDA", datetime.date.fromisoformat(d), *([kind] if kind else [])))
            except ValueError:
                pass
    return out


def urgent_rows(path=None):
    """The REQUESTS rows marked urgent with a leading "!"."""
    try:
        words = (path or REQUESTS).read_text().split()
    except OSError:
        return []
    marked = {w.lstrip("!") for w in words if w.startswith("!")}
    return [(p, d, *kind) for p, d, *kind in requested_rows(path)
            if "/".join([p, *kind, d.isoformat()]) in marked or p == "TTDA" and not kind and d.isoformat() in marked]


def requested_days(path=None):
    """The Times dates in REQUESTS (requested_rows)."""
    return [d for p, d, *kind in requested_rows(path) if p == "TTDA" and not kind]


def superseded(day, ms, docs):
    """Whether `day`'s staged pages `ms` are a page this script fetched that
    its Times cache entry no longer names, or names under an older matcher
    (gale_docs.stale): it is looked up again and, picked anew, fetched over."""
    import gale_inbox
    e = docs.get(f"TTDA/{day.isoformat()}")
    fetched = {(m.get("docId") or "").upper() for m in ms if m.get("how") == gale_inbox.FETCHED_HOW}
    return bool(e and fetched) and (gale_docs.stale("TTDA", e) or e.get("doc", "").upper() not in fetched)


def key(prod, day, number=None, report=False, kind=None):
    """The gale_docs.CACHE key of a row: its date's, or the report's on
    puzzle `number`, or (kind "listener") the Saturday Times' Listener
    article of that date, apart from the daily crossword's."""
    if kind:
        return f"{prod}/{kind}/{day.isoformat()}"
    return f"{prod}/report/{number}" if report else f"{prod}/{day.isoformat()}"


def want(prod, day, docs, got, number=None, report=False, kind=None, guess=False):
    """[(prod, day, its cache entry or None, *ask)], or [] when Gale has no
    crossword that day (no report on `number`) or its document is in `got`.
    ask: (number, report), given a number (the Listener's rows), plus kind
    for the Times' Listener article. None: not looked up yet, or looked up
    by an older matcher (gale_docs.stale), or missed with pages left to preview (gale_docs.unseen). `guess`: a miss looked up before gale_docs.page_guess is
    looked up again."""
    ask = (number, report, kind) if kind else () if number is None else (number, report)
    e = docs.get(key(prod, day, number, report, kind))
    if e is None or gale_docs.stale(prod, e) or (
            e.get("why") == gale_docs.NO_CROSSWORD and (
                guess and prod in ("TGRH", "FTHA") and not e.get("guessed")
                or gale_docs.unseen(prod, day, e, kind))):
        return [(prod, day, None, *ask)]
    return [(prod, day, e, *ask)] if "doc" in e and e["doc"].upper() not in got else []


#: The Saturday Times ran the Listener as its own article from No 3,090.
TIMES_LISTENER = (datetime.date(1991, 3, 23), datetime.date(2014, 12, 31))


def times_listener_days(docs):
    """The Saturdays of TIMES_LISTENER, earliest first, but those whose
    daily lookup found Gale has no issue that day."""
    d, end, out = TIMES_LISTENER[0], TIMES_LISTENER[1], []
    while d <= end:
        if (docs.get(f"TTDA/{d.isoformat()}") or {}).get("why") != "Gale has no issue that day":
            out.append(d)
        d += datetime.timedelta(days=7)
    return out


#: A lookup Gale is known to answer (an issue-less day it says so for), asked after a 5xx.
CONTROL = ("TGRH", datetime.date(2016, 12, 25))
DAY_ALONE = "Gale answers 5xx for this day alone"


def day_alone(prod, day, ask, lookup_of, keep):
    """Whether the 5xx on a lookup of `day` is that day's alone: the control
    lookup answers. Then the day is kept in the cache as set aside (a "why"
    entry, as for a day Gale has no issue), so no plan asks for it again."""
    if (prod, day) == CONTROL:
        return False
    try:
        lookup_of(*CONTROL)
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError, KeyError):
        return False
    kind = ask[2] if len(ask) > 2 else None
    keep(key(prod, day, *ask[:2], kind), {
        "why": DAY_ALONE, "at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "matcher": gale_docs.matcher(prod, kind), **({"kind": kind} if kind else {})})
    return True


def look_up(prod, day, gale, number=None, report=False, kind=None):
    """The cache entry for `day` of `prod` (gale_docs.lookup), or for the
    report on puzzle `number` of `day` (gale_docs.lookup_report, its issue's
    date its "day"), or (kind "listener") its Times Listener article, kept
    in gale_docs.CACHE."""
    if kind:
        e = gale_docs.lookup(prod, day, gale, number, kind)
    else:
        e = (gale_docs.lookup_report if report else gale_docs.lookup)(prod, day, gale, number)
    e["at"] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    e["matcher"] = gale_docs.matcher(prod, kind)
    if kind in gale_docs.KINDS:
        e["kind"] = kind
    gale_docs.keep(key(prod, day, number, report, kind), e)
    return e


def put(body, name, folder=FETCHED_DIR):
    """Write `body` into `folder` on the Mac as `name` (whole or not at all).
    With no Mac host configured (a host that mounts the media share itself),
    through that mount: `folder` is a path under the local config's media_root
    either way."""
    q = shlex.quote
    if not HOST:
        os.makedirs(folder, exist_ok=True)
        tmp = os.path.join(folder, f".{name}.part")
        with open(tmp, "wb") as f:
            f.write(body)
        os.replace(tmp, os.path.join(folder, name))
        return
    tmp = f"{folder}/.{name}.part"
    ssh(f"mkdir -p {q(folder)} && cat > {q(tmp)} && mv -f {q(tmp)} {q(folder + '/' + name)}", input=body)


#: A contents title that is another of the Saturday Times' puzzles, so never its Listener.
NOT_LISTENER_PAGE = re.compile(r"\bcrossword\W+n[o0]\b|\bjumbo\b|\btimes ?(two|2)\b|\bconcise\b", re.IGNORECASE)


def for_listener(prod, day, e):
    """Whether a Times page asked for by number (page-N, scan-N: e's "asked") is also the Listener reader's: printed on
    the day of a Listener not yet filed, under no other puzzle's title. Its contents title is often just "Crossword",
    so the request cannot say which it is; the reader can."""
    if prod != "TTDA" or "asked" not in e:
        return False
    title = e.get("title") or ""
    if NOT_LISTENER_PAGE.search(title) and gale_docs.listener_article([title]) is None:
        return False
    import gale_listener
    row = gale_listener.by_date(gale_listener.index(times=True, fetch=False), day)
    return bool(row) and row["date"] == day and row["number"] not in gale_listener.filed_numbers()


def file_page(body, prod, day, doc, e):
    """Keep the PDF on the Mac and lay it out as issue `day`'s: a
    Listener page for its reader (a report's entry carries its issue's
    "day"), any other as that date's edition. A TGRH page is staged here
    instead, and nothing of it goes to the Mac."""
    if prod == "TGRH":
        import gale_inbox
        gale_inbox.lay_out_fetched(day, doc, body, e, prod=prod, staging=TGRH_STAGING)
        return
    put(body, f"GALE_{doc}.pdf", fetched_dir(prod, e.get("kind"), day))
    if for_listener(prod, day, e):
        put(body, f"GALE_{doc}.pdf", TIMES_LISTENER_DIR)
    if e.get("kind") in gale_docs.KINDS and e["kind"] not in (gale_docs.INDA_PRIZE_KIND, gale_docs.BEELZEBUB_KIND):
        # Not that date's edition (the daily crossword's) nor a magazine
        # page: only kept, and so, with no local layout, nothing to guard
        # when the Mac's media root is not mounted.
        return
    if prod == "LSNR":
        import gale_listener
        # In the container the Mac's media root is not mounted: the desktop's
        # standing pass reads the Fetched copy put() just wrote.
        if gale_listener.SAVED.parent.is_dir():
            gale_listener.lay_out_fetched(day, doc, body, report="day" in e)
        return
    import gale_inbox
    import page_push
    gale_inbox.lay_out_fetched(day, doc, body, e, prod=prod)
    page_push.send_soon()  # in its own thread: the PC off or slow holds up no download


def push_staged(log=print):
    """One tgrh_push pass over TGRH_STAGING; a failure never stops the fetch."""
    try:
        import tgrh_push
        return tgrh_push.push(TGRH_STAGING, log=log)
    except Exception as ex:  # the pages stay staged for the next pass
        log(f"TGRH push failed: {type(ex).__name__}: {ex}")
        return 0


_PUSHER = []


def push_soon(log=print):
    """push_staged in a thread of its own, unless one is at it: passes until one delivers nothing. A page staged as
    the last one ends goes with the next page's."""
    def passes():
        while push_staged(log):
            pass
    if not (_PUSHER and _PUSHER[0].is_alive()):
        _PUSHER[:] = [threading.Thread(target=passes, daemon=True)]
        _PUSHER[0].start()


def playing():
    """Why the gaming PC is busy, or None: desktop_busy keeps the answer for the layout that follows."""
    import desktop_busy
    import ocr_remote
    return desktop_busy.busy(ocr_remote.hosts())


def lattice_in(body):
    """Whether a page PDF holds a crossword's lattice (gale_inbox.layout_pages's "lattice")."""
    import gale_inbox
    return any(p.get("lattice") for p in gale_inbox.layout(body)[0]["pages"])


def lattice_only(body):
    """lattice_in for a scan most likely to be dropped: only the answer comes back from the gaming PC, not the page
    laid out (some 5 MB)."""
    import gale_inbox
    return gale_inbox.holds_lattice(body)


def grid_scans(prod, day, e, gale):
    """The entries to look for a grid on, entry `e`'s own indexed page having held none: the scans round it, nearest
    first, then each other candidate article's page (e["others"], gale_docs.crosswords) and the scans round that. For
    a guessed Telegraph page (gale_docs.even_guess) every candidate's own page comes before any scan round one. A scan
    already tried is not given twice."""
    tried = {tuple(e["records"]), *(tuple(r) for r in e.get("held") or ())}
    cands = [e, *(e.get("others") or ())]
    own = [(k, {**c, "how": f"indexed p.{c['page']}"}) for k, c in enumerate(cands) if k]
    guessed = gale_docs.even_guess(prod, day, e)

    def pages():
        if guessed:
            yield from own
        for k, cand in enumerate(cands):
            if k and not guessed:
                yield own[k - 1]
            for near in gale_docs.neighbour_entries(prod, day, cand, gale):
                yield k, near

    for k, near in pages():
        if tuple(near["records"]) in tried:
            continue
        tried.add(tuple(near["records"]))
        how = near["how"] if k == 0 else f"candidate {k + 1} of {len(cands)} ({cands[k]['title']}): {near['how']}"
        yield {**{f: v for f, v in near.items() if f != "others"}, "how": how}


def alert(text, quiet=False):
    """Wake the room (`quiet`: queued for its next turn); never raises."""
    print(f"ALERT: {text}", flush=True)
    wake_room.wake(f"Gale downloader: {text}" if quiet else f"Gale downloader stopped: {text}", CHANNEL, quiet=quiet)


class Search:
    """A search for `job`'s grid beside the downloads: the `scans` left to look at, and the last one whose preview showed
    a grid and which was downloaded (its entry `near` and PDF `body`) with, `done`, the future of its check."""

    def __init__(self, job, scans):
        self.job, self.scans = job, scans
        self.near = self.body = self.done = None


class Page:
    """A page run() downloaded: its plan `row`, what it is, whether its grid is still to be looked for (`check`), when
    it came (`at`) and, `done`, the future of its keeping (run's shelve)."""

    def __init__(self, row, prod, day, doc, e, url, body, check):
        self.row, self.prod, self.day, self.doc, self.e = row, prod, day, doc, e
        self.url, self.body, self.check = url, body, check
        self.at = self.done = None


def run(limit=None, dry=False, pacer=None, fetch=None, store=None, plan_of=None, got_of=None, log=print,
        fetched=FETCHED, text_of=None, skip=SKIP, lookup_of=None, keep=None, limits=LIMITS, tell=None, reload=None, broken=BROKEN,
        check_page=None, lookups_only=False, push=None, planner=None, control_of=None,
        beside=None, ahead_first=None, glance=None):
    """Fetch until `limit` downloads, no row left, or a stop. `lookups_only`
    (with a plan of rows not looked up, miss_rows): each is looked up and kept,
    nothing downloaded; `limit` counts the lookups and it ends with the last
    row. The hooks
    (`fetch(url) -> body`, `store(body, prod, day, doc, entry)`, `plan_of(got)`,
    `got_of()`, `lookup_of(prod, day)`, `fetched`, `limits`, `tell(text)`) stand
    in for Gale, the Mac, the logs and the room in the test. `planner() ->
    (got, rows)` answers for got_of and plan_of at once (Planner). `beside`: a page is laid
    out and kept in a thread while the next is downloaded (else at once). While
    an error is being tried again nothing runs beside: each page is kept
    before the next request, as the count of errors in a row needs. Returns
    (downloads, why it ended); raises Stop to stop, and Reload between two
    downloads when `reload()` says so. `glance(prod, day, entry)`: whether a scan's preview shows a grid, so that only
    such a scan is downloaded in a search for one (every scan, where a test gives none)."""
    pacer = pacer or Pacer()
    push = push or (push_staged if store is None else lambda log: None)
    check_page = (store is None and fetch is None) if check_page is None else check_page  # real runs only
    beside = store is None if beside is None else beside
    ahead_first = (AHEAD_FIRST if store is None else AHEAD) if ahead_first is None else ahead_first
    settled = False  # whether a page was kept, or found to hold no grid, yet
    kept_push = push_soon if beside and push is push_staged else push
    sessions = {}  # one per product: a session on one archive 500s on another's

    def real_fetch(url):
        prod = prod_of(url)
        sessions[prod] = sessions.get(prod) or Session(prod=prod)
        return sessions[prod].download(url)

    def fresh_session():
        sessions.clear()

    wire = threading.Lock()  # held for each request to the archive: a download and a lookup never ask at once
    fetch_alone = fetch or real_fetch
    aside = set()  # row_key of each row a 4xx set aside for this run (row_refused)
    turned = {"lookup": set(), "download": set()}  # those of them since that kind of request last worked

    def fetch(url):
        with wire:
            body = fetch_alone(url)
        turned["download"].clear()
        return body

    store = store or file_page
    plan_of = plan_of or (lambda got: plan(got, skip))
    tell = tell or (lambda text: alert(text, quiet=True))
    gale = None

    def real_lookup(prod, day, *ask):
        nonlocal gale
        gale = gale or gale_docs.Gale(wire=wire)
        return look_up(prod, day, gale, *ask)

    def real_glance(prod, day, near):
        nonlocal gale
        gale = gale or gale_docs.Gale(wire=wire)
        try:
            game_soon()
            return gale_docs.glance(prod, day, near, gale)
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as ex:
            log(f"{day}: preview of scan {near['page']}: {type(ex).__name__}: {ex}; downloading it to see")
            return True

    glance = glance or (real_glance if fetch_alone is real_fetch else lambda *near: True)

    def hold():
        """At the window's cap, wait out the window, then start a new one;
        a window past its length is ended either way."""
        cap, span = learned(limits)
        if cap is None:  # nothing to count against, and the count reads the whole download log: only start the window
            if not load(limits).get("window"):
                new_window(limits, pacer.clock())
            return
        now = pacer.clock()
        start, count = in_window(limits, fetched, now)
        count += len(jobs) + len(searches)  # downloaded, not yet noted
        if count >= cap and start + span > now:
            log(f"{count} downloads in the window since {iso(start)}, the cap is {cap}: waiting until"
                f" {iso(start + span)}")
            pacer.sleep(start + span - now)
            now = pacer.clock()
        if now >= start + span:
            new_window(limits, now)

    def refused(first, url, day, doc):
        """`first` was not the PDF. A fresh session retries at once (Gale
        logs a session out now and then); refused again, it is Gale's limit:
        recorded, then one fresh-session download every PROBE_EVERY until
        one works. The body that came; raises Stop when none did."""
        drop_ahead(failed=True)
        fresh_session()
        try:
            body = pdf_of(fetch, url, day, doc, text_of)
            record(limits, "relogins", {"at": iso(pacer.clock()), "why": str(first)})
            log(f"{day}: {first}; a fresh session got it (a logout)")
            return body
        except Stop as again:
            if not again.refused:
                raise
            return probe(again, url, day, doc)

    def probe(refusal, url, day, doc):
        """Gale's limit, `refusal` the Stop that showed it: recorded, the room
        told, then one fresh-session download every PROBE_EVERY until one
        works (a 5xx counts as still refused). The body; Stop when none did."""
        now = pacer.clock()
        start, count = in_window(limits, fetched, now)
        entry = {"at": iso(now), "in_window": count, "window_start": iso(start), "run": n,
                 "last_10min": recent(fetched, now, 600), "last_hour": recent(fetched, now, 3600),
                 "last_day": recent(fetched, now, 86400), "mean_gap_last_20": mean_gap(fetched, now),
                 "status": refusal.status, "why": str(refusal), "head": refusal.head.decode("utf-8", "replace")}
        record(limits, "refusals", entry)
        tell(f"Gale refused a download after {count} in the window since {entry['window_start']}"
             f" ({entry['last_hour']} in the last hour), in a fresh session too: {refusal}. Recorded in {limits};"
             f" trying one every {PROBE_EVERY / 60:.0f} min to time the reset. Cap now {learned(limits)[0]}.")
        log(f"refused after {count} in the window: {refusal}")
        last_refused = now
        for i in range(1, PROBE_MAX + 1):
            pacer.sleep(PROBE_EVERY)
            fresh_session()
            try:
                body = pdf_of(fetch, url, day, doc, text_of)
            except Stop as again:
                if not again.refused:
                    raise
                last_refused = pacer.clock()
                log(f"probe {i}: still refused ({again})")
                continue
            except urllib.error.HTTPError as ex:
                if not 500 <= ex.code < 600:
                    log(f"probe {i}: {type(ex).__name__}: {ex}")
                    continue
                last_refused = pacer.clock()
                log(f"probe {i}: still refused (HTTP {ex.code})")
                continue
            except (urllib.error.URLError, http.client.HTTPException, OSError) as ex:
                log(f"probe {i}: {type(ex).__name__}: {ex}")
                continue
            ok = pacer.clock()
            record(limits, "recoveries", {"refused_at": iso(now), "last_refused_at": iso(last_refused),
                                          "ok_at": iso(ok), "ok_utc": datetime.datetime.fromtimestamp(
                                              ok, datetime.timezone.utc).strftime("%H:%M"),
                                          "waited": ok - now, "since_window_start": ok - start, "probes": i})
            new_window(limits, ok)
            log(f"Gale works again at {iso(ok)} (refused still at {iso(last_refused)}); a new window starts")
            tell(f"Gale works again at {iso(ok)}, {(ok - now) / 60:.0f} min after the refusal (still refused at"
                 f" {iso(last_refused)}). Recorded in {limits}.")
            return body
        raise Stop(f"Gale still refused {PROBE_MAX * PROBE_EVERY / 3600:.0f} h after a refusal ({refusal})")

    def fetch_page(prod, day, near):
        """The PDF of entry `near` (a scan or another candidate article), paced
        and held to the window like any download."""
        hold()
        game_soon()
        pacer.wait()
        body = pdf_of(fetch, gale_docs.download_url(prod, day, near), day, near["doc"].upper(), text_of)
        pacer.finished()
        return body

    # The page known to download, asked for when two documents in a row fail; none in a test that names none.
    control_of = control_of or ((lambda: known_good(fetched)) if store is file_page else lambda: None)

    control = None  # what control_comes last asked for

    def control_comes():
        """Whether the page known to download still does, in a fresh session: then the 5xx are the documents' own."""
        nonlocal control
        control = control_of()
        if not control:
            return False
        fresh_session()
        try:
            fetch_page(*control)
        except Stop as ex:
            if not ex.refused:
                raise
            return False
        except (urllib.error.URLError, http.client.HTTPException, OSError):
            return False
        log(f"{control[0]} {control[1]} {control[2]['doc']}: a page got before still comes: not Gale's limit")
        return True

    lookup_of = lookup_of or real_lookup
    keep = keep or gale_docs.keep
    got_of = got_of or have_docs
    n, errors, idle, outages = 0, 0, 0, 0
    offline = None  # when the errors in a row began, while each is a failure to connect
    store_errors = 0  # pages in a row that could not be kept
    same = None  # (doc) while every error in the streak is a 5xx on that one document
    pending = None  # the doc skipped as broken, until a later download succeeds
    failures = (urllib.error.URLError, http.client.HTTPException, OSError, subprocess.SubprocessError)
    jobs = collections.deque()  # the pages downloaded and not yet noted, oldest first
    searches = []  # those of them whose grid is looked for beside the downloads (Search), oldest first
    mine = set()  # the documents this run got
    again, rest = [], []  # rows to try again, and those of the batch after them
    hands = concurrent.futures.ThreadPoolExecutor(1, thread_name_prefix="layout") if beside else None

    looker = concurrent.futures.ThreadPoolExecutor(1, thread_name_prefix="lookups") if beside else None
    ahead = {}  # row_key: the future of a row's lookup, made or waiting its turn in `looker`

    def drop_ahead(failed=False):
        """Take back the lookups not begun; after an archive error (`failed`) keep only those answered."""
        for k, f in list(ahead.items()):
            if f.cancel() or failed and not (f.done() and f.exception() is None):
                del ahead[k]

    def asked(ask, *args):
        """`ask(*args)`, a question to the archive's lookup session, in the thread that has it: next, before any lookup waiting."""
        if not looker:
            return ask(*args)
        drop_ahead()
        return looker.submit(ask, *args).result()

    def looked_up(prod, day, *ask):
        """The row's lookup, made ahead (next_row) or now."""
        f = ahead.pop(row_key((prod, day, None, *ask)), None)
        return f.result() if f else asked(lookup_of, prod, day, *ask)

    def next_row(todo):
        """Which of `todo` to go on with: the first whose entry is known or looked up, else the first. The lookups of the
        next LOOK_AHEAD rows are put in hand, but not while an error is being tried again."""
        if not looker or dry or lookups_only or errors or outages:
            return 0
        room = LOOK_AHEAD if limit is None else min(LOOK_AHEAD, limit - n - len(jobs) - len(searches))
        for prod, day, e, *ask in todo[:max(room, 0)]:
            k = row_key((prod, day, e, *ask))
            if e is None and k not in ahead:
                ahead[k] = looker.submit(lookup_of, prod, day, *ask)
        return next((i for i, r in enumerate(todo[:max(room, 0)])
                     if r[2] is not None or row_key(r) in ahead and ahead[row_key(r)].done()), 0)

    def top_up(todo):
        """More of the plan's rows when few are left of a batch, so that the lookups go on over its end."""
        nonlocal got
        while looker and planner and not (dry or errors or outages) and len(todo) < LOOK_AHEAD and getattr(planner, "rows", None):
            more, rows = planner()
            got = got | more | mine | parked(broken, pacer.clock())
            held = {row_key(r) for r in todo} | aside
            todo += [r for r in rows if row_key(r) not in held]

    downloading = [0.0]  # when the last download or lookup was about to start
    over = threading.Event()

    def watch_games():
        """Keep the PC's answer to whether a game is on fresh while pages come, in a thread of its own: the PC takes
        ten seconds or more to say, and each check of a page waited for it (half the layout thread's time,
        2026-12-27). While one probe runs, the last answer stands (desktop_busy.busy)."""
        while not over.wait(2.0):
            if time.time() - downloading[0] < 300:  # a date's lookup may preview two dozen pages
                with contextlib.suppress(OSError, ValueError, subprocess.SubprocessError):
                    playing()

    def game_soon():
        downloading[0] = time.time()

    if hands:
        threading.Thread(target=watch_games, daemon=True, name="games").start()

    def shelve(job):
        """Lay job's page out and keep it; False, and nothing kept, when its page should hold a grid and does not."""
        if job.check and not lattice_in(job.body):
            return False
        store(job.body, job.prod, job.day, job.doc, job.e)
        if job.prod == "TGRH":
            kept_push(log)
        return True

    def submit(job):
        job.at = pacer.clock()
        if hands:
            job.done = hands.submit(shelve, job)
        else:
            job.done = concurrent.futures.Future()
            try:
                job.done.set_result(shelve(job))
            except failures as ex:
                job.done.set_exception(ex)
        jobs.append(job)

    def landed(job):
        nonlocal n, errors, same, pending, store_errors
        errors, same, pending, store_errors = 0, None, None, 0
        got.add(job.doc)
        mine.add(job.doc)
        if any(b["doc"] == job.doc for b in load(broken).get("docs", ())):  # a parked page came at last
            unrecord(broken, "docs", job.doc)
        note(job.doc, job.day, f"GALE_{job.doc}.pdf", fetched, job.at, job.prod)
        n += 1
        log(f"{datetime.datetime.now():%H:%M:%S} got {job.prod} {job.day} {job.doc} ({len(job.body):,} bytes) [{n}]")

    def settle(job):
        """Note `job`'s page once it is kept, or search for its grid when its page holds none."""
        nonlocal settled
        jobs.remove(job)
        ex = job.done.exception()
        settled = True
        if ex is None:
            landed(job) if job.done.result() else search(job)
        elif isinstance(ex, failures):
            unkept(job, ex)
        else:
            raise ex

    def settle_kept():
        """Settle every page but those whose grid is to be searched for."""
        for job in list(jobs):
            if job in jobs and (job.done.exception() is not None or job.done.result()):
                settle(job)

    def settle_ready():
        """Settle the pages done, and the oldest while AHEAD wait; then one search goes on, a download each time, so
        that the rows and the searches take turns, and the oldest while SEARCHES are open."""
        while jobs and not again and (
                jobs[0].done.done() or len(jobs) >= (AHEAD if settled else ahead_first)):
            settle(jobs[0])
        turn = True
        while searches and not again and not errors:
            ready = next((s for s in searches if s.done is None or s.done.done()), None)
            if len(searches) < SEARCHES and not (ready and turn):
                break
            advance(ready or searches[0])
            turn = False

    def settle_all():
        while (jobs or searches) and not again:
            if jobs:
                settle(jobs[0])
            else:
                advance(searches[0])

    def unkept(job, ex):
        """`job`'s page came but could not be kept: its row is tried again after a wait."""
        nonlocal store_errors
        store_errors += 1
        log(f"{job.day} {job.doc}: {type(ex).__name__}: {ex} (error {store_errors}/{MAX_ERRORS})")
        if store_errors >= MAX_ERRORS:
            raise Stop(f"{MAX_ERRORS} errors in a row, the last {type(ex).__name__}: {ex}")
        again.append(job.row)
        fresh_session()
        pacer.sleep(BACKOFF * store_errors)

    def search(job):
        """`job`'s page holds no grid: the pages grid_scans gives are tried, beside the next rows' downloads (advance),
        or at once while an error is being tried again."""
        nonlocal gale
        gale = gale or gale_docs.Gale(wire=wire)
        s = Search(job, grid_scans(job.prod, job.day, job.e, gale))
        searches.append(s)
        while s in searches and (errors or not hands):
            advance(s)

    def advance(s):
        """The next step of search `s`: its last scan's check is waited for; that scan is kept when it holds a grid, else
        the next whose preview shows one (glance) is downloaded, and after the last the page it began with is kept after all."""
        job = s.job
        try:
            found = bool(s.done and s.done.result())
            if not found:
                s.near = asked(lambda: next((near for near in s.scans if glance(job.prod, job.day, near)), None))
            if s.near and not found:
                s.body = fetch_page(job.prod, job.day, s.near)
                s.done = hands.submit(lattice_only, s.body) if hands else concurrent.futures.Future()
                if not hands:
                    s.done.set_result(lattice_only(s.body))
                return
        except Stop:
            raise
        except failures as ex:
            searches.remove(s)
            body = failed(ex, job.row, job.url, job.day, job.doc)
            if body is not None:
                submit(Page(job.row, job.prod, job.day, job.doc, job.e, job.url, body, False))
                settle(jobs[-1])
            return
        searches.remove(s)
        if found:
            log(f"{job.day} {s.near['doc']}: grid on {s.near['how']}")
        searched(job, *((s.body, s.near) if found else ()))

    def searched(job, body=None, chosen=None):
        """Keep the page the search for `job`'s grid ended on: `chosen`, its PDF `body`, or `job`'s own."""
        prod, day, doc, e = job.prod, job.day, job.doc, job.e
        if chosen:
            if chosen["doc"].upper() != doc:
                # Another candidate's page holds it: the cache names that article now.
                asked = {"kind": f"page-{e['asked']}"} if "asked" in e else {}
                chosen = {**chosen, **{k: e[k] for k in ("asked", "alone", "held") if asked and k in e}}
                keep(key(prod, day, **asked), {**{k: v for k, v in chosen.items() if k != "how"},
                                               "at": e.get("at"), "matcher": e.get("matcher")})
                got.add(doc)
                mine.add(doc)
                doc = chosen["doc"].upper()
            # A page asked for stays one, whichever scan its grid was found on (for_listener).
            e = {**({"asked": e["asked"]} if "asked" in e else {}), **chosen}
        else:
            tried = 1 + len(e.get("others") or ())
            if e.get("how") == "page guess":  # looked up again, by previews (gale_docs.stale)
                keep(key(prod, day), {**e, "gridless": True})
            e = {**e, "how": f"no lattice on the pages of {tried} candidate article{'s' * (tried > 1)}"
                             f" or {gale_docs.NEIGHBOURS} scans either side of each"}
            log(f"{day} {doc}: {e['how']}")
        submit(Page(job.row, prod, day, doc, e, job.url, body or job.body, False))
        if errors or not hands:
            settle(jobs[-1])

    def count_error(ex, what):
        """Count archive error `ex` in the row of them, and whether none of that row was answered (offline)."""
        nonlocal errors, offline
        drop_ahead(failed=True)
        began = offline if errors else pacer.clock()
        offline = began if unreachable(ex) else None
        errors += 1
        log(f"{what}{type(ex).__name__}: {ex} (error {errors}/{MAX_ERRORS})")

    def wait_error(ex, of=""):
        """Wait before the row that got `ex` is tried again: a backoff, then OFFLINE_WAITS while nothing answers.
        Raises Stop when the errors in a row are too many."""
        nonlocal gale
        if errors < MAX_ERRORS:
            pacer.sleep(BACKOFF * errors)
            return
        last = f"the last {of}{type(ex).__name__}: {ex}"
        if offline is None:
            raise Stop(f"{MAX_ERRORS} errors in a row, {last}")
        down, turn = (pacer.clock() - offline) / 60, errors - MAX_ERRORS
        if turn >= len(OFFLINE_WAITS):
            raise Stop(f"no connection to the archive for {down:.0f} min, {errors} errors in a row, {last}")
        log(f"no connection to the archive for {down:.0f} min; waiting {OFFLINE_WAITS[turn] / 60:.0f} min, then trying"
            f" again in a fresh session (long wait {turn + 1}/{len(OFFLINE_WAITS)})")
        fresh_session()
        gale = None
        pacer.sleep(OFFLINE_WAITS[turn])

    def set_aside(ex, row, asked, what):
        """`row`'s `asked` ("lookup" or "download") got a 4xx: not asked again this run. Raises Stop when MAX_ERRORS
        different rows in a row got one, as then it is the address that changed."""
        nonlocal errors, same
        aside.add(row_key(row))
        turned[asked].add(row_key(row))
        log(f"{what}{ex}; this row is set aside for this run")
        if len(turned[asked]) >= MAX_ERRORS:
            raise Stop(f"{len(turned[asked])} different rows in a row got a 4xx to their {asked}, the last {ex}:"
                       f" the address has changed")
        errors, same = 0, None  # the archive answered

    def failed(ex, row, url, day, doc):
        """The archive did not give `doc`: counted, waited out or taken for its limit, and the row tried again (None);
        or its PDF, when a probe of the limit got it."""
        nonlocal errors, same, pending
        settle_kept()  # they came before this error: the streak starts after them
        if row_refused(ex):
            set_aside(ex, row, "download", f"{day} {doc}: ")
            return None
        count_error(ex, f"{day} {doc}: ")
        status = getattr(ex, "code", None)
        five = isinstance(status, int) and 500 <= status < 600
        same = doc if five and same in (None, doc) else False
        again.append(row)
        if errors >= MAX_ERRORS and same == doc and pending and not control_comes():
            # A second document in a row with nothing between: Gale is failing
            # broadly (its cap, an outage), so the first was not broken either.
            unrecord(broken, "docs", pending)
            log(f"{day} {doc}: HTTP {status} again with no download in between; {pending} is not"
                f" broken after all, this is Gale's limit")
            pending, errors, same = None, 0, None
            fresh_session()
            limit_shown = Stop(f"Gale answered HTTP {status} on two documents in a row ({ex})",
                               refused=True, status=status)
            if control:  # probed with the page known to download: `doc` may never come, limit or none
                good, good_day, near = control
                probe(limit_shown, gale_docs.download_url(good, good_day, near), good_day, near["doc"].upper())
                pacer.finished()
                return None
            body = probe(limit_shown, url, day, doc)
            pacer.finished()
            again.remove(row)
            return body
        if errors >= MAX_ERRORS and same == doc:
            pending = doc
            park(broken, {"doc": doc, "prod": row[0], "day": str(day), "status": status, "at": iso(pacer.clock())})
            log(f"{day} {doc}: HTTP {status} {errors} times in a row; parked, asked again later ({broken})")
            errors, same = 0, None
            return None
        fresh_session()
        wait_error(ex)
        return None  # the row is still wanted

    def fetch_rows():
        """Until `limit`, no row left, a stop or a reload."""
        nonlocal n, errors, idle, outages, same, gale, got, rest
        while limit is None or n < limit:
            if reload and reload():
                raise Reload("reload asked")
            if planner and (again or rest):  # what is left of the batch, the rows that failed first
                todo, rest = again + rest, []
                got |= parked(broken, pacer.clock())
            elif planner:
                got, todo = planner()
                got |= mine | parked(broken, pacer.clock())
            else:
                got = got_of() | parked(broken, pacer.clock())
                todo = plan_of(got)
            todo = [r for r in todo if row_key(r) not in aside]
            if not planner:
                todo = todo[:REPLAN]
            again.clear()
            if not todo:
                if planner and aside and getattr(planner, "rows", None):  # a batch of rows set aside, with more behind it
                    continue
                if lookups_only:
                    return n, "no stale miss left"
                settle_all()
                if again:
                    continue
                idle += 1
                if idle > IDLE_MAX:
                    return n, f"no row to fetch after {IDLE_MAX} waits"
                log(f"no row to fetch; waiting {IDLE:.0f}s ({idle}/{IDLE_MAX})")
                pacer.sleep(IDLE)
                continue
            idle = 0
            todo = list(todo)
            while todo:
                if limit is not None and n + len(jobs) + len(searches) >= limit:
                    settle_all()
                    if n >= limit:
                        break
                if reload and reload():
                    raise Reload("reload asked")
                if not errors:
                    settle_ready()
                if again:  # a page before this one is to be tried again first
                    rest = todo
                    break
                top_up(todo)
                row = todo.pop(next_row(todo))
                prod, day, e, *ask = row
                if e is None:
                    if dry:
                        log(f"would look up {prod} {day}{' report' if ask[1:2] == [True] else ''}{' Listener article' if ask[2:] else ''}"
                            f"{'' if lookups_only else ', then fetch it'}")
                        continue
                    game_soon()
                    try:
                        e = looked_up(prod, day, *ask)
                        dir_cache._trim_heap()  # a miss reads the lookup cache for the neighbouring weeks' pages
                    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError, KeyError) as ex:
                        if outage_of(ex) and day_alone(prod, day, ask, functools.partial(asked, lookup_of), keep):
                            log(f"{day}: Gale answers 5xx for this day alone; set aside")
                            continue
                        settle_kept()
                        if row_refused(ex):
                            set_aside(ex, row, "lookup", f"{day}: lookup ")
                            continue
                        again.append(row)
                        rest = todo
                        if outage_of(ex):
                            drop_ahead(failed=True)
                            outages += 1
                            log(f"{day}: lookup {type(ex).__name__}: {ex} (Gale outage {outages}/{len(OUTAGE_WAITS)})")
                            if outages > len(OUTAGE_WAITS):
                                raise Stop(f"Gale answered 5xx for {sum(OUTAGE_WAITS) // 60} min, the last a lookup's {ex}")
                            gale = None
                            pacer.sleep(OUTAGE_WAITS[outages - 1])
                            break
                        count_error(ex, f"{day}: lookup ")
                        same = False
                        gale = None
                        wait_error(ex, "a lookup's ")
                        break
                    outages = 0
                    turned["lookup"].clear()
                    if lookups_only:
                        n, errors = n + 1, 0
                        log(f"{prod} {day}: {e.get('why') or 'found ' + e['doc'] + ' ' + repr(e.get('title'))} [{n}]")
                        continue
                    if "doc" not in e:
                        log(f"{day}: {e.get('why')}")
                        continue
                    looked = True
                    row = (prod, day, e, *ask)
                else:
                    looked = False
                doc = e["doc"].upper()
                if doc in got or any(doc == job.doc for job in (*jobs, *(s.job for s in searches))):
                    if looked:
                        # Logged so a long run of re-checks is not read as a stall.
                        log(f"{prod} {day}: looked up again, {doc} already got")
                    continue
                # A report is printed in a later issue than its puzzle's.
                day = datetime.date.fromisoformat(e["day"]) if "day" in e else day
                url = gale_docs.download_url(prod, day, e)
                if dry:
                    log(f"would fetch {prod} {day} {doc} {e.get('title', '')}")
                    n += 1
                    continue
                while prod == "TGRH" and (held := staged_bytes()) >= STAGING_MAX:
                    push(log)
                    if staged_bytes() < STAGING_MAX:
                        break
                    log(f"paused: {TGRH_STAGING} holds {held / 1e9:.1f} GB (limit {STAGING_MAX / 1e9:.0f} GB);"
                        f" looking again in {IDLE:.0f}s")
                    pacer.sleep(IDLE)
                hold()
                game_soon()
                pacer.wait()
                check = bool(check_page and not e.get("kind") and "day" not in e and not e.get("exact"))
                try:
                    try:
                        body = pdf_of(fetch, url, day, doc, text_of)
                    except Stop as first:
                        if not first.refused:
                            raise
                        settle_kept()
                        body = refused(first, url, day, doc)
                    pacer.finished()
                except Stop:
                    raise
                except failures as ex:
                    body, check = failed(ex, row, url, day, doc), False
                if body is not None:
                    submit(Page(row, prod, day, doc, e, url, body, check))
                    if errors or not hands:
                        settle(jobs[-1])
                if again:
                    rest = todo
                    break
            if dry:
                return n, "dry run: one plan shown"
        return n, f"reached --max {limit}"

    got = set()
    try:
        return fetch_rows()
    finally:
        # However it ends, the pages already down are kept and noted; nothing more is asked of the archive.
        for job in list(jobs):
            try:
                if job.done.result():
                    landed(job)
            except Exception as ex:  # its row is planned again
                log(f"{job.day} {job.doc}: not kept: {type(ex).__name__}: {ex}")
        over.set()
        if looker:
            looker.shutdown(cancel_futures=True)
        if hands:
            hands.shutdown()
            for t in _PUSHER:
                t.join(PUSH_WAIT)


def miss_rows(prod, docs=None):
    """[(prod, day, None)] for each date of `prod` whose contents were found
    to hold no crossword by an older matcher (gale_docs.stale), oldest first."""
    docs = gale_docs.load() if docs is None else docs
    return [(prod, datetime.date.fromisoformat(k.split("/")[1]), None) for k, e in sorted(docs.items())
            if k.startswith(f"{prod}/") and k.count("/") == 1
            and e.get("why") == gale_docs.NO_CROSSWORD and gale_docs.stale(prod, e)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--max", type=int, help="stop after this many downloads")
    ap.add_argument("--skip", type=int, default=SKIP, help=f"pass over this many next-up rows first (default {SKIP})")
    ap.add_argument("--dry-run", action="store_true", help="list what would be fetched")
    ap.add_argument("--only", metavar="PRODS", help="fetch only the rows of these comma-separated products"
                    " (TGRH,FTHA,INDA,STHA,TLSH,TTDA,LSNR)")
    ap.add_argument("--solutions", metavar="PRODS", help="fetch only the editions printing the solutions of unanswered"
                    " puzzles (gale_solutions), of these comma-separated products (TGRH,FTHA,INDA,STHA,TTDA; ALL for every one)")
    ap.add_argument("--years", nargs=2, type=int, metavar=("FIRST", "LAST"), help="with --solutions: only these years")
    ap.add_argument("--lookups-only", metavar="PROD", help="download nothing: look up again this product's dates"
                    " whose contents an older matcher found no crossword in, then end")
    ap.add_argument("--plan-to", metavar="FILE", help="write the documents got and the next rows to FILE, pickled,"
                    " and end (planned)")
    ap.add_argument("--window", nargs=2, metavar=("START", "BEFORE"),
                    help="start the count window at ISO time START with BEFORE downloads made elsewhere, then run")
    a = ap.parse_args(argv)
    products = None
    if a.only is not None:
        import gale_inbox
        products = set(a.only.split(","))
        unknown = products - {"TTDA", "LSNR", *gale_inbox.OTHERS}
        if unknown:
            ap.error(f"--only: unknown product {', '.join(map(repr, sorted(unknown)))}")
        if a.solutions or a.lookups_only:
            ap.error("--only goes with neither --solutions (which names its own products) nor --lookups-only")
    if a.plan_to:
        import gale_inbox
        import puzzle_paths
        parent = os.getppid()
        # This process takes the turn, never the run that waits for it; a wait whose run has gone ends.
        with whole_set.turn("the Gale downloader's plan", wanted=lambda: os.getppid() == parent, most_held=PLAN_HOLDS):
            Path(a.plan_to).with_suffix(".began").touch()
            gale_inbox.filed_as_of("origin/master")  # what is filed now, not when this tree was last moved, and no stat
            with puzzle_paths.holding():  # the list of filed puzzles is read once, not nine times (18 of 32 minutes, 2026-12-27)
                Path(a.plan_to).write_bytes(pickle.dumps(plan_now(a.skip, products)))
        return 0
    sys.stdout.reconfigure(line_buffering=True)
    for log in (FETCHED, gale_docs.CACHE):
        gale_docs.compact(log)  # once a run, if many lines have piled up
    if a.window:
        new_window(LIMITS, stamp(a.window[0]), int(a.window[1]))
    cap, span = learned()
    start, count = in_window(LIMITS, FETCHED, time.time())
    print(f"=== Gale downloads from {datetime.datetime.now():%F %T}: gap {GAP[0]:.0f}-{GAP[1]:.0f}s, "
          f"<= {WINDOW_MAX}/{WINDOW:.0f}s, cap {cap} a {span / 3600:.1f} h window ({count} in the one since "
          f"{iso(start)}), next-up rows from {a.skip + 1} ===")
    # SIGHUP (or the watcher: this script or a module it imports itself moved on origin/master) reloads. Every
    # wait is cut short by it, as a download in flight is not.
    asked = threading.Event()
    signal.signal(signal.SIGHUP, lambda *_: asked.set())
    tools = Path(__file__).resolve().parent
    watcher = (hot_reload.Watcher(tools.parent, closure=hot_reload.own_code(tools, "gale_fetch.py")).start()
               if hot_reload.enabled() else None)

    def reload():
        return asked.is_set() or bool(watcher and watcher.hit)

    def nap(seconds):
        end = time.time() + seconds
        while (left := end - time.time()) > 0:
            if reload():
                raise Reload("reload asked")
            asked.wait(min(left, 5.0))

    planner = None
    try:
        only = None if not a.solutions or a.solutions == "ALL" else set(a.solutions.split(","))
        plan_of = (lambda got: solution_rows(got, prods=only, years=a.years)) if a.solutions else None
        asked_for = (a.skip, tuple(sorted(products or ())))
        if not a.solutions and not a.lookups_only:
            planner = Planner(lambda: planned(a.skip, products), nap, None if a.dry_run else restore(asked_for),
                              key=None if a.dry_run else asked_for)
        more = {"planner": planner} if planner else {}
        if a.lookups_only:
            plan_of = lambda got: miss_rows(a.lookups_only)
            print(f"{len(miss_rows(a.lookups_only))} {a.lookups_only} dates to look up again; no downloads")
            more = {"lookups_only": True, "got_of": set}
        n, why = run(a.max, a.dry_run, pacer=Pacer(sleep=nap), skip=a.skip, reload=reload, plan_of=plan_of, **more)
    except Reload:
        why = "SIGHUP" if asked.is_set() else f"origin/master changed {hot_reload.summary(watcher.hit)}"
        print(f"reload: {why}; exiting {hot_reload.RELOAD_RC} for the wrapper to move the tree and start again", flush=True)
        return hot_reload.RELOAD_RC
    except Stop as e:
        alert(f"{e}. Nothing more is fetched until it is restarted.")
        return 2
    finally:
        if planner:
            planner.leave()
    print(f"=== done: {n} {'looked up' if a.lookups_only else 'downloaded'}; {why} ===")
    return 0


if __name__ == "__main__":
    import reader_env
    reader_env.enter()  # a layout is read on the desktop only from the readers' Python
    sys.exit(main())
