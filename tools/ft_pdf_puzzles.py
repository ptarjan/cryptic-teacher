#!/usr/bin/env python3
"""File the Financial Times cryptic from the FT's own printable PDFs.

    python3 tools/ft_pdf_puzzles.py index              # list every PDF Wayback knows of
    python3 tools/ft_pdf_puzzles.py orphans            # and the PDFs no page links
    python3 tools/ft_pdf_puzzles.py unlisted [--numbers A-B]  # CDX-search the preamble backlog's PDFs
    python3 tools/ft_pdf_puzzles.py fetch [--limit N]  # download them
    python3 tools/ft_pdf_puzzles.py file [--limit N] [--dry-run] [--numbers A-B]

From 2006 to 2012 www.ft.com/arts/crossword linked each day's puzzle as a PDF
on media.ft.com ("June 15 2010: Puzzle 13,412"). Wayback holds the page, and
media.ft.com still serves many of the PDFs; where it answers 403, Wayback's own
copy of the PDF is tried. The PDF is text, not a scan: pypdf reads the clue
list, and the grid is vector art (a white square, then one filled rectangle per
black cell) read straight out of the page's content stream, so the black
squares are the FT's own. Where that art is missing or misread, the grid is the
one the solution a later PDF prints draws, else the one the clue list's
numbering fits, filed only when exactly one does. A list printed with no
numbers (a jigsaw, a carte blanche) is put on its lights by ft_pdf_jigsaw.py.

The answers are fifteensquared's: its write-ups of these years print the light
number and the answer but seldom the clue. Each light the PDF lists is looked
up under its number in the post, and its answer is the run of capitals the
PDF's enumeration counts word for word. The answers are filed only when every
light has one and every answer writes into the PDF's grid with each crossing
agreeing; otherwise the puzzle files unsolved, because only the clues are
mandatory and the nightly backfill solves it. The grid's own numbering must
match the PDF's clue numbers and enumerations first, which checks the geometry
independently of the blog.

Three steps, each reading the one before off disk, so a run killed anywhere
resumes: index.json, then pdf/<number>.pdf, then puzzles/.

The PDFs and posts are on the media disk, which is slow and is spared: what is
held comes off tools/media_manifest.py's manifests, the index and ledgers live
beside them on the SSD, and each PDF and post that must be read is read there
once and kept on the SSD (local_bytes). A refusal is remembered with what it
was judged on (judged_on), and what a PDF prints as solutions with the PDF and
reader that read it (printed_of), so a run with nothing new opens nothing on
the media disk.
"""
import argparse
import collections
import datetime
import errno
import functools
import hashlib
import html
import http.client
import importlib.metadata
import io
import json
import os
import re
import sys
import time
import urllib.error
from pathlib import Path
import fetch_fifteensquared as fsq
import file_blog_puzzles
import filing
import ft_pdf_failed
import json_merge
import ft_pdf_jigsaw
import ft_puzzles
import http_fetch
import media_manifest
import parse_timesforthetimes as tftt
import pdf_matrix
import puzzle_integrity
import puzzle_paths
import groups  # linked answers: join_shared
import reconstruct_grid as rg
import clue_text
import downloads
import enumeration
import times_grids as tg
from fetch_puzzle import puzzle_path
from puzzle_write import write_puzzle_file
from groups import pointer_target

TOOLS = Path(__file__).resolve().parent

SERIES = "ftcryptic"
CACHE = downloads.FT_PDF
INDEX = CACHE / "index.json"
PDFS = CACHE / "pdf"
LEDGER = CACHE / "attempts.jsonl"
GENERATOR = "tools/ft_pdf_puzzles.py"
#: The acquirer a puzzle names when its PDF came from Wayback, not media.ft.com.
GENERATOR_WAYBACK = "tools/ft_pdf_puzzles.py --wayback"
#: Seconds between two reads of the media disk (local_bytes).
READ_PAUSE = 0.5
#: The tools/ files that can change a refusal's verdict (parser_version). Not
#: the whole import closure, which reaches nearly every module here.
PARSER_FILES = ("ft_pdf_puzzles.py", "filing.py", "file_blog_puzzles.py", "reconstruct_grid.py",
                "parse_timesforthetimes.py", "times_grids.py", "ft_puzzles.py", "groups.py",
                "enumeration.py", "clue_text.py", "pdf_matrix.py", "ft_pdf_jigsaw.py", "jigsaw_fit.py",
                "data/lexicon.tsv")
#: And the write gate's, for a refusal it made (a "write-*" cause).
GATE_FILES = ("puzzle_integrity.py", "integrity_dates.py", "puzzle_schema.py")
#: The files that can change what solution_rows reads off a PDF.
PRINTER_FILES = ("ft_pdf_puzzles.py", "pdf_matrix.py")
CDX = "https://web.archive.org/cdx/search/cdx"
#: The listing's address changed with the site: /arts/crossword to 2013, then
#: /life-arts/crossword, then /crossword, which listed PDFs to early 2018 and
#: after that only article pages (no PDF to link).
PAGES = ("ft.com/arts/crossword", "www.ft.com/arts/crossword*",
         "ft.com/life-arts/crossword", "ft.com/crossword")
#: The listing links no PDF once the puzzles went interactive: its 2019 and
#: later captures list article pages only (checked at 2019-06, 2021-05, 2023-06).
LISTING_UNTIL = "20190101"

#: "June 15 2010: Puzzle 13,412". Until 2009 the link is to an article page
#: (/cms/s/2/<id>.html) that carries the PDF's link; from 2010, to the PDF.
#: The Polymath and the weekend specials are their own numbering and are not
#: listed.
#: From 2013 the PDF sits on im.ft-static.com (content/images/<uuid>.pdf) and,
#: from 2018, on prod-upp-image-read.ft.com/<uuid> (a PDF with no extension).
LINK = re.compile(r'href="(?:https?://web\.archive\.org/web/\d+/)?((?:https?://[a-z.]*ft\.com(?::80)?)?'
                  r'/cms/[^"]+?\.(?:pdf|html)|https?://(?:im\.ft-static\.com/content/images/|'
                  r'prod-upp-image-read\.ft\.com/)[0-9a-f-]{36}(?:\.pdf)?)"[^>]*>\s*'
                  r'([A-Z][a-z]+ \d{1,2},? \d{4})\s*:\s*'
                  r'Puzzle\s+(?:No\.?\s*)?(\d{1,2},?\d{3})\s*<')
#: The same PDF files sit on both hosts under one UUID; Wayback captured the
#: second (im.ft-static.com) in later years too.
#: im.ft-static.com is too big to scan as one prefix, so it is asked one hex
#: digit of the UUID at a time (the paths are content/images/<uuid>...).
PDF_HOSTS = ("media.ft.com/cms/*",) + tuple(
    f"im.ft-static.com/content/images/{c}*" for c in "0123456789abcdef")
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
#: Captures from 2014 on are left to a later cross-check.
ORPHAN_YEARS = range(2006, 2014)
#: A crossword's size; the Polymath, specials and scans are far off it.
ORPHAN_BYTES = (20_000, 150_000)
CROSSWORD_NO = re.compile(r"CROSSWORD\s*No\.?\s*(\d{1,2},?\d{3})", re.IGNORECASE)
PDF_IN_PAGE = re.compile(r'(?:https?://media\.ft\.com)?/cms/[0-9a-f\-]{36}\.pdf')


# ------------------------------------------------------------------ http

def get_capture(url, log=print):
    """The PDF at `url` through Wayback: each capture of that exact URL, newest
    first, until one arrives whole (a capture's body can be cut at the same
    byte every time, where another capture of the same file is whole). The
    first cut-short capture is resumed by Range inside get(); None if no
    capture gives a PDF."""
    rows = json.loads(get(f"{CDX}?url={url}&output=json&fl=timestamp&filter=statuscode:200",
                          timeout=90, tries=2).decode() or "[]")[1:]
    for (ts,) in sorted(rows, reverse=True)[:6]:
        try:
            data = get(f"https://web.archive.org/web/{ts}id_/{url}", timeout=60, tries=2)
        except Exception as e:
            log(f"  {url} @{ts}: {type(e).__name__}")
            continue
        if data[:5] == b"%PDF-" and b"%%EOF" in data[-1024:]:
            return data
    return None


def get(url, timeout=60, tries=3):
    """The bytes at url, paced and resumed by tools/http_fetch.py; raises the last error. Wayback
    refuses connections outright for a while once pressed, so its retries wait longer."""
    return http_fetch.polite_bytes(url, timeout=timeout, backoff=(30, 60)[:tries - 1])


# ------------------------------------------------------------------ index

def page_links(page_html):
    """[(number, print date ISO, pdf url)] linked from one crossword page."""
    out = []
    for url, day, number in LINK.findall(page_html):
        try:
            d = datetime.datetime.strptime(day.replace(",", ""), "%B %d %Y").date()
        except ValueError:
            continue
        url = url.replace(":80/", "/")
        if url.startswith("/"):
            url = "http://www.ft.com" + url
        out.append((int(number.replace(",", "")), d.isoformat(), url))
    return out


def captures():
    """Every distinct Wayback capture of the crossword page: [(timestamp, url)]."""
    seen, out = set(), []
    for page in PAGES:
        rows = json.loads(get(f"{CDX}?url={page}&output=json&filter=statuscode:200"
                              f"&collapse=digest&limit=20000&to={LISTING_UNTIL}", timeout=180) or b"[]")
        for ts, orig in ((r[1], r[2]) for r in rows[1:]):
            if (ts, orig) not in seen:
                seen.add((ts, orig))
                out.append((ts, orig))
    return sorted(out)


def index(log=print, stride_days=0):
    """Read every capture into index.json: {number: {date, url}}. Captures
    already read are skipped on a rerun. A page lists three weeks or more of
    PDFs, so `stride_days` skips a capture that comes less than that many days
    after the last one read or already held: one request per stride, not per
    capture. A number the strided run leaves out is read by a rerun at 0."""
    index_file = local(INDEX)
    index_file.parent.mkdir(parents=True, exist_ok=True)
    idx = json.loads(index_file.read_text()) if index_file.exists() else {"puzzles": {}, "read": []}
    done = set(idx["read"])
    caps = captures()
    log(f"{len(caps)} capture(s) of the crossword page, {len(done)} already read")
    last = None
    for ts, orig in caps:
        key = f"{ts} {orig}"
        when = datetime.datetime.strptime(ts[:8], "%Y%m%d")
        if key in done:
            last = when
            continue
        if stride_days and last and (when - last).days < stride_days:
            continue
        last = when
        try:
            page = get(f"https://web.archive.org/web/{ts}id_/{orig}", timeout=90).decode("utf-8", "replace")
        except Exception as e:                    # one dead capture is one capture
            log(f"  {ts}: {type(e).__name__}: {e}")
            continue
        for number, day, url in page_links(page):
            idx["puzzles"].setdefault(str(number), {"date": day, "url": url})
        idx["read"].append(key)
        index_file.write_text(json.dumps(idx, indent=0, sort_keys=True))
    log(f"index: {len(idx['puzzles'])} puzzle PDF(s)")
    return idx


# ------------------------------------------------------------------ orphans

# A host-year whose CDX query 503s/504s is asked again, up to this many rounds.
CDX_ROUNDS = 4
CDX_RETRY_PAUSE = 120


def media_pdfs(hosts=PDF_HOSTS, spans=None, cache_name="orphans_cdx.json"):
    """[(timestamp, url)] of every PDF Wayback holds at a crossword's size on
    either FT host, one per UUID, captured 2006-2013 (or in `spans`, a list of
    (from, to) timestamps). The CDX reply can be cut short, so it is read line
    by line, one host and span at a time."""
    out = {}
    spans = spans or [(f"{year}0101", f"{year}1231") for year in ORPHAN_YEARS]
    cache_file = CACHE / cache_name      # finished pages survive a killed run
    cache = json.loads(cache_file.read_text()) if cache_file.exists() else {"pages": {}, "rows": {}}

    def save():
        CACHE.mkdir(parents=True, exist_ok=True)
        json_merge.write_atomic(cache_file, json.dumps(cache), sync=False)

    # A task is (host, lo, hi, page); page None means "ask how many pages
    # first" (showNumPages), which the server answers in seconds even when the
    # whole-span query 502s. Each page is then a small query of its own.
    todo = [(host, lo, hi, None) for host in hosts for lo, hi in spans]
    for rnd in range(CDX_ROUNDS):
        failed = []
        queue = list(todo)
        while queue:
            host, lo, hi, page = queue.pop(0)
            span = f"url={host}&from={lo}&to={hi}"
            key = f"{host} {lo} {page}"
            if page is None and f"{host} {lo}" in cache["pages"]:
                queue += [(host, lo, hi, p) for p in range(cache["pages"][f"{host} {lo}"])]
                continue
            if page is not None and key in cache["rows"]:
                continue
            try:
                if page is None:
                    n = int(get(f"{CDX}?{span}&showNumPages=true", timeout=90,
                                tries=1).decode().strip() or 0)
                    print(f"  CDX {host} {lo[:4]}: {n} page(s)")
                    cache["pages"][f"{host} {lo}"] = n
                    save()
                    queue += [(host, lo, hi, p) for p in range(n)]
                    continue
                # Only the three fields used, no collapse (it makes a wildcard
                # host scan far slower).
                text = get(f"{CDX}?{span}&output=json&fl=timestamp,original,length"
                           f"&filter=mimetype:application/pdf&filter=statuscode:200"
                           f"&page={page}", timeout=120, tries=1).decode("utf-8", "replace")
            except Exception as e:
                print(f"  CDX {host} {lo}-{hi} page {page}: {type(e).__name__}: {e}")
                failed.append((host, lo, hi, page))
                continue
            found = []
            for ln in text.splitlines():
                try:
                    r = json.loads(ln.strip().rstrip(","))
                except ValueError:
                    continue
                if isinstance(r, list) and len(r) == 3 and r[2].isdigit() \
                        and ORPHAN_BYTES[0] < int(r[2]) < ORPHAN_BYTES[1]:
                    found.append([r[0], r[1].replace(":80/", "/")])
            cache["rows"][key] = found
            save()
        todo = failed
        if not todo:
            break
        if rnd < CDX_ROUNDS - 1:
            print(f"  CDX: retrying {len(todo)} host-year(s) after a pause (round {rnd + 2})")
            time.sleep(CDX_RETRY_PAUSE * (rnd + 1))
    if todo:
        print(f"  CDX: {len(todo)} host-year(s) still failing, skipped: {todo}")
    for ts, u in (r for rows in cache["rows"].values() for r in rows):
        m = UUID.search(u)
        out.setdefault(m.group(0) if m else u, (ts, u))
    return sorted(out.values())


def orphans(log=print, rows=None, wanted=None, seen_name="orphans_seen.json"):
    """Fetch the PDFs no indexed crossword page links (2007-09, whose pages
    linked article pages Wayback mostly lacks) and index each under the number
    its own header prints, undated. `rows` ([(timestamp, url)]) replaces the
    2006-2013 CDX scan; `wanted` keeps only those puzzle numbers."""
    index_file = local(INDEX)
    idx = json.loads(index_file.read_text())
    known = {v["url"] for v in idx["puzzles"].values()}
    seen_file = CACHE / seen_name
    seen = set(json.loads(seen_file.read_text())) if seen_file.exists() else set()
    held_ids = {m.group(0) for u in known | seen if (m := UUID.search(u))}
    rows = [r for r in (media_pdfs() if rows is None else rows) if r[1] not in known and r[1] not in seen
            and not ((m := UUID.search(r[1])) and m.group(0) in held_ids)]
    log(f"orphans: {len(rows)} unindexed FT PDF(s) to open")
    PDFS.mkdir(parents=True, exist_ok=True)
    got = 0
    for ts, url in rows:
        try:
            try:
                data = get(f"https://web.archive.org/web/{ts}id_/{url}", timeout=60, tries=2)
            except http.client.IncompleteRead:  # cut short at every try: other captures
                data = get_capture(url, log)
            number = parse_clues(ops_of(data)[0])["number"] if data and data[:5] == b"%PDF-" else None
        except Exception as e:
            log(f"  {url}: {type(e).__name__}")
            continue
        seen.add(url)
        seen_file.write_text(json.dumps(sorted(seen)))
        held = idx["puzzles"].get(str(number))
        # An entry pointing at an article page Wayback lacks takes the PDF,
        # keeping the day the crossword page printed beside it.
        if not number or pdf_path(number).exists() or (held and not held["url"].endswith(".html")) \
                or (wanted is not None and number not in wanted):
            continue
        pdf_path(number).write_bytes(data)
        (PDFS / f"{number}.how").write_text("wayback")
        media_manifest.record_file("ft-pdf", pdf_path(number), how="wayback")
        idx["puzzles"][str(number)] = {"date": held and held.get("date"), "url": url}
        index_file.write_text(json.dumps(idx, indent=0, sort_keys=True))
        got += 1
        log(f"  {number}: {url}")
    log(f"orphans: {got} new puzzle PDF(s)")
    return got


#: Captures of the FT's PDFs from the weeks the listing pages were not
#: captured for (15337-15441, late 2016): the PDFs are asked for by CDX prefix.
UNLISTED_SPANS = [("20161101", "20170331")]
UNLISTED_HOSTS = tuple(f"im.ft-static.com/content/images/{c}*" for c in "0123456789abcdef")


def unlisted(numbers, log=print):
    """Fetch the PDFs of puzzle `numbers` (a set) that no listing page links,
    found by CDX prefix search over UNLISTED_SPANS; indexed under the number
    each PDF prints."""
    rows = media_pdfs(UNLISTED_HOSTS, UNLISTED_SPANS, "unlisted_cdx.json")
    log(f"unlisted: {len(rows)} PDF(s) of a crossword's size")
    return orphans(log, rows, set(numbers), "unlisted_seen.json")


def neighbour_date(n, idx):
    """An undated number's print day, when the dated numbers either side of it
    are so close that the printing days between them are exactly the numbers
    between them; else None."""
    dated = {int(k): datetime.date.fromisoformat(v["date"]) for k, v in idx.items() if v.get("date")}
    lo = max((k for k in dated if k < n), default=None)
    hi = min((k for k in dated if k > n), default=None)
    if lo is None or hi is None or hi - lo > 12:
        return None
    days, d = [], dated[lo] + datetime.timedelta(days=1)
    while d < dated[hi]:
        if ft_puzzles.printing_day(d):
            days.append(d)
        d += datetime.timedelta(days=1)
    return days[n - lo - 1] if len(days) == hi - lo - 1 else None


#: The widest gap in numbers between the dated puzzles either side of an
#: undated one that still gives it a date: a wider gap is a guess, not a fit.
FIT_GAP = 40


def fitted_dates(todo, idx, posts):
    """{number: date} for the numbers in `todo` the FT's page gave no day,
    fitted as file_blog_puzzles.fit_undated does every other undated paper
    puzzle: the printing days between the dated numbers either side (the FT's
    page days in `idx` and the puzzles already held), rising with the numbers,
    none after the fifteensquared post. A number whose dated neighbours are
    more than FIT_GAP numbers apart is left out, unfiled."""
    dates = {}
    for path in puzzle_paths.puzzle_files(SERIES):
        rec = json.loads(path.read_text())
        if rec.get("number") and rec.get("date"):
            dates[rec["number"]] = datetime.date.fromisoformat(rec["date"])
    for k, v in idx.items():
        if v.get("date"):
            dates[int(k)] = datetime.date.fromisoformat(v["date"])
    undated = [n for n in todo if n not in dates]
    anchors = sorted(dates)
    guess, latest, fits = {}, {}, {}
    for n in undated:
        lo = max((k for k in anchors if k < n), default=None)
        hi = min((k for k in anchors if k > n), default=None)
        if lo is None or hi is None or hi - lo > FIT_GAP:
            continue
        span = (dates[hi] - dates[lo]).days
        guess[n] = dates[lo] + datetime.timedelta(days=round(span * (n - lo) / (hi - lo)))
        post = posts.get(n)
        latest[n] = (datetime.date.fromisoformat(post["date"][:10]) if post
                     else datetime.date.max)
        fits[n] = None
    if not fits:
        return {}
    near = {k: v for k, v in dates.items()
            if any(abs(k - n) <= FIT_GAP for n in fits)}
    near.update(fits)
    got = file_blog_puzzles.fit_undated(near, guess, latest, ft_puzzles.printing_day,
                                          proven=near.keys() - fits.keys())
    return {n: got[n] for n in fits if got.get(n)}


# ------------------------------------------------------------------ fetch

def pdf_path(number):
    return PDFS / f"{number}.pdf"


# ------------------------------------------------------------------ what is held

def local(path, move=True):
    """The index, ledger or failure list `path` of CACHE, on the SSD (media_manifest.ssd_file)."""
    return media_manifest.ssd_file(path, f"ft-pdf-{path.name}", move)


def read_index(move=False):
    return json.loads(local(INDEX, move).read_text())


def held():
    """{number: manifest row} of the PDFs held, off the ft-pdf manifest: no listing or stat of
    the media disk."""
    return {int(k[:-4]): r for k, r in media_manifest.folder_files("ft-pdf", PDFS, "*.pdf").items()
            if k[:-4].isdigit()}


def stamp(number, row):
    """What tells one copy of a held PDF from another: its manifest row's time, or (a test's
    folder, whose rows carry none) the file's own."""
    if media_manifest.on_media(PDFS):
        return row.get("at")
    st = pdf_path(number).stat()
    return [st.st_mtime_ns, st.st_size]


def local_bytes(src, name, at):
    """The bytes of `src`. One on the media disk is read there once, paced, and kept beside the
    manifests as ft-pdf-copies/<name>, its modification time `at` (the source's manifest row):
    a later read of the same row is of the copy."""
    if not media_manifest.on_media(src):
        return src.read_bytes()
    at = at or 0
    copy = media_manifest.DIR.parent / "ft-pdf-copies" / name
    try:
        if abs(copy.stat().st_mtime - at) < 1e-3:
            return copy.read_bytes()
    except FileNotFoundError:
        pass
    time.sleep(READ_PAUSE)
    data = downloads.paced_bytes(src)
    copy.parent.mkdir(parents=True, exist_ok=True)
    with json_merge.atomic(copy, "wb", sync=False) as f:
        f.write(data)
        f.flush()   # nothing is written after the time is set
        os.utime(f.fileno(), (at, at))
    return data


def pdf_bytes(number, row):
    return local_bytes(pdf_path(number), f"{number}.pdf", row.get("at"))


def how_of(number, row):
    """"live" or "wayback": the manifest row's, else read off <number>.how once and recorded."""
    if not row.get("how"):
        f = PDFS / f"{number}.how"
        row["how"] = f.read_text().strip() if f.exists() else "live"
        if media_manifest.on_media(PDFS):
            media_manifest.record_file("ft-pdf", pdf_path(number), how=row["how"], at=row.get("at"))
    return row["how"]


def read_failed(e):
    """Whether OSError `e` is one file's own trouble, to be tried again another run (a bad
    sector), rather than the media disk being away or refusing, which defers the run."""
    return e.errno == errno.EIO or not downloads.media_failure(e)


@functools.cache
def parser_version(files):
    try:
        pypdf = importlib.metadata.version("pypdf")
    except importlib.metadata.PackageNotFoundError:
        pypdf = ""
    return media_manifest.source_version(*files, extra=pypdf.encode())


def digest(*parts):
    return hashlib.sha1(json.dumps(parts, sort_keys=True).encode()).hexdigest()[:16]


#: Why a PDF could not be fetched: fetch_failed.json's {number: {"cause", "how"}}.
#: Only "transient" is tried again; the rest are Wayback's or the FT's settled
#: answer (every snapshot of a paywalled page is the paywall; CDX lists no copy
#: of the 404s).
FETCH_CAUSES = {
    "page-not-archived": "Wayback holds no copy of the article page that linked the PDF",
    "page-paywalled": "Wayback's copies of the article page are the FT's subscriber paywall, no PDF link",
    "pdf-not-archived": "media.ft.com refuses the PDF (403) and Wayback holds no copy of it",
    "transient": "a connection error or a 429/5xx: tried again by the next fetch",
}


def failure(e):
    """The FETCH_CAUSES key an exception from get() is, given it was not a 403/404."""
    return "transient" if not isinstance(e, urllib.error.HTTPError) or e.code in http_fetch.RETRY_STATUSES else None


def pdf_of_page(page):
    """(media.ft.com PDF url, None, None) linked from an article page, or
    (None, FETCH_CAUSES key, why)."""
    try:
        text = get(f"https://web.archive.org/web/2012id_/{page}", timeout=60, tries=2).decode("utf-8", "replace")
    except Exception as e:
        return None, failure(e) or "page-not-archived", f"article page: {getattr(e, 'code', type(e).__name__)}"
    m = PDF_IN_PAGE.search(text)
    if not m:
        return None, "page-paywalled", "article page links no PDF"
    u = m.group(0)
    return (u if u.startswith("http") else "http://media.ft.com" + u), None, None


def fetch_one(number, url):
    """(path, how) fetched, or (None, {"cause": FETCH_CAUSES key, "how": why}):
    media.ft.com first, then Wayback's copy."""
    if url.endswith(".html"):
        url, cause, why = pdf_of_page(url)
        if url is None:
            return None, {"cause": cause, "how": why}
    tries = [("live", url), ("wayback", f"https://web.archive.org/web/2012id_/{url}")]
    why, cause = [], "pdf-not-archived"
    for how, u in tries:
        try:
            data = get(u, timeout=60, tries=2)
        except Exception as e:
            why.append(f"{how}: {getattr(e, 'code', type(e).__name__)}")
            cause = failure(e) or cause
            continue
        if data[:5] != b"%PDF-":
            why.append(f"{how}: not a PDF")
            continue
        PDFS.mkdir(parents=True, exist_ok=True)
        pdf_path(number).write_bytes(data)
        (PDFS / f"{number}.how").write_text(how)
        media_manifest.record_file("ft-pdf", pdf_path(number), how=how)
        return pdf_path(number), how
    return None, {"cause": cause, "how": "; ".join(why)}


def fetch(limit=None, numbers=None, log=print, only=None):
    """Download the indexed PDFs not yet held: those in `only` when given."""
    idx = read_index(move=True)["puzzles"]
    todo = sorted((int(n) for n in idx), reverse=True)
    if numbers:
        todo = [n for n in todo if numbers[0] <= n <= numbers[1]]
    if only is not None:
        todo = [n for n in todo if n in only]
    failed_file = local(CACHE / "fetch_failed.json")
    failed = ft_pdf_failed.load(failed_file)
    pdfs = held()
    got = 0
    for n in todo:
        if n in pdfs or failed.get(str(n), {}).get("cause") not in (None, "transient"):
            continue
        if limit is not None and got >= limit:
            break
        path, how = fetch_one(n, idx[str(n)]["url"])
        if path:
            got += 1
            if failed.pop(str(n), None):
                ft_pdf_failed.save(failed, failed_file)
        else:
            failed[str(n)] = how
            ft_pdf_failed.save(failed, failed_file)
        log(f"  {n}: {how}")
    log(f"fetched {got}; {len(failed)} unreachable")
    return got


# ------------------------------------------------------------------ the PDF

def ops_of(path_or_bytes, frags=None):
    """(text, [(operands, operator)]) of a one-page PDF, Form XObjects inlined
    as ("Do", matrix, ops) so the grid reader sees their rectangles too. `frags`,
    a list, is given each run of the text layer as (x, y, size, text), where it
    is on the page."""
    import pypdf
    from pypdf.generic import ContentStream
    data = path_or_bytes if isinstance(path_or_bytes, bytes) else Path(path_or_bytes).read_bytes()
    reader = pypdf.PdfReader(io.BytesIO(data))
    page = reader.pages[0]

    def flatten(stream, resources, depth=0):
        out = []
        xobjects = (resources or {}).get("/XObject") or {}
        spaces = (resources or {}).get("/ColorSpace") or {}
        for operands, op in ContentStream(stream, reader).operations:
            if op == b"cs" and operands:
                out.append(([ink_space(spaces, operands[0])], b"cs"))
                continue
            if op == b"Do" and depth < 3 and operands and operands[0] in xobjects:
                xo = xobjects[operands[0]].get_object()
                if xo.get("/Subtype") == "/Form":
                    m = [float(v) for v in xo.get("/Matrix", [1, 0, 0, 1, 0, 0])]
                    out.append(([m, flatten(xo, xo.get("/Resources") or resources, depth + 1)],
                                b"Do"))
                continue
            out.append((operands, op))
        return out
    contents = page.get_contents()
    ops = flatten(contents, page.get("/Resources"), 0) if contents is not None else []

    def seen(text, cm, tm, font, size):
        x, y = tm[4] * cm[0] + tm[5] * cm[2] + cm[4], tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
        frags.append((x, y, size * abs(tm[3] * cm[3] or tm[0] * cm[0]), text))
    raw = page.extract_text(visitor_text=None if frags is None else seen) or ""
    text = glyph_ids_read(raw)
    if frags and text != raw:
        frags[:] = [(x, y, size, GLYPH_WORD.sub(_glyph_word, t)) for x, y, size, t in frags]
    return text, ops


#: The capitals T-Z a glyph-id read leaves as the digits and marks 7-9 : ; < =.
GLYPH_CAPITALS = {c: chr(ord(c) + 29) for c in "789:;<="}
#: A raw word: letters, with a lead the capitals above stand in.
GLYPH_WORD = re.compile(r"[7-9:;<=]?[A-Za-z\\\[\]]+(?:['\u00b6][A-Za-z\\\[\]]+)?")


def _glyph_lower(s):
    """s with every D-] character read back as the lowercase letter whose glyph
    id it is (a is glyph 68 in Georgia and Times New Roman subsets)."""
    return "".join(chr(ord(c) + 29) if "D" <= c <= "]" else "\u2019" if c == "\u00b6" else c for c in s)


def _glyph_word(m):
    """The word read back. Its first letter is a capital the font did map, or a
    glyph id like the rest: the lexicon says which when only one reading is a
    word, and where a clue or sentence opens (or neither is) the capital wins
    at an opening and the lowercase elsewhere."""
    w, before = m.group(0), m.string[:m.start()]
    lead = GLYPH_CAPITALS.get(w[0])
    if lead:
        return lead + _glyph_lower(w[1:])
    kept = w[0] + _glyph_lower(w[1:])
    if len(w) == 1:
        return "a" if w == "D" and before.strip() else w
    if w[1] in "'\u00b6" or re.search("[a-z]", w):
        return kept        # a font that mapped some of its letters mapped its capitals
    shifted = _glyph_lower(w)

    def commonness(x):
        r = rank(re.sub(r"[^A-Za-z]", "", x))
        return float("inf") if r is None else r
    ck, cs = commonness(kept), commonness(shifted)
    if ck != cs:
        return shifted if cs < ck else kept
    stem = before.rstrip(" ")
    opening = not stem.strip() or stem[-1:] in "\n).?!:\"\u201d"
    return kept if opening and before[-1:] != "-" else shifted


def _word_share(text):
    words = re.findall(r"[A-Za-z]{3,}", text)
    return (sum(rank(w) is not None for w in words) / len(words) if words else 1), len(words)


def glyph_ids_read(text):
    """`text` with a PDF's glyph ids put back as letters. A subset font whose
    ToUnicode map is missing hands back each lowercase letter as its glyph id
    (genius-241: "father" as "FDWKHU", "Those" as "7KRVH"): the printed words are
    then mostly no words. Done only when that is so and the decoded words are
    mostly real; otherwise `text` is returned as it was."""
    share, count = _word_share(text)
    if count < 20 or share >= 0.5:
        return text
    fixed = re.sub(GLYPH_WORD, _glyph_word, text)
    return fixed if _word_share(fixed)[0] >= 0.8 else text


def ink_space(spaces, name):
    """Whether colour space `name` paints ink, a tint of 1 the darkest: a
    /Separation or /DeviceN space ("/Black", No 13,909 on). The device spaces
    and the rest paint light, 1 the lightest."""
    from pypdf.errors import PyPdfError
    try:
        space = spaces[name].get_object() if name in spaces else name
        family = space[0] if isinstance(space, list) else space
    except (LookupError, TypeError, AttributeError, ValueError, PyPdfError):
        return False  # an unreadable space is not ink
    return family in ("/Separation", "/DeviceN")


def _brightness(operands):
    v = [float(x) for x in operands if isinstance(x, (int, float)) or hasattr(x, "as_numeric")]
    if len(v) == 1:
        return v[0]
    if len(v) == 3:
        return sum(v) / 3
    if len(v) == 4:
        return (1 - v[3]) * (1 - sum(v[:3]) / 3)
    return None


def filled_rects(ops):
    """[(x0, y0, x1, y1, dark)] of every filled rectangle, in page space."""
    out = []

    def box(pts, ctm):
        pts = [(ctm[0] * px + ctm[2] * py + ctm[4], ctm[1] * px + ctm[3] * py + ctm[5])
               for px, py in pts]
        return (min(p[0] for p in pts), min(p[1] for p in pts),
                max(p[0] for p in pts), max(p[1] for p in pts))

    def walk(ops, ctm):
        fill, ink, stack, path, poly = 0.0, False, [], [], []
        for operands, op in ops:
            if op == b"q":
                stack.append((ctm, fill, ink))
            elif op == b"Q" and stack:
                ctm, fill, ink = stack.pop()
            elif op == b"cm":
                ctm = pdf_matrix.mul([float(v) for v in operands], ctm)
            elif op == b"cs":
                ink = bool(operands and operands[0] is True)
            elif op in (b"g", b"k", b"rg"):
                ink = False
                b = _brightness(operands)
                fill = fill if b is None else b
            elif op in (b"sc", b"scn"):
                b = _brightness(operands)
                if b is not None:
                    fill = 1 - b if ink and len(operands) == 1 else b
            elif op == b"re":
                x, y, w, h = (float(v) for v in operands)
                path.append(box([(x, y), (x + w, y + h)], ctm))
            elif op == b"m":
                poly = [tuple(float(v) for v in operands)]
            elif op == b"l" and poly:
                poly.append(tuple(float(v) for v in operands))
            elif op in (b"f", b"F", b"f*", b"B", b"B*", b"b", b"b*"):
                # A closed four-cornered path whose sides run along the axes
                # is a rectangle drawn with lines: some PDFs draw blocks so.
                if len(poly) == 4 and all(
                        a[0] == b[0] or a[1] == b[1]
                        for a, b in zip(poly, poly[1:] + poly[:1])):
                    path.append(box(poly, ctm))
                out.extend((*r, fill < 0.5) for r in path)
                path, poly = [], []
            elif op in (b"n", b"S", b"s"):
                path, poly = [], []
            elif op == b"Do":
                m, inner = operands
                walk(inner, pdf_matrix.mul(m, ctm))
    walk(ops, [1, 0, 0, 1, 0, 0])
    return out


def lattice(frame, size, cells, tol=1.0):
    """The side in cells: the largest n from 5 to 27 whose lattice holds every
    block inside one of its cells. A finer lattice splits a block across two;
    a coarser one that also fits is the same grid at a multiple, not finer."""
    side = frame[2] - frame[0]
    for n in range(27, 4, -1):
        pitch = side / n
        if size > pitch * 1.02:
            continue
        if all((r[0] - frame[0] + tol) // pitch == (r[2] - frame[0] - tol) // pitch
               and (frame[3] - r[3] + tol) // pitch == (frame[3] - r[1] - tol) // pitch
               for r in cells):
            return n
    return None


def ruled_frame(rects):
    """The square the grid's ruled lines enclose, as a white frame, when the
    PDF draws the grid as thin filled bars and no square behind it (No
    13,909 on): the bounding box of the long bars, if it is square."""
    bars = [r for r in rects if min(r[2] - r[0], r[3] - r[1]) < 2
            and max(r[2] - r[0], r[3] - r[1]) >= 100]
    # The page can carry smaller ruled grids too (yesterday's solution): the puzzle's is the longest bars.
    if bars:
        longest = max(max(r[2] - r[0], r[3] - r[1]) for r in bars)
        bars = [r for r in bars if max(r[2] - r[0], r[3] - r[1]) >= 0.9 * longest]
    across = [r for r in bars if r[2] - r[0] > r[3] - r[1]]
    down = [r for r in bars if r[3] - r[1] > r[2] - r[0]]
    if len(across) < 6 or len(down) < 6:
        return None
    x0, x1 = min(r[0] for r in down), max(r[2] for r in down)
    y0, y1 = min(r[1] for r in across), max(r[3] for r in across)
    if abs((x1 - x0) - (y1 - y0)) > 0.02 * (x1 - x0):
        return None
    return (x0, y0, x1, y1, False)


def read_grid(rects):
    """The grid ["..#..", ...] the rectangles draw, or None.

    The frame is the largest square; its cells are the dark squares inside it
    of one common size, and the side in cells is lattice()'s. A grid drawn
    twice on the page (some PDFs carry a second, hidden copy) is one grid:
    cells are a set."""
    squares = [r for r in rects if (r[2] - r[0]) > 1 and abs((r[2] - r[0]) - (r[3] - r[1])) < 0.02 * (r[2] - r[0])]
    frame = ruled_frame(rects)
    if frame:
        squares.append(frame)
    if not squares:
        return None
    frame = max(squares, key=lambda r: r[2] - r[0])
    side = frame[2] - frame[0]
    if side < 100:
        return None
    inside = [r for r in squares if r is not frame and r[0] >= frame[0] - 0.5 and r[2] <= frame[2] + 0.5
              and r[1] >= frame[1] - 0.5 and r[3] <= frame[3] + 0.5 and (r[2] - r[0]) < side / 4]
    dark = [r for r in inside if r[4]] if not frame[4] else [r for r in inside if not r[4]]
    if not dark:
        return None
    size = collections.Counter(round(r[2] - r[0], 1) for r in dark).most_common(1)[0][0]
    cells = [r for r in dark if abs((r[2] - r[0]) - size) < 0.5]
    n = lattice(frame, size, cells)
    if n is None:
        return None
    pitch = side / n
    marked = set()
    for r in cells:
        cx, cy = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
        marked.add((int((frame[3] - cy) // pitch), int((cx - frame[0]) // pitch)))
    if frame[4]:   # white lights drawn on a black square
        return ["".join("." if (y, x) in marked else "#" for x in range(n)) for y in range(n)]
    return ["".join("#" if (y, x) in marked else "." for x in range(n)) for y in range(n)]


#: "No. 13,412 Set by CRUX", "Crossword 13,422 Set by Mudd"
#: The Christmas puzzle's header carries no number: "Christmas Crossword  Set by Gozo".
UNNUMBERED = re.compile(r"^Christmas crossword\s+Set by\s+(.+)", re.I)
HEADER = re.compile(r"(?:No\.?|Crossword)\s*(\d{1,2},?\d{3})\s*(?:Set by|by)\s+(.+)", re.I)
WAY = r"(?:across|down|ac|dn|a|d)"
#: The PDF spells a light's direction out ("4, 15 down") or leaves it to the
#: section; "2 A manner people..." is 2 in the section's direction, never 2a.
#: A linked clue's head can fill its line, its clue starting on the next
#: ("13, 20, 27, 7, 23, 19, 4, 12"); a lone number never opens an empty clue.
FULL_WAY = r"(?:across|down)"
CLUE_HEAD = re.compile(rf"^(\d{{1,2}}(?:\s*{FULL_WAY}\b)?(?:\s*[,/&]\s*\d{{1,2}}(?:\s*{FULL_WAY}\b)?)*)(?:(?:\s+|(?=\*))(\S.*))?$", re.I)
#: "(9’s 7)": an enumeration may own an unentered "'s" (BEETHOVEN'S SEVENTH
#: written BEETHOVEN SEVENTH).
#: One printed count list: "6,3,5", "4-5", "9’s 7", and the marks a trick
#: puzzle's preamble explains: "10 and 5", "4:3", "3/5".
#: A "*" stands for a word whose count the puzzle withholds, the entry
#: being the rest (Genius No 17: "(*,6)", a theme word not entered).
COUNTS = (r"(?:\d{1,2}(?:['’]s)?|\*)(?:\s*(?:[,\-–.'’:/\s]|\band\b)\s*(?:\d{1,2}(?:['’]s)?|\*))*"
          r"(?<!\*)(?:\s*words?)?")
#: A clue's closing enumeration as printed, uncaptured: one bracket; a count
#: nested inside it ("(6,5 (9))": the lights' count, then the answer's); or
#: two counts, in one bracket split by a semicolon ("(5;3)") or two brackets
#: in a row ("(4,3) (7)", "(6,3,5); (6,3,6)"): the answer's, then the entry's.
#: Or a total that withholds its breaks (enumeration.SPLIT_UNSAID): "(11*)",
#: "(6, two words)", "(8, hyphenated)".
UNSAID = enumeration.SPLIT_UNSAID
ENUM_TEXT = (rf"(?:\(\s*\d{{1,2}}{UNSAID}\s*\)"
             rf"|\(\s*{COUNTS}(?:\s*;\s*{COUNTS})?\s*(?:\(\s*{COUNTS}\s*\)\s*)?\)"
             rf"(?:\s*;?\s*\(\s*{COUNTS}\s*\))?)")
#: The closing enumeration's grid count: the outer of a nested pair, the
#: second of two; of a count that withholds its breaks, the total alone (the
#: clue's text keeps the words, enumeration.worded).
ENUM = re.compile(rf"\(\s*(?:{COUNTS}\s*(?:\)\s*;?\s*\(|;)\s*)?(\d{{1,2}}(?={UNSAID}\s*\))|{COUNTS})"
                  rf"(?:{UNSAID}(?=\s*\)))?\s*(?:\(\s*{COUNTS}\s*\)\s*)?\)\s*$")
# A "See N" stub is nothing but the pointer (groups.POINTER): "See 2 if
# confused ... (7)" opens the same way and is a clue of its own.


#: Where a line holds a second clue: after a closing count, a number and a capitalised word
#: ("(3,6)7  Fear in ...", with no space between, No 14,309).
SAME_LINE = re.compile(r"(?<=\))\s*(?=\d{1,2}\s+[A-Z“‘\"'])")


def one_edit(a, b):
    """Whether a and b differ by one inserted, dropped or changed letter."""
    if abs(len(a) - len(b)) > 1 or a == b:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    a, b = sorted((a, b), key=len)
    return any(a == b[:i] + b[i + 1:] for i in range(len(b)))


SPACED_NUMBER = re.compile(r"^(\d) (\d)\s{2,}(?=\S)")
POINTER_LETTER = re.compile(r"(?i)^(\s*\d{1,2}\s+See\s+\d{1,2}(?:\s*(?:across|down))?)\s*\(\s*[a-d]\s*\)\s*$")


#: "21, 20 24, 2 3's 6 ..." (No 14,012): a linked head short of one comma.
HEAD_GAP = re.compile(r"^(\d{1,2})((?:\s*,\s*\d{1,2})+)\s+(?=(\d{1,2})\s*,\s*\d{1,2}\s)")


def head_gap_closed(ln, lines):
    """`ln` with the comma its linked head lacks, when the number after the gap has its own "See N" at that head."""
    m = HEAD_GAP.match(ln)
    if m and any(re.match(rf"{m.group(3)}\s+See\s+{m.group(1)}\b", x) for x in lines):
        return f"{m.group(1)}{m.group(2)}, {ln[m.end():]}"
    return ln


def same_line(ln):
    """`ln` cut where a clue's closing enumeration is followed by the next clue's number."""
    parts, start = [], 0
    for m in SAME_LINE.finditer(ln):
        if ENUM.search(unentered_dropped(ln[start:m.start()])):
            parts.append(ln[start:m.start()])
            start = m.end()
    return parts + [ln[start:]]


def heads(spec, direction):
    """'21,23' or '4 down, 15' -> [(21, 'across'), (23, 'across')]."""
    out = []
    for m in tftt.LINK_PART.finditer(spec):
        way = m.group(2)
        out.append((int(m.group(1)), tftt.DIRECTION_OF[way.lower()] if way else direction))
    return out


LEXICON = TOOLS / "data" / "lexicon.tsv"
_RANK = {}


def rank(word):
    """The Lufz lexicon's frequency rank of word (1 commonest), or None."""
    if not _RANK and LEXICON.exists():
        for ln in LEXICON.open(encoding="utf-8"):
            if not ln.startswith("#"):
                w, r = ln.split("\t", 2)[:2]
                _RANK.setdefault(w, int(r))
    return _RANK.get(word.upper())


def join_lines(a, b):
    """A clue broken over lines. At a hyphen the PDF either broke a compound
    ("far-" "reaching") or hyphenated one word to fit ("shad-" "owed",
    "unac-" "ceptably"): it is one word when the join is a word, or when
    either half is not one; a compound of two words that is not itself a word
    keeps its hyphen. A word's frequency against its halves' says nothing:
    SHADOWED is rarer than SHAD."""
    if re.search(r"\d[-–]$", a) and b[:1].isdigit():
        return a + b        # an enumeration broken at its hyphen, "(4,7-" "3,4)"
    m, n = re.search(r"([A-Za-z]+)-$", a), re.match(r"([A-Za-z]+)", b)
    if not m:
        return f"{a} {b}"
    if n:
        joined = rank(m.group(1) + n.group(1))
        if joined is not None or rank(m.group(1)) is None or rank(n.group(1)) is None:
            return a[:-1] + b
    return a + b


#: A section heading. The FT has set "D0WN" with a zero (No 13,767), and a
#: heading the reader misses ends the clue list there.


def parse_clues(text, lenient=False):
    """{number, setter, clues: [{lights, clue, enumeration}], clue_lines} off the PDF's text;
    "clue_lines" is the lines read as clues, which page_note() leaves out.

    A line opening with a number opens a clue only once the clue before it is
    finished (ends in its enumeration, or is a "See N"), and only with a
    number above the one before it; otherwise it is the clue's next line. The
    first unfinished-free line that opens nothing ends the list (the footer).

    `lenient`: the paper sometimes prints a clue with no enumeration at all, so
    the next clue's line follows an unfinished one. Then a line opening with a
    higher number opens a clue whatever the one before it ended in, and an
    unfinished clue is marked "missing_enum" (enumeration None). Whether a
    line that opens with a number is a clue head or a wrapped clue's own
    words is left to the grid: the numbering must then be the grid's lights.
    """
    lines = [ln.strip() for ln in text.splitlines()]
    # A tab-spaced layout prints "1 0 <tab>Gong<tab>may": the number's digits spaced out, the words tabbed.
    if any(re.match(r"^\d(?: \d)?\s*\t", ln) for ln in lines):
        lines = [re.sub(r"\s*\t+\s*", " ", re.sub(r"^(\d) (\d)\s*\t", r"\1\2\t", ln)).strip() for ln in lines]
    # Two clues can share a line (No 14,889: "(4,4) 28 Dull suspect ..."): a clue's own
    # enumeration closes it, so what follows an enumeration and opens with a
    # number and a word is the next clue's line.
    lines = [part for ln in lines for part in same_line(ln)]
    # "26 See 28 (b)": which of two answers sharing 28 the pointer means (No 14,723); the stub is "See 28".
    lines = [POINTER_LETTER.sub(r"\1", ln) for ln in lines]
    if not any(clue_text.exact_heading(x) == "ACROSS" for x in lines):
        # The FT has set the heading "AROSS" (No 14,534): the one capitalised word a letter off ACROSS.
        lines = ["ACROSS" if re.fullmatch(r"[A-Z]{5,7}", ln) and one_edit(ln, "ACROSS") else ln for ln in lines]
    # No 14,322 spaces a two-digit number's digits out, with two spaces after: "1 0  Thoughtless".
    lines = [SPACED_NUMBER.sub(r"\1\2 ", ln) for ln in lines]
    lines = [head_gap_closed(ln, lines) for ln in lines]
    m = next((HEADER.search(ln) for ln in lines if HEADER.search(ln)), None)
    if m is None and (c := CROSSWORD_NO.search(text)):
        number = int(c.group(1).replace(",", ""))
    else:
        number = int(m.group(1).replace(",", "")) if m else None
    setter = m and m.group(2).strip()
    if m is None and number is None and (u := next((UNNUMBERED.match(ln) for ln in lines if UNNUMBERED.match(ln)), None)):
        setter = u.group(1).strip()
    setter = setter.title() if setter and setter.isupper() else setter
    clues, direction, last, current = [], None, 0, None
    taken = set()
    headed = False      # a clue section's heading has been read

    def finished(c):
        return c is None or ENUM.search(unentered_dropped(c["clue"])) or pointer_target(c["clue"], counted=True)
    for ln in lines:
        if not ln:
            continue
        if re.fullmatch(r"(?:ACROSS|DOWN)s", ln):
            ln = ln[:-1]        # "ACROSSs": a stray glyph after the heading
        if direction is None and not clues and not headed and (m1 := re.match(r"1\s+(\S.*[a-z].*)", ln)) \
                and not any(clue_text.exact_heading(x) == "ACROSS" for x in lines):
            # The ACROSS heading is missing from the text layer: the list opening at 1 is across.
            direction, last, current, headed = "across", 0, None, True
        if clues and HEADER.search(ln):
            break       # a second puzzle's header (a yesterday's-solution page): not this puzzle's clues
        if clue_text.exact_heading(ln):
            direction, last, current = clue_text.exact_heading(ln).lower(), 0, None
            headed = True
            continue
        if direction is None:
            continue
        h = CLUE_HEAD.match(ln)
        if h and h.group(2) is None and not re.search(r"[,/&]", h.group(1)):
            h = None
        lights = heads(h.group(1), direction) if h else None
        # A linked head may start on the light the clue before it started on
        # (No 15,617: "3, 14, 23 ..." then "3, 4, 5 ...", two answers sharing 3 down).
        if lights and (lenient or finished(current)) and (
                lights[0][0] > last or (lights[0][0] == last and len(lights) > 1 and finished(current))):
            said = [bool(p.group(2)) for p in tftt.LINK_PART.finditer(h.group(1))]
            current = {"lights": lights, "clue": h.group(2) or "", "said": said}
            clues.append(current)
            taken.update((ln, h.group(2) or ""))
            last = lights[0][0]
        elif current is not None and not finished(current):
            current["clue"] = join_lines(current["clue"], ln) if current["clue"] else ln
            taken.add(ln)
        else:
            direction = None        # the footer
    unsaid_to_stub(clues)
    for c in clues:
        e = ENUM.search(unentered_dropped(c["clue"]))
        # What the grid holds: an unentered "'s" counts nothing ("9 7").
        c["enumeration"] = re.sub(r"['’]s", "", e.group(1)).strip() if e else None
        if lenient and not e and not pointer_target(c["clue"], counted=True):
            c["missing_enum"] = True
    return {"number": number, "setter": setter, "clues": clues, "clue_lines": taken}


# ------------------------------------------------------------------ the note
# The puzzle's own note is found by where it is printed, not by where the text layer holds it:
# above ACROSS, in a box beside the clues, or under the grid, and in the text layer anywhere,
# after "Jotter pad" included (No 14,810).

#: Smaller than this is no note: the grid's numbers are 5pt, and No 14,930 holds another puzzle's clues at 0.1pt.
NOTE_MIN_SIZE = 6
#: A line this much further down, in type sizes, or this far across, in points, is another block.
NOTE_LEADING, NOTE_INDENT = 1.7, 40
#: A longer block is a clue column whose numbers the text layer lacks (No 14,503), not a note.
NOTE_LINES = 12
#: The page's own matter, never the puzzle's note: the heading, the entry form, the prize
#: rules, a solution's date, word of another day's puzzle, the publisher's advertisements
#: and another paper's puzzle.
PAGE_MATTER = re.compile(
    r"(?i)\bjotter\s*pad\b|\bset by\b|(?-i:^\W*(?:[A-Z]+ )*CROSSWORD\b)|^\W*(?:\w+ )?crossword\W*$|^crossword (?:no\b|[\d,]+)|\bName\s*\.{3}|\bAddress\b|\.{8}"
    r"|\bwinners?\b|\bprize (?:of|puzzle|crossword)\b|\bawarded\b|\benvelope\b|\bentries\b.*\busing\b|\bfirst (?:\w+ )?correct\b"
    r"|\bSouthwark Bridge\b|^solutions? [\d,]+|\bsolutions? (?:by|on) \w+day\b|\bsolution to (?:\w+day|yesterday|the (?:\w+ )?crossword)"
    r"|\bin Weekend FT\b|\bwww\.|@|\bpublished by\b|\bbookshop\b|\bsponsored\b|\bfinal crossword\b|\bfinal FT puzzle\b")
#: A line that ends in a clue's enumeration, or opens a clue with a capital and ends in one: clue text.
CLUE_END = re.compile(r"\(\d{1,2}(?:[,-]\d{1,2})*\)\s*$")
NOTE_HEAD = re.compile(r"^\**\s*\d{1,2}(?:\s*(?:across|down))?(?:\s*[,/&]\s*\d{1,2}(?:\s*(?:across|down))?)*\s*\**\s*", re.I)


def page_lines(frags):
    """[(x, y, size, text)] the printed lines of ops_of's `frags`, in the text layer's order."""
    out, open_ = [], False
    for x, y, size, text in frags:
        if size < NOTE_MIN_SIZE or not text:
            continue
        if open_ and abs(out[-1][1] - y) < size / 2:
            out[-1][3] += text
        elif text.strip():
            out.append([x, y, size, text])
        else:
            continue
        open_ = not text.endswith("\n")
    return [(x, y, size, undoubled(" ".join(text.split()))) for x, y, size, text in out]


def undoubled(line):
    """`line` with every character printed twice read once: a bold made by
    overprinting ("TThhee wwiinnnneerr") that the text layer holds as both."""
    words = line.split()
    if len(line) > 6 and all(len(w) % 2 == 0 and w[::2] == w[1::2] for w in words):
        return " ".join(w[::2] for w in words)
    return line


def unfinished_clue_dropped(lines):
    """Take from a block's `lines` the opening lines of a clue whose enumeration comes next:
    from the last that opens with a number, else all since the last that ends a sentence."""
    numbered = [i for i, x in enumerate(lines) if re.match(r"\d{1,2}\s", x)]
    ended = [i + 1 for i, x in enumerate(lines) if x.endswith((".", "?", "!"))]
    del lines[numbered[-1] if numbered else ended[-1] if ended else 0:]


def page_note(frags, clue_lines=()):
    """The note the page prints for its solver, verbatim, or None: each block of lines
    that is neither clue list, heading nor the page's own matter (PAGE_MATTER)."""
    def bare(line):
        return " ".join(NOTE_HEAD.sub("", " ".join(line.split())).split())
    said = {" ".join(c.split()) for c in clue_lines} | {bare(c) for c in clue_lines}
    said.discard("")
    blocks, block = [], None
    for x, y, size, line in page_lines(frags):
        # The tab-spaced layout's "1 0 Gong" is clue 10, as parse_clues reads it.
        line = re.sub(r"^(\d) (\d)(?=\s)", r"\1\2", line)
        follows = block and abs(x - block["x"]) <= NOTE_INDENT and abs(size - block["size"]) < 0.6 \
            and 0 < block["y"] - y <= NOTE_LEADING * size
        if follows and block["lines"] is None:
            block["y"] = y
            continue
        if follows and CLUE_END.search(line):
            unfinished_clue_dropped(block["lines"])
        if (line in said or bare(line) in said or CLUE_END.search(line) or clue_text.exact_heading(line)
                or re.fullmatch(r"(?i)(?:across|down)s?n?|jotter\s*pad", line)):
            # What runs on under a section's heading is the clue list, numbered or not (No 14,503).
            block = {"x": x, "y": y, "size": size, "lines": None} \
                if re.fullmatch(r"(?i)(?:across|down)s?n?", line) else None
            continue
        if follows:
            block["lines"].append(line)
            block["y"] = y
        else:
            block = {"x": x, "y": y, "size": size, "lines": [line]}
            blocks.append(block)
    notes = []
    for b in blocks:
        text = functools.reduce(join_lines, b["lines"]) if 0 < len(b["lines"] or ()) <= NOTE_LINES else ""
        if len(text.split()) >= 2 and re.search(r"\b[a-z]{2,}", text) and not PAGE_MATTER.search(text):
            notes.append(text)
    return " ".join(dict.fromkeys(notes)) or None


TAIL_COUNTS = re.compile(r"\((?=[\d,\s()-]*\d[\d,\s()-]*\)\s*$)[\d,\s()-]*\)\s*$")


def unentered_dropped(clue):
    """The clue with a trailing enumeration's bracketed words ("(2,4,2,(1),6)",
    "(1,4,3,(3),5,(2,3), 4,2)") taken out: words said but not entered in the grid.
    Unchanged when the tail has no inner brackets."""
    m = TAIL_COUNTS.search(clue)
    if not m or m.group(0).count("(") < 2:
        return clue
    inner = re.sub(r"\([\d,\s-]*\)", "", m.group(0)[1:-1].rstrip(")").rstrip())
    inner = re.sub(r"(?:,\s*)+", ",", inner).strip(", ")
    return clue[:m.start()] + f"({inner})"


def unsaid_to_stub(clues):
    """A linked clue's later light with no direction of its own ("7, 10" under
    DOWN) takes the direction of its "See" stub: "10 See 7" under ACROSS
    makes it 10 across. With no one stub to say, the section's stands."""
    stubs = collections.defaultdict(list)
    for c in clues:
        if (s := pointer_target(c["clue"], counted=True)):
            stubs[(c["lights"][0][0], s)].append(c["lights"][0][1])
    for c in clues:
        said = c.pop("said")
        lead = c["lights"][0][0]
        for i in range(1, len(c["lights"])):
            ways = stubs.get((c["lights"][i][0], lead), [])
            if not said[i] and len(ways) == 1:
                c["lights"][i] = (c["lights"][i][0], ways[0])


def read_pdf(path_or_bytes):
    """parse_clues of the PDF, with "grid" read from its vector art (or None)."""
    frags = []
    text, ops = ops_of(path_or_bytes, frags)
    out = parse_clues(text)
    out["preamble"] = page_note(frags, out["clue_lines"])
    out["grid"] = read_grid(filled_rects(ops))
    out["text"], out["frags"] = text, frags
    return out


#: Why a PDF that was read is not filed: attempts.jsonl's `cause` on a row with
#: filed false (coverage.py buckets it by this key). Every refusal is made with
#: refuse(), so the key travels with the words and nothing reads prose back.
#: Old rows hold prose only, and stay "refused-no-cause" until a run files them again.
BUILD_REFUSALS = ("unsplit-link", "answers-disagree", "lights-mismatch", "no-clue", "link-no-light",
                  "no-enumeration", "enumeration-disagrees", "enumeration-uncountable",
                  "word-breaks-misfit")
REFUSAL_CAUSES = {
    "unreadable": "the PDF would not read (a malformed file, or a bug in the reader)",
    "wrong-number": "the PDF is another puzzle's, or names no number",
    "unplaced": "the clues are printed with no numbers, and what places them (a write-up, a printed solution) falls short",
    "undated": "no print date from the FT's page, its numbered neighbours or a fit",
    "numbering-differs": "the grid's numbering differs from the clue list's",
    "unenumerated": "a clue has no enumeration and is no \"See N\"",
    "enumeration-vs-grid": "a clue's enumeration disagrees with its light in the grid",
    "reprint": "the clues are another held puzzle's",
    "write-refused": "the write path refused it, with no finding naming why",
    **{f"backsolve-{k}": f"no vector grid the clue list fits, and backsolving it failed: {v}"
       for k, v in rg.NO_GRID_CAUSES.items()},
    **{k: file_blog_puzzles.CAUSES[k] for k in BUILD_REFUSALS},
    **{f"write-{k.lower()}": f"the write path refused it: a {k} finding"
       for k in (*puzzle_integrity.FLAGS, "SCHEMA")},
}


class Refusal(str):
    """The prose of a refusal, with its REFUSAL_CAUSES key as `.cause`."""

    def __new__(cls, cause, why):
        assert cause in REFUSAL_CAUSES, cause
        self = super().__new__(cls, why)
        self.cause = cause
        return self


def refuse(cause, why):
    return Refusal(cause, why)


def grid_matches(grid, clues, forgiven=()):
    """None when the grid's numbering is the clue list's, lights and lengths;
    else why not. A linked clue's enumeration counts all its lights, except
    on a light in `forgiven`: a count the paper misprinted, its LENGTH
    finding forgiven by puzzle_integrity.PUBLISHED_WRONG."""
    lights = rg.light_cells(grid)
    # "29 See 1" names a light "1, 29" already listed.
    listed = {l for c in clues for l in c["lights"]}
    if listed != set(lights):
        missing = sorted(set(lights) - set(listed))[:3]
        extra = sorted(set(listed) - set(lights))[:3]
        return refuse("numbering-differs", f"grid numbering differs from the clue list "
                      f"(unlisted {missing}, not in grid {extra})")
    for c in clues:
        if c.get("missing_enum"):
            continue        # the paper printed none: complete_enumerations() takes it from the grid
        if c["enumeration"] is None:
            if pointer_target(c["clue"], counted=True) is None:
                return refuse("unenumerated", f"{c['lights'][0][0]} {c['lights'][0][1]} has no enumeration")
            continue
        want = clue_text.count_total(c["enumeration"])
        if c["lights"][0] not in forgiven and want != sum(len(lights[l]) for l in c["lights"]):
            return refuse("enumeration-vs-grid",
                          f"{c['lights'][0][0]} {c['lights'][0][1]}'s enumeration disagrees with the grid")
    return None


# ------------------------------------------------------------------ the blog

LIGHT_HEAD = re.compile(r"^\s*\**\s*(\d{1,2})(?!\d)")
#: A direction in capitals is one only against its number ("29A SNICKERS"): "1 A MANNER OF" is an answer.
HEAD_WAY = rf"(?:[AD]\b\.?|\s*{WAY}\b\.?)?"
STRIP_HEAD = re.compile(rf"^\s*\**\s*\d{{1,2}}{HEAD_WAY}(?:\s*[,/&]\s*\d{{1,2}}{HEAD_WAY})*[\s.:)\-–]*")


def blog_answers(rendered, clues, words=False):
    """{(number, direction): answer letters} for each clue whose first light
    the post answers, read by that clue's enumeration. `words`: the answer
    with its words spaced, as the post's capitals give them.

    Each direction's section is walked in step with the PDF's clues: a clue's
    window runs from the first line at or after the last one that opens with
    its number, to the line that opens the next clue. The answer is the first
    line in the window (its number stripped) whose leading capitals the
    enumeration counts word for word (tftt.answer_by_enum)."""
    lines = tftt.lines(rendered)
    sections, way = collections.defaultdict(list), None
    for ln in lines:
        h = ft_puzzles.heading(ln) if ln else None
        if h:
            way = h
            continue
        if way and ln:
            sections[way].append(ln)
    out = {}
    for direction in ("across", "down"):
        sec = sections.get(direction, [])
        mine = [c for c in clues if c["lights"][0][1] == direction and c["enumeration"]]
        pos = 0
        starts = []
        for c in mine:
            n = c["lights"][0][0]
            at = next((i for i in range(pos, len(sec))
                       if (m := LIGHT_HEAD.match(sec[i])) and int(m.group(1)) == n), None)
            starts.append(at)
            if at is not None:
                pos = at + 1
        for i, (c, at) in enumerate(zip(mine, starts)):
            if at is None:
                continue
            end = next((s for s in starts[i + 1:] if s is not None), len(sec))
            for j in range(at, end):
                ln = STRIP_HEAD.sub("", sec[j]) if j == at else sec[j]
                a = tftt.answer_by_enum(ln, c["enumeration"])
                # A line that is all answer ("AT A LOW EBB") needs only the count's total.
                if not a and ft_puzzles.WHOLE_ANSWER.fullmatch(ln.strip()) \
                        and len(re.sub(r"[^A-Z]", "", ln)) == clue_text.count_total(c["enumeration"]):
                    a = ln.strip().replace("-", " ")
                if a:
                    out[c["lights"][0]] = a.upper() if words else re.sub(r"[^A-Z]", "", a.upper())
                    break
    return out


def ft_category():
    """fifteensquared's weekday-FT category id, off the media disk once: an id never changes."""
    if not media_manifest.on_media(fsq.CACHE):
        return fsq.cached_categories()[ft_puzzles.CATEGORY]
    memo = media_manifest.DIR / "ft-pdf-category.json"
    try:
        return json.loads(memo.read_text())
    except (FileNotFoundError, ValueError):
        pass
    cat = fsq.cached_categories()[ft_puzzles.CATEGORY]
    memo.parent.mkdir(parents=True, exist_ok=True)
    memo.write_text(json.dumps(cat))
    return cat


def blog_posts():
    """{number: posts-manifest row} of every cached weekday-FT write-up, opening none of them
    (load_post does); a number two posts claim is left out, since nothing says which is the puzzle."""
    cat = ft_category()
    unnumbered = {pid: n for n, pid in ft_pdf_jigsaw.UNNUMBERED_POSTS.items()}
    by, claims = {}, collections.Counter()
    for row in media_manifest.posts(fsq.POSTS).values():
        if cat not in row.get("categories", []):
            continue
        title = html.unescape(row.get("title") or "")
        n = unnumbered.get(row["id"])
        if not n and ft_puzzles.OTHER_PUZZLE.search(title):
            continue
        n = n or ft_puzzles.post_number(title)
        if n:
            claims[n] += 1
            by[n] = row
    return {n: r for n, r in by.items() if claims[n] == 1}


def load_post(row):
    """The post a blog_posts row names."""
    name = f"post-{row['id']}.json"
    data = local_bytes(fsq.POSTS / f"{row['id']}.json", name, row.get("at"))
    try:
        return json.loads(data.decode("utf-8"))
    except ValueError:    # a torn read is not kept
        (media_manifest.DIR.parent / "ft-pdf-copies" / name).unlink(missing_ok=True)
        raise


# ------------------------------------------------------------------ join

def split_shared_leaders(pdf, answers):
    """Take out of pdf["clues"] each clue starting on a light an earlier clue
    starts on (No 209: "22,17,3" and "22,2,5" both start at 22 across), and
    stand its other lights in as one-light clues, so build() files the
    light's first answer as usual. Returns [(clue, its answer or None)] for
    groups.join_shared. `answers` gains each stand-in light's letters."""
    first, out, keep = set(), [], []
    for c in pdf["clues"]:
        if c["enumeration"] and c["lights"][0] in first:
            out.append(c)
        else:
            keep.append(c)
            if c["enumeration"]:
                first.add(c["lights"][0])
    if not out:
        return []
    lights = rg.light_cells(pdf["grid"])
    taken, shared = {l for c in keep if c["enumeration"] for l in c["lights"]}, []
    for c in out:
        whole, at = (answers or {}).get(("shared", len(shared))), 0
        for light in c["lights"]:
            k = len(lights[light])
            if light not in taken:
                keep = [x for x in keep if x["lights"] != [light]]
                keep.append({"lights": [light], "clue": "-", "enumeration": str(k)})
                if whole and answers is not None:
                    answers[light] = whole[at:at + k]
            at += k
        shared.append((c, whole))
    pdf["clues"] = keep
    return shared


def shared_answers(rendered, clues, read=None):
    """`read` (blog_answers by default), where two clues starting on one light would collide on
    its key: each later one is read with the clues before it on that light
    left out, and kept under ("shared", i) for split_shared_leaders."""
    starts, later = [], []
    for c in clues:
        if c["enumeration"] and c["lights"][0] in starts:
            later.append(c)
        elif c["enumeration"]:
            starts.append(c["lights"][0])
    read = read or blog_answers
    out = read(rendered, [c for c in clues if not any(c is x for x in later)])
    for i, c in enumerate(later):
        # The clues before it stay in, so the walk passes their lines in the post and
        # reaches this clue's own (No 15,617: two clues led by 3, answers listed one after the other).
        rest = [x for x in clues if x is c or not any(x is y for y in later[i + 1:])]
        got = read(rendered, rest).get(c["lights"][0])
        if got:
            out[("shared", i)] = got
    return out


def entries_of(pdf, answers, grid):
    """build()'s entries: one per light, a linked clue's answer shared out by
    the grid's light lengths. None when a light has no answer; answers=None
    gives every light no answer, for a puzzle filed unsolved."""
    lights = rg.light_cells(grid)
    linked = [l for c in pdf["clues"] for l in c["lights"][1:]]
    # "See N", its count printed or not: its light takes its letters from the leader.
    clues = [c for c in pdf["clues"] if c["enumeration"] is not None
             and not (c["lights"][0] in linked and pointer_target(c["clue"], counted=True))]
    heads = {c["lights"][0] for c in clues}
    shared = {l for l in linked if l in heads or linked.count(l) > 1}
    stubs = {c["lights"][0]: c["clue"] for c in pdf["clues"] if c["lights"][0] in linked and c["lights"][0] not in heads}
    out, letters = [], {}
    for c in clues:
        whole = "?" * sum(len(lights[l]) for l in c["lights"])
        if answers is not None:
            whole = answers.get(c["lights"][0])
        if whole is None or len(whole) != sum(len(lights[l]) for l in c["lights"]):
            return None
        at = 0
        lead, way = c["lights"][0]
        for i, light in enumerate(c["lights"]):
            k = len(lights[light])
            answer, at = whole[at:at + k] if answers is not None else None, at + k
            if light in letters and letters[light] != answer:
                return None     # two answers that share a light disagree on it
            again = light in letters
            letters[light] = answer
            if i and (again or light in heads):
                continue        # filed under its own clue, or by an answer it also ends
            # A light running the other way names the leader's direction, or
            # "See 15" from 6 down is read as 15 down.
            see = f"See {lead}" if light[1] == way else f"See {lead} {way}"
            if light in shared:
                see = stubs.get(light, see)     # as printed: "See 4, 13, 28" names each answer it ends
            out.append({"number": light[0], "direction": light[1], "answer": answer,
                        "clue": c["clue"] if i == 0 else see,
                        "enumeration": c["enumeration"] if i == 0 else None,
                        # In the order the head prints them, which "See N" alone does not say.
                        **({"run": [f"{n}-{d}" for n, d in c["lights"]]} if i == 0 and len(c["lights"]) > 1 else {})})
    return out


def stubs_elsewhere(puzzle):
    """Name in each leader's `selfClued` the pointer light whose stub sends the solver to another answer it
    ends (groups.py: No 13,947's 3 down reads "See 24" and also ends "21, 3 ... (7,5)")."""
    by_id = {groups.entry_id(e): e for e in puzzle["entries"]}
    held = collections.defaultdict(set)
    for e in puzzle["entries"]:
        for eid in e.get("group") or []:
            held[eid].add(e["number"])
    for e in puzzle["entries"]:
        for eid in (e.get("group") or [])[1:]:
            text = by_id[eid]["clue"].get("text") or ""
            named = {int(n) for n in re.findall(r"\d+", text)}
            if groups.is_pointer(text) and e["number"] not in named and held[eid] & named \
                    and eid not in e.get("selfClued", ()):
                e.setdefault("selfClued", []).append(eid)
    return puzzle


def backsolve(clues, answers, pick=None):
    """(grid, None) when the clue list's numbers and counts fit exactly one
    grid (reconstruct_grid.unique_grid), else (None, why not). A linked
    clue's lights, and a "See N" one, go in with no length: the enumeration
    counts their sum, not each. The write-up's answers go in where they fit
    their light, so a grid they cross wrongly in is not one of the fits."""
    linked = {l for c in clues if len(c["lights"]) > 1 for l in c["lights"]}
    spec, words = {}, {}
    for c in clues:
        for light in c["lights"]:
            spec.setdefault(tuple(light), None)
        light = tuple(c["lights"][0])
        if c["enumeration"] is None or light in linked:
            continue
        spec[light] = clue_text.count_total(c["enumeration"])
        word = (answers or {}).get(light)
        if word and len(word) == spec[light]:
            words[light] = word
    order = sorted(spec, key=lambda l: (l[0], l[1] != "across"))
    side = tg.SIZE[ft_puzzles.CATEGORY]
    return rg.unique_grid([(n, d, spec[(n, d)]) for n, d in order], cols=side, rows=side,
                          words=[words.get(l) for l in order],
                          max_black_run=tg.MAX_BLACK_RUN[ft_puzzles.CATEGORY],
                          max_nodes=tg.DEFAULT_MAX_NODES, pick=pick)


def printed_grid(number):
    """A reconstruct_grid `pick`: of the grids that fit a clue list, the one whose rows hold the
    letters per row the printed solution's rows do, when exactly one does."""
    def pick(found):
        rows = printed_rows(number)
        if rows is None:
            return None
        fits = [g for g in found if len(g) == len(rows) and
                all(sum(c != "#" for c in g[y]) == len(rows[y] or "") for y in range(len(rows)))]
        return fits[0] if len(fits) == 1 else None
    return pick


def settle_grid(pdf, answers, number=None, filled=lambda: None, rebuild=True):
    """((grid, None or (how, why the PDF's vector grid was not used)), None) or (None, a
    Refusal): the PDF's own grid when it matches the clue list, else the grid of the solution a
    later PDF prints ("solution") when that matches it, else the one grid the clue list's numbers
    and counts fit ("backsolved"), which `rebuild` False leaves untried. `filled()` is printed_letters."""
    grid, other = pdf["grid"], None
    why = "PDF has no vector grid" if grid is None else grid_matches(grid, pdf["clues"])
    if why:
        printed = [re.sub(r"[^#]", ".", row) for row in filled() or []]
        if printed and not grid_matches(printed, pdf["clues"]):
            return (printed, ("solution", why)), None
        if not rebuild:
            return None, why
        # The vector art is missing or misread: the clue list's numbers and
        # counts rebuild the grid, filed only when exactly one fits.
        grid, rebuilt = backsolve(pdf["clues"], answers, printed_grid(number) if number else None)
        if grid is None:
            return None, refuse(f"backsolve-{rebuilt.cause}",
                                f"{why}; backsolving the clue list: {rebuilt}")
        other = "backsolved", why
        why = grid_matches(grid, pdf["clues"])
        if why:
            return None, why
    return (grid, other), None


def complete_enumerations(pdf, grid, rendered):
    """None once every clue the paper printed with no enumeration has one
    (c["missing_enum"]), else a Refusal. The count is its lights' cells in the
    grid; the word breaks are the write-up's answer's, so a clue with no answer
    there is refused (a count of one word would be a guess). The enumeration is
    added to the clue's text, as every other clue's is."""
    lights = rg.light_cells(grid)
    missing = [c for c in pdf["clues"] if c.get("missing_enum")]
    for c in missing:
        c["enumeration"] = str(sum(len(lights[tuple(l)]) for l in c["lights"]))
    spaced = blog_answers(rendered, pdf["clues"], words=True) if rendered else {}
    for c in missing:
        a = spaced.get(tuple(c["lights"][0]))
        if not a:
            lead = c["lights"][0]
            return refuse("unenumerated", f"{lead[0]} {lead[1]} is printed with no enumeration, and "
                          f"no write-up answer gives its word breaks")
        c["enumeration"] = ",".join(str(len(w)) for w in a.split())
        c["clue"] = f"{c['clue'].rstrip()} ({c['enumeration']})"
        del c["missing_enum"]
    return None


def pdf_lead(pdf, light):
    """The first light of the clue that holds `light`."""
    return next(c["lights"][0] for c in pdf["clues"] if light in c["lights"])


def adopt_unlisted(pdf):
    """(pdf, [lights adopted]) when each light the clue list lacks is the one
    that makes a single clue's enumeration add up (the FT printed "31 Official
    fruit for 1 (8,6)" for a clue whose head is "30, 31", and 27's (6,2,6) for
    "27, 28"): the clue's lights then include it, in grid order. None when the
    grid is missing, a listed light is not in it, or no one clue's count fits
    a light."""
    grid = pdf.get("grid")
    if grid is None:
        return None
    lights = rg.light_cells(grid)
    clues = [dict(c, lights=list(c["lights"])) for c in pdf["clues"]]
    listed = {tuple(l) for c in clues for l in c["lights"]}
    if listed - set(lights):
        return None
    adopted = []
    for u in sorted(set(lights) - listed, key=lambda l: (l[0], l[1] != "across")):
        fits = [c for c in clues if c["enumeration"]
                and clue_text.count_total(c["enumeration"]) ==
                sum(len(lights[tuple(l)]) for l in c["lights"]) + len(lights[u])]
        if len(fits) != 1:
            return None
        fits[0]["lights"] = sorted(fits[0]["lights"] + [u], key=lambda l: (l[0], l[1] != "across"))
        adopted.append(u)
    return (dict(pdf, clues=clues), adopted) if adopted else None


def mended_by_stub(pdf):
    """`pdf` with one linked head's misprinted number read as the light whose own "See N" names that head
    (No 14,047: "15, 2 What angels do ..." with "23 See 15" under DOWN), noted in "mended", or None. The
    slip and the stub must be the only ones of that head, each unaccounted for: no head lists the stub's
    light, no stub answers the number printed."""
    linked = {l for c in pdf["clues"] for l in c["lights"][1:]}
    stubs = {c["lights"][0]: t for c in pdf["clues"] if (t := pointer_target(c["clue"], counted=True))}
    for i, c in enumerate(pdf["clues"]):
        lead = c["lights"][0]
        slips = [l for l in c["lights"][1:] if stubs.get(l) != lead[0]]
        spare = [l for l, t in stubs.items() if t == lead[0] and l not in linked]
        if len(slips) == len(spare) == 1:
            lights = [spare[0] if l == slips[0] else l for l in c["lights"]]
            return dict(pdf, clues=[*pdf["clues"][:i], dict(c, lights=lights), *pdf["clues"][i + 1:]],
                        mended=f"{lead[0]} {lead[1]}'s head prints {slips[0][0]} for {spare[0][0]} {spare[0][1]}, "
                               f"which reads \"See {lead[0]}\"")
    return None


def readings(pdf):
    """(pdf, lights adopted) readings of one PDF's clue list, as printed first:
    then with a misprinted linked number read by its "See N" (mended_by_stub),
    then with the lights a clue's enumeration counts but its head omits, then
    read leniently (a clue printed with no enumeration)."""
    yield pdf, []
    if got := mended_by_stub(pdf):
        yield got, []
    got = adopt_unlisted(pdf)
    if got:
        yield got
    if pdf.get("text"):
        alt = dict(pdf, **parse_clues(pdf["text"], lenient=True))
        if any(c.get("missing_enum") for c in alt["clues"]):
            yield alt, []
            got = adopt_unlisted(alt)
            if got:
                yield got


#: "The 16 unnumbered clues are presented in alphabetical order of their solutions" (No 15,513).
PART_NUMBERED = re.compile(r"(?i)\bunnumbered clues\b")


def assemble(number, pdf, post, date, pdf_url, how):
    """(puzzle, None) or (None, why not): a Refusal, its `.cause` a REFUSAL_CAUSES key.
    Every paper puzzle has a day, so one with none is refused here rather than
    built for the write's SHAPE finding to refuse."""
    # The Christmas puzzle prints no number: the listing's own pairing stands.
    unnumbered = pdf["number"] is None and bool(pdf["setter"])
    if pdf["number"] != number and not unnumbered:
        return None, refuse("wrong-number", f"PDF says No {pdf['number']}")
    if date is None:
        return None, refuse("undated", "no print date: not on the FT's page, between dated "
                            "neighbours, or in a fit")
    # Only the clues are mandatory: with no write-up, or one missing an
    # answer, the puzzle files unsolved and the nightly backfill solves it.
    rendered = post["content"]["rendered"] if post else None
    first_why = None
    filled = functools.cache(lambda: printed_letters(number))
    if not pdf["clues"] or PART_NUMBERED.search(pdf.get("preamble") or ""):
        pdf, why = ft_pdf_jigsaw.numbered(number, pdf, rendered, filled(), sys.modules[__name__])
        if why:
            return None, refuse("unplaced", why)
    # A grid the FT prints, under any reading, comes before one rebuilt from the numbering.
    for (cand, adopted), rebuild in [(r, again) for again in (False, True) for r in readings(pdf)]:
        answers = cand.get("answers") or (shared_answers(rendered, cand["clues"]) if post else {})
        settled, why = settle_grid(cand, answers, number, filled, rebuild)
        if settled:
            break
        if rebuild:
            first_why = first_why or why
    else:
        return None, first_why
    pdf = cand
    grid, other = settled
    if adopted:
        # Which clue a missing head belongs to is the enumeration's word alone: the
        # write-up's answers, agreeing at every crossing, must confirm it.
        if any(pdf_lead(pdf, l) not in answers for l in adopted):
            return None, refuse("numbering-differs", f"the clue list lacks light(s) {adopted} that an "
                                f"enumeration counts, and the write-up gives no answer to confirm them")
    filled = [f"{c['lights'][0][0]}{c['lights'][0][1][0]}" for c in pdf["clues"] if c.get("missing_enum")]
    if filled:
        why = complete_enumerations(pdf, grid, rendered)
        if why:
            return None, why
        answers = shared_answers(rendered, pdf["clues"]) if post else {}
    # A head that starts a light an earlier clue starts ("28 and 7", "28 and 11") is that light's alsoLeads.
    shared = split_shared_leaders(pdf, answers)
    entries = entries_of(pdf, answers, grid) or entries_of(pdf, None, grid)
    unsolved = not entries[0].get("answer")
    rec = {"post_id": f"fifteensquared-{post['id']}" if post else None,
           "link": post.get("link") if post else pdf_url,
           "date": post["date"][:10] if post else None,
           "series": ft_puzzles.CATEGORY, "number": number,
           "setter": pdf["setter"], "entries": entries}
    row = {"grid": grid, "number": number, "how": "the FT's PDF"}
    puzzle, why = file_blog_puzzles.build(rec, row, SERIES, date, pdf["setter"])
    if why == file_blog_puzzles.CAUSES["answers-disagree"] and not unsolved:
        # The write-up's answers do not fit the PDF's grid (a typo in either, or a light read
        # wrong): file the clues alone. The answers are then the printed solution's, which
        # `solutions` reads off a later PDF, never the write-up's.
        rec["entries"] = entries_of(pdf, None, grid)
        unsolved = True
        puzzle, why = file_blog_puzzles.build(rec, row, SERIES, date, pdf["setter"])
    if why:
        return None, refuse(file_blog_puzzles.CAUSE_OF[why], why)
    groups.join_shared(puzzle, shared)
    stubs_elsewhere(puzzle)
    if pdf.get("preamble"):
        puzzle["preamble"] = pdf["preamble"]
    if pdf.get("jigsaw"):
        puzzle["cluesUnplaced"] = True
    puzzle["source"] = {"url": pdf_url,
                        "gridOrigin": "reconstructed" if other and other[0] == "backsolved" else "published"}
    if unsolved:
        return puzzle, None
    puzzle["solutions"]["check"] = (
        (f"clues read from the FT's printable PDF ({other[1]}), the grid "
         + ("backsolved from their numbering, the one grid that fits" if other[0] == "backsolved" else
            "from the solution a later PDF prints, its numbering matching the clue list")
         if other else
         "grid and clues read from the FT's printable PDF, its numbering matching "
         "the clue list")
        + ("" if not adopted else f"; the PDF's head omits {', '.join(f'{n} {d}' for n, d in adopted)}, "
           "which the enumeration of the clue counts")
        + ("" if not filled else f"; the enumeration of {', '.join(filled)} is not printed in the PDF: "
           "its count is the grid's, its word breaks the write-up's answer's")
        + (f"; {pdf['mended']}" if pdf.get("mended") else "")
        + ("" if not pdf.get("jigsaw") else "; each unnumbered clue on the light its fifteensquared answer fills")
        + "; every fifteensquared answer written into it with each crossing agreeing")
    return puzzle, None


def write_cause(e):
    """The REFUSAL_CAUSES key of a write the gate refused: the kind of the first
    finding a RefusedWrite carries (its flags are structured), else the plain one."""
    flags = getattr(e, "flags", None)
    return f"write-{flags[0][0].lower()}" if flags else "write-refused"


def puzzle_digest(pid):
    """What a refusal that leaned on puzzle `pid` saw of it: its date and content."""
    path = puzzle_paths.find(pid)
    if not path or not path.exists():
        return None
    p = json.loads(path.read_text(encoding="utf-8"))
    return [p.get("date"), puzzle_integrity.content_hash(p)]


def judged_on(number, cause, leans, pdfs, date, url, how, post):
    """A digest of everything a refusal of `number` was decided on. While it stands, `file`
    does not read the PDF again."""
    files = PARSER_FILES + (GATE_FILES if cause.startswith("write-") else ())
    printed = ([stamp(m, pdfs[m]) for m in range(number, number + SOLUTION_WINDOW + 1) if m in pdfs]
               if cause.startswith(("backsolve", "unplaced")) else None)    # printed_letters read these
    return digest(parser_version(files), stamp(number, pdfs[number]), date and date.isoformat(), url, how,
                  post and [post.get("id"), post.get("at")], [[p, puzzle_digest(p)] for p in leans], printed)


def read_ledger(path):
    """{number: its last row} of the attempts ledger."""
    out = {}
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return out
    for ln in text.splitlines():
        try:
            row = json.loads(ln)
            out[row["number"]] = row
        except (ValueError, KeyError, TypeError):
            continue        # a torn last line
    return out


def skip_reason(why):
    return re.sub(r"\d+[ad]\b.*|\(.*", "", why).strip()


def file(write=True, limit=None, numbers=None, log=print):
    """File every fetched PDF not yet in puzzles/, newest first. (filed, skipped). One refused
    before is not read again while what it was judged on stands, unless `numbers` asks."""
    idx = read_index(move=write)["puzzles"]
    posts = blog_posts()
    pdfs = held()
    todo = sorted(pdfs, reverse=True)
    if numbers:
        todo = [n for n in todo if numbers[0] <= n <= numbers[1]]
    filed, skipped = [], collections.Counter()
    on_disk = functools.cache(ft_puzzles.held_by_content)
    ledger_file = local(LEDGER, move=write)
    ledger = read_ledger(ledger_file)
    fitted = fitted_dates([n for n in todo if not puzzle_path(SERIES, n).exists()
                           and not idx.get(str(n), {}).get("date")], idx, posts)
    for n in todo:
        if puzzle_path(SERIES, n).exists():
            skipped["already filed"] += 1
            continue
        if limit is not None and len(filed) >= limit:
            break
        entry = idx.get(str(n), {})
        # The FT's own crossword page printed the day beside the link.
        # A listing that gave two numbers one day (a Saturday prize listed on
        # the Friday) is no day for either: the later number takes its place in the sequence.
        shared = entry.get("date") and sum(1 for v in idx.values() if v.get("date") == entry["date"]) > 1
        date = (datetime.date.fromisoformat(entry["date"]) if entry.get("date") and not shared
                else neighbour_date(n, dict(idx, **{str(n): {}})) or fitted.get(n))
        leans, full = [], ""
        try:
            how = how_of(n, pdfs[n])
            judged = date, entry.get("url"), how, posts.get(n)
            last = ledger.get(n)
            if (numbers is None and last and not last.get("filed") and last.get("key")
                    == judged_on(n, last.get("cause") or "", last.get("leans") or [], pdfs, *judged)):
                skipped[skip_reason(last["why"])] += 1
                continue
            post = load_post(posts[n]) if n in posts else None
            data = pdf_bytes(n, pdfs[n])
            try:
                pdf = read_pdf(data)
                puzzle, why = assemble(n, pdf, post, date, entry.get("url"), how)
            except (OSError, MemoryError):
                raise                                     # not the PDF's verdict
            except Exception as e:                        # a malformed PDF is one puzzle
                puzzle, why = None, refuse("unreadable", f"unreadable: {type(e).__name__}: {e}"[:160])
        except OSError as e:
            if not read_failed(e):
                raise
            skipped["read failed, tried again next run"] += 1
            log(f"  {n}: read failed: {e}")
            continue
        # A dry run runs the write's own checks, so it cannot promise what the write then refuses.
        if puzzle is not None and (refused := filing.place(
                puzzle, puzzle_path(SERIES, n), GENERATOR if how == "live" else GENERATOR_WAYBACK,
                held=on_disk, write=write, check_dry=True)):
            cause = "reprint" if isinstance(refused, str) else write_cause(refused)
            puzzle, why, full = None, refuse(cause, filing.reason(refused, 120)), str(refused)
        if puzzle is not None:
            filed.append(puzzle["id"])
            log(f"  filed {puzzle['id']}")
        else:
            skipped[skip_reason(why)] += 1
            log(f"  {n}: {why}")
        if write:
            row = {"number": n, "filed": puzzle is not None, "why": why}
            if puzzle is None:
                leans = sorted(set(re.findall(r"\b[a-z]+-\d+\b", full)) - {f"{SERIES}-{n}"})
                row.update(cause=why.cause, leans=leans,
                           key=judged_on(n, why.cause, leans, pdfs, *judged))
            ledger_file.parent.mkdir(parents=True, exist_ok=True)
            with ledger_file.open("a") as f:
                f.write(json.dumps(row) + "\n")
    return filed, skipped


def redate(write=True, log=print):
    """Move each blog-filed puzzle to the day the FT's own listing gives it
    (ft_puzzles.listing_dates), as many passes as the neighbours' ordering check
    needs. (moved ids, refused ids)."""
    held = {}
    for path in puzzle_paths.puzzle_files(SERIES):
        rec = json.loads(path.read_text())
        if rec.get("number") and (rec.get("source") or {}).get("acquiredBy") == ft_puzzles.GENERATOR:
            held[rec["number"]] = (path, rec)
    want = ft_puzzles.listing_dates({n: datetime.date.fromisoformat(r["date"]) for n, (_, r) in held.items()})
    # A puzzle the listing gave no day, still on a day the listing gives another
    # number, is a run's tail the Saturday shift pushed: dated by the sequence.
    idx = read_index()["puzzles"]
    taken = {d.isoformat() for d in want.values()}
    for n, (_, r) in held.items():
        if n not in want and not idx.get(str(n), {}).get("date") and r["date"] in taken:
            if (d := neighbour_date(n, dict(idx, **{str(m): dict(idx.get(str(m), {}), date=w.isoformat())
                                                    for m, w in want.items()}))):
                want[n] = d
    todo = [n for n in sorted(want) if want[n].isoformat() != held[n][1]["date"]]
    moved = []
    while todo and write:
        stuck = []
        for n in todo:
            path, rec = held[n]
            try:
                write_puzzle_file(path, {**rec, "date": want[n].isoformat()})
                moved.append(n)
            except ValueError:
                stuck.append(n)
        if len(stuck) == len(todo):
            break
        todo = stuck
    log(f"redated {len(moved)}; {len(todo) if write else len(todo)} left")
    return moved, todo


# ------------------------------------------------------------------ preambles

def preamble_backlog():
    """{number: path}: every stored FT puzzle with no preamble. Those read off
    fifteensquared's write-up never carry the paper's note; those read from a
    Gale scan may have lost it; the FT's PDF prints it for either."""
    out = {}
    for path in (TOOLS.parent / "puzzles" / SERIES).glob("*/ftcryptic-*.json"):
        if '"preamble"' not in path.read_text():
            out[int(path.stem.rsplit("-", 1)[1])] = path
    return out


def fill_preambles(write=True, numbers=None, log=print):
    """Give each backlog puzzle whose PDF is cached the note that PDF prints.
    (filled ids, {why not: count}). The note is read as the puzzle's own only
    when the PDF is this puzzle's number."""
    idx = read_index()["puzzles"] if local(INDEX, move=False).exists() else {}
    pdfs = held()
    filled, skipped = [], collections.Counter()
    for n, path in sorted(preamble_backlog().items()):
        if numbers and not numbers[0] <= n <= numbers[1]:
            continue
        if n not in pdfs:
            skipped["no PDF held"] += 1
            continue
        try:
            pdf = read_pdf(pdf_bytes(n, pdfs[n]))
        except Exception as e:
            skipped[f"unreadable: {type(e).__name__}"] += 1
            continue
        # The Christmas puzzle prints no number (as in assemble): the held PDF's pairing stands.
        if pdf["number"] != n and not (pdf["number"] is None and pdf["setter"]):
            skipped["PDF is another number"] += 1
            continue
        note = pdf.get("preamble")
        if not note:
            skipped["PDF prints no note"] += 1
            continue
        puzzle = json.loads(path.read_text())
        url = idx.get(str(n), {}).get("url") or "the FT's PDF"
        puzzle["preamble"] = note
        why = f"preamble read from the FT's PDF {url}"
        check = puzzle.setdefault("solutions", {}).get("check")
        if check:
            puzzle["solutions"]["check"] = f"{check}; {why}"
        elif "origin" in puzzle["solutions"]:
            puzzle["solutions"]["check"] = why
        try:
            write_puzzle_file(path, puzzle, dry_run=not write)
        except ValueError as e:
            skipped[f"refused on write: {str(e).split(': ', 1)[-1][:100]}"] += 1
            continue
        filled.append(puzzle["id"])
        log(f"  {puzzle['id']}: {note[:100]}")
    return filled, skipped


# ------------------------------------------------------------------ printed solutions

#: Each PDF prints yesterday's solution, and from 2011 a second one a fortnight old,
#: under "Solution 15,308" in a small face. Held PDFs after a puzzle's own, up to this many numbers on, are looked in.
SOLUTION_LABEL = re.compile(r"solution\s+(\d{1,2},?\d{3})\s*$", re.I)
SOLUTION_WINDOW = 16
#: A solution letter's font size, against the clue text's 8 or more (the grid's own numbers are as small, above the label).
SOLUTION_SIZE = 7


def solution_letters(chars):
    """The letters of `chars` as the solution grid prints them: a font with no
    usable map hands each capital back as its glyph id, A-Z as "$" to "=" (the
    digits, too, are letters: 1 is N). None when they are neither."""
    chars = "".join(chars)
    if chars and all("$" <= c <= "=" for c in chars):
        return "".join(chr(ord(c) + 29) for c in chars)
    return chars if chars and all("A" <= c <= "Z" for c in chars) else None


def solution_rows(path_or_bytes):
    """{puzzle number: [letters of each row, top first]} of the solution grids
    this PDF prints, each under its "Solution N" label. A row holds the letters
    of its white cells in order (a block prints nothing). A grid that does not
    read is left out."""
    return {n: ["".join(t for _, t in row) for _, row in rows] for n, rows in solution_pieces(path_or_bytes).items()}


def solution_letters_grid(rows):
    """The filled grid ["SO#IT", ...] one solution's `rows` (solution_pieces) print: its cells are as
    wide as its rows are apart, so where each piece of a row starts says its column. None unless
    every letter falls in a cell of its own in a square grid."""
    if len(rows) < 2:
        return None
    size, left = len(rows), min(x for _, row in rows for x, _ in row)
    pitch = (rows[0][0] - rows[-1][0]) / (size - 1)
    grid = []
    for y, row in rows:
        cells = [(round((x - left) / pitch) + i, c) for x, letters in row for i, c in enumerate(letters)]
        at = dict(cells)
        if len(at) != len(cells) or max(at) >= size:
            return None
        grid.append("".join(at.get(x, "#") for x in range(size)))
    return grid


def solution_pieces(path_or_bytes):
    """{puzzle number: [(height on the page, [(x, letters)] left first) of each row, top first]} of the
    solution grids this PDF prints: a piece is a run of letters the PDF draws together."""
    import pypdf
    data = path_or_bytes if isinstance(path_or_bytes, bytes) else Path(path_or_bytes).read_bytes()
    page = pypdf.PdfReader(io.BytesIO(data)).pages[0]
    pieces = []

    def visit(text, cm, tm, font, size):
        if text and text.strip():
            m = pdf_matrix.mul([float(v) for v in tm], [float(v) for v in cm])
            pieces.append((text, m[4], m[5], float(size) * (abs(m[0]) or 1)))
    page.extract_text(visitor_text=visit)
    labels = sorted(((x + 2.8 * sz, y, int(m.group(1).replace(",", ""))) for t, x, y, sz in pieces
                     if sz >= SOLUTION_SIZE and (m := SOLUTION_LABEL.search(t.strip()))),
                    key=lambda l: l[0])
    out = {}
    for t, x, y, sz in pieces:
        # From 2016 the two labels are one piece of text ("Solution 15,523 Solution 15,513"): the grids under
        # them are as wide as they are tall, so the first ends that far right of its left edge.
        pair = [int(n.replace(",", "")) for n in re.findall(r"(?i)solution\s+(\d{1,2},?\d{3})", t)]
        if sz < SOLUTION_SIZE or len(pair) != 2:
            continue
        small = [(px, py, letters) for u, px, py, usz in sorted(pieces, key=lambda q: -q[2])
                 if usz < SOLUTION_SIZE and py < y - 2 and px >= x - 65
                 and (letters := solution_letters(["".join(u.split())]))]
        rows, tops = collections.defaultdict(list), []
        for px, py, letters in small:
            if not tops or tops[-1] - py > 2:
                tops.append(py)
            rows[tops[-1]].append((px, letters))
        if len(tops) < 2:
            continue
        pitch = (tops[0] - tops[-1]) / (len(tops) - 1)
        middle = min(px for px, _, _ in small) + (len(tops) - 0.5) * pitch
        labels = [l for l in labels if l[2] not in pair]
        for number, mine in zip(pair, (lambda px: px < middle, lambda px: px >= middle)):
            half = [(top, sorted(p for p in rows[top] if mine(p[0]))) for top in tops]
            if all(row for _, row in half):
                out[number] = half
    for i, (x, y, number) in enumerate(labels):
        # Side by side, each label is centred over its grid: the boundary is half way between the centres.
        side = [labels[j] for j in (i - 1, i + 1) if 0 <= j < len(labels) and abs(labels[j][1] - y) < 4]
        # `x` is the label's centre. A grid is about 105 wide, so one with no neighbour on its left starts less than 65 left of it.
        left = max([(l[0] + x) / 2 for l in side if l[0] < x], default=x - 65)
        right = min([(l[0] + x) / 2 for l in side if l[0] > x], default=float("inf"))
        rows, tops = collections.defaultdict(list), []
        for t, px, py, sz in sorted(pieces, key=lambda q: -q[2]):
            # Only pieces of capitals: the prize-puzzle notice below a label is small too.
            letters = solution_letters(["".join(t.split())]) if sz < SOLUTION_SIZE and py < y - 2 and left <= px < right else None
            if letters:
                # A row's pieces sit within a point of each other (172.8 and 172.7).
                if not tops or tops[-1] - py > 2:
                    tops.append(py)
                rows[tops[-1]].append((px, letters))
        if rows:
            out[number] = [(r, sorted(rows[r])) for r in sorted(rows, reverse=True)]
    return out


#: {memo file, or None off the media disk: {PDF number: [key, {number: rows}]}}
_PRINTED = {}


def printed_memo():
    """(the memo file of what each PDF prints, its entries); no file for a test's own folder."""
    path = media_manifest.DIR / "ft-pdf-printed.jsonl" if media_manifest.on_media(PDFS) else None
    if path not in _PRINTED:
        memo = _PRINTED[path] = {}
        if path and path.exists():
            for ln in path.read_text(encoding="utf-8").splitlines():
                try:
                    r = json.loads(ln)
                    memo[r["pdf"]] = [r["key"], {int(k): v for k, v in r["rows"].items()}]
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue        # a torn last line
    return path, _PRINTED[path]


def printed_of(number, row, log=print):
    """solution_rows of held PDF `number`, remembered (nothing and unreadable too) until the PDF
    or the reader changes. An OSError reading it is raised, never remembered."""
    path, memo = printed_memo()
    key = digest(parser_version(PRINTER_FILES), stamp(number, row))
    if number in memo and memo[number][0] == key:
        return memo[number][1]
    data = pdf_bytes(number, row)
    try:
        rows = solution_rows(data)
    except (OSError, MemoryError):
        raise
    except Exception as e:
        log(f"  {number}: solution unreadable: {type(e).__name__}: {str(e)[:80]}")
        rows = {}
    memo[number] = [key, rows]
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"pdf": number, "key": key, "rows": rows}) + "\n")
    return rows


def printed_in(number, log=print, pdfs=None):
    """(m, the solution rows of puzzle `number`) from the first held PDF after it, No m, that
    prints its "Solution N" (solution_rows), or None."""
    pdfs = held() if pdfs is None else pdfs
    for m in range(number, number + SOLUTION_WINDOW + 1):
        if m in pdfs and number in (rows := printed_of(m, pdfs[m], log)):
            return m, rows[number]
    return None


def printed_rows(number, log=print, pdfs=None):
    """The solution rows of puzzle `number` (printed_in), or None."""
    return (printed_in(number, log, pdfs) or (None, None))[1]


def printed_letters(number):
    """The filled grid the printed solution of `number` draws (solution_letters_grid), or None."""
    pdfs = held()
    if not (got := printed_in(number, pdfs=pdfs)):
        return None
    m = got[0]
    return solution_letters_grid(solution_pieces(pdf_bytes(m, pdfs[m]))[number])


def light_cells(puzzle):
    """{(number, direction): [(x, y) of its cells]} of a stored puzzle."""
    out = {}
    for e in puzzle["entries"]:
        x, y, across = e["position"]["x"], e["position"]["y"], e["direction"] == "across"
        out[(e["number"], e["direction"])] = [(x + i * across, y + i * (not across)) for i in range(e["length"])]
    return out


def read_off_rows(puzzle, rows):
    """{(x, y): letter} of the puzzle's white cells read from the solution's
    `rows`, or None unless the rows are the grid's: one per row of the grid,
    holding exactly as many letters as the row has white cells."""
    white = sorted({c for cells in light_cells(puzzle).values() for c in cells}, key=lambda c: (c[1], c[0]))
    height = puzzle["dimensions"]["rows"]
    # A line of notice text set in capitals is no row of the grid.
    rows = [r for r in rows if len(r) <= puzzle["dimensions"]["cols"]]
    per_row = collections.defaultdict(list)
    for x, y in white:
        per_row[y].append((x, y))
    if len(rows) != height or any(len(rows[y] or "") != len(per_row.get(y, [])) for y in range(height)):
        return None
    return {c: rows[c[1]][i] for y in range(height) for i, c in enumerate(per_row.get(y, []))}


def unsolved_by_print(write=True, numbers=None, log=print):
    """Fill the answers of every stored FT puzzle with a light lacking one from
    the solution grid a later held PDF prints (tools/hand_answers: the print's
    own answer). A grid is taken only when its rows are the puzzle's, letter
    for letter in count, and every answer the file already holds agrees with it.
    (ids filled, {why not: ids})."""
    import hand_answers
    filled, left = [], collections.defaultdict(list)
    pdfs = held()
    for path in puzzle_paths.puzzle_files(SERIES):
        n = int(path.stem.rsplit("-", 1)[1])
        if numbers and not numbers[0] <= n <= numbers[1]:
            continue
        text = path.read_text()
        puzzle = json.loads(text)
        lacking = [e for e in puzzle["entries"] if not e.get("solution")]
        if not lacking:
            continue
        try:
            got = printed_rows(n, log, pdfs)
        except OSError as e:
            if not read_failed(e):
                raise
            log(f"  {puzzle['id']}: read failed: {e}")
            left["read failed, tried again next run"].append(puzzle["id"])
            continue
        if got is None:
            left["no later PDF prints its solution"].append(puzzle["id"])
            continue
        cells = read_off_rows(puzzle, got)
        if cells is None:
            left["the printed rows are not the grid's"].append(puzzle["id"])
            continue
        clash = [e for e in puzzle["entries"] if e.get("solution")
                 and "".join(cells[c] for c in light_cells(puzzle)[(e["number"], e["direction"])]) != e["solution"]]
        if clash:
            left["a held answer disagrees with the print"].append(puzzle["id"])
            continue
        rows = [(puzzle["id"], e["number"], e["direction"],
                 "".join(cells[c] for c in light_cells(puzzle)[(e["number"], e["direction"])])) for e in lacking]
        done = hand_answers.apply(rows, write=write)
        if done["refused"]:
            left["hand_answers refused: " + done["refused"][0][1][:60]].append(puzzle["id"])
            continue
        filled.append(puzzle["id"])
        log(f"  {puzzle['id']}: {len(rows)} answers from the printed solution")
    return filled, left


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=("index", "orphans", "unlisted", "fetch", "file", "solutions", "all", "preambles", "redate"))
    ap.add_argument("--stride-days", type=int, default=0,
                    help="index: skip a capture this close after the last read")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--numbers", help="A-B: only puzzle numbers in this range")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--cached", action="store_true",
                    help="preambles: read only the PDFs already held; no listing or download")
    a = ap.parse_args(argv)
    numbers = tuple(int(x) for x in a.numbers.split("-")) if a.numbers else None
    if a.step == "redate":
        moved, left = redate(write=not a.dry_run)
        print(f"left: {left}")
        return 0
    if a.step == "preambles":
        # One pass over the backlog: index the listing pages (strided), fetch the
        # PDFs of the puzzles that lack a preamble, then fill what they print.
        if not a.cached:
            index(stride_days=a.stride_days or 21)
            fetch(a.limit, numbers, only=set(preamble_backlog()))
        filled, skipped = fill_preambles(write=not a.dry_run, numbers=numbers)
        print(f"{'would fill' if a.dry_run else 'filled'} {len(filled)}")
        for why, k in skipped.most_common():
            print(f"  skipped {k}: {why}")
        return 0
    if a.step in ("index", "all"):
        index(stride_days=a.stride_days)
    if a.step == "unlisted":
        pdfs = held()
        unlisted(n for n in preamble_backlog() if n not in pdfs
                 and (not numbers or numbers[0] <= n <= numbers[1]))
    if a.step in ("orphans", "all"):
        orphans()
    if a.step in ("fetch", "all"):
        fetch(a.limit, numbers)
    if a.step in ("file", "all"):
        filed, skipped = file(write=not a.dry_run, limit=a.limit, numbers=numbers)
        print(f"{'would file' if a.dry_run else 'filed'} {len(filed)}")
        for why, k in skipped.most_common():
            print(f"  skipped {k}: {why}")
    if a.step in ("solutions", "all"):
        filled, left = unsolved_by_print(write=not a.dry_run, numbers=numbers)
        print(f"{'would fill' if a.dry_run else 'filled'} {len(filled)}")
        for why, ids in sorted(left.items(), key=lambda kv: -len(kv[1])):
            print(f"  left {len(ids)}: {why}")
    return 0


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    sys.exit(downloads.deferrable(main))
