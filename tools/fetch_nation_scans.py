#!/usr/bin/env python3
"""The queue's fetch source "nation": archive.org's page scans of The Nation (collection pub_nation), laid out as
editions of the main route's Nation paper (tools/file_archive_org_puzzles.py NATION), one dated issue a unit
(tools/edition_queue.py --fetch nation).

An issue's edition is ARCHIVE_ORG/NationScans<year>/<date>/ holding the crossword page(s) as leaf_NNNN.jpg and a
pages.json ({"item", "edition", "date", "leaves", "crossword_pages": [{"leaf", "width", "height", "file"}], "url"}), no
djvu.xml.gz: the page is read from its ink by the queue's two OCR readers, like a Gale page. The leaf is archive.org's own
(BookReaderImages.php, one leaf a request, never the jp2.zip), laid out with white added to its right (NATION_PAD): the
grid is under half the page's width, where fa.grid_shaped's size test, measured against a 3296px page, takes a grid
under about a third of it. Every other step (the title, the grid, the clue columns, the solution list of the issue after
it, the answers) is the main route's.

Fetch units sit behind every scan and read in the queue's order and run one at a time (FETCHERS["nation"]); the queue
reads the editions they lay out in yield order, like any paper's (tools/first_reads.py).

A plan() lists, off two small files and no network:
  - {"listing": True}   the collection's issue list, searched again every LISTING_SECONDS (scan_fetch.nation_ids, paged);
  - {"day": D}          an issue (its item, and the "_0" copy of it some dates have) not laid out yet, those whose first
                        pass (`scan_fetch.py nation`) found a crossword page first, then by date.
  - {"volumes": True}   the bound half-year volumes' list (nation<vol>(jan|jul)newy, scan_fetch-style search, paged), searched
                        again every LISTING_SECONDS;
  - {"volume": V}       a bound volume (archive.org keeps one item a half-year, ~600-1000 leaves, 1943-47 and 1951-69) not
                        laid out yet, or whose days a per-issue item was to cover that it did not (gap fill): see lay_out_volume.
An issue's crossword leaf is found by its text: the leaf whose words hold the clue lists' ACROSS and DOWN headings (a
page whose text names none: the regular place, the last pages of the issue). A leaf the first pass saved is copied,
not fetched again. Requests are DELAY seconds apart. An issue with no crossword in its text keeps a ledger row only.

A bound volume holds one crossword page an issue near the issue's end (the run-on solution list of the issue before at its
foot, a running head with the issue's date), but not every one: where the binder left a loose page out (the contents line
reads "opposite 68" and the next leaf is the next issue's front), nothing is laid out. The volume's hOCR text is fetched
(two small files, never the jp2 zip), the leaves whose text holds the clue lists are the puzzle leaves, an issue's date is
the one date its running heads repeat in the leaves since the last puzzle leaf, and only those leaves are fetched, one
request at a time.

Files under downloads.NATION_SCANS:
  index.json    the first pass (`scan_fetch.py nation`): its issues' saved text and leaves are used, not fetched again
  ids.json      the collection's issue list and when it was made
  volumes.json  the bound volumes' list ({identifier: year}) and when it was made
  issues.jsonl  one row an issue day dealt with here (scan_fetch.LEDGER), and one row a volume dealt with
                ({"item", "date": None, "volume": True, "issues", "laid", "deferred"})
"""
import collections
import datetime
import gzip
import io
import itertools
import json
import os
import re
import shutil
import time
import urllib.error
import urllib.parse
from pathlib import Path
from xml.etree import ElementTree

import downloads
import media_manifest
import nation_anchors
import page_push
import scan_fetch

#: What fetch_unit reaches besides this module (tests check it).
MODULES = ("desktop_busy", "desktop_hosts", "downloads", "local_config", "media_manifest", "nation_anchors", "page_push", "scan_fetch",
           "tgrh_push")
LISTING = "ids.json"
VOLUMES = "volumes.json"
LISTING_ROWS = 500
LISTING_SECONDS = 7 * 86400
MIN_FREE_GB = 30
#: The first day of the Nation's weekly cryptic (series.py: 1943), and the last day its printed numbers are known to
#: (the last of nation_anchors.ANCHORS, which fa.NATION_ANCHORS is): the issues between them are the plan's.
FIRST_DAY, LAST_DAY = "1943-01-01", nation_anchors.ANCHORS[-1][0].isoformat()
#: The item dir of an edition's year under downloads.ARCHIVE_ORG: fa.NATION.item matches it.
EDITION_ITEM = "NationScans{}"
#: How much wider than the scan the laid-out page is: the Nation's grid is 0.46 of the page's width, and a page 1.8
#: times as wide shows it 0.26, 840px at fa.SCAN_WIDTH, in the middle of grid_shaped's 500-1100.
NATION_PAD = 1.8
#: The bound volumes' leaves show the grid 0.52-0.57 of the page's width (leaves 66, 37, 35 of vols 172, 186, 209 measured by
#: eye: 0.52, 0.57, 0.55), not the per-issue scans' 0.46: 2.1 times as wide gives 0.26 there too.
VOLUME_PAD = 2.1
#: The crossword's place when a text names no page: leaves from the end of the issue (the regular place, read off
#: the 1944-49 issues whose text names one: 2 from the end 57 times in 123, 3 42, 4 18, 5 5).
REGULAR = (2, 3, 4)
#: The words of the clue lists' headings, and of a page that names a crossword.
ACROSS_DOWN = (re.compile(r"\bACROSS\b"), re.compile(r"\bDOWN\b"))
CROSSWORD = re.compile(r"cross-?\s?word", re.IGNORECASE)  # "Cross-Word Puzzle No. 6" (1943)
#: How many of an issue's last leaves a page with the clue lists is looked for in, and most leaves one issue lays out.
TAIL = 8
MOST_LEAVES = 3
#: A volume's puzzle leaf: its text holds the clue lists, or (the headings OCR'd badly) at least this many "(7)" or "(5,4)"
#: letter counts, of which a clue list has 26-60 and a page of other text almost none.
MIN_COUNTS = 8
CLUE_COUNTS = re.compile(r"\(\d{1,2}(?:\s?[,-]\s?\d{1,2})*\)")
MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
#: A running head's date: "July 7, 1969", "FEBRUARY 14, 1958".
HEAD_DATE = re.compile(r"\b(" + "|".join(MONTHS) + r")\s+(\d{1,2}),?\s+(\d{4})\b", re.IGNORECASE)
JPEG_QUALITY = 92
#: Seconds a rename of the finished edition dir is retried for after the share refuses it (EACCES while the server
#: still holds a handle on a file just written).
MOVE_WAITS = (3.0, 6.0, 12.0, 24.0)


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


def issue_days(ids, first):
    """{day: [items]} of the issues between FIRST_DAY and LAST_DAY in `ids` and the first pass's `first`: the plain
    identifier before its "_0" copy."""
    days = {}
    for item in {*ids, *first}:
        day = scan_fetch.issue_date(item)
        if day and FIRST_DAY <= day <= LAST_DAY:
            days.setdefault(day, []).append(item)
    return {day: sorted(items, key=lambda i: (len(i), i)) for day, items in days.items()}


def read_volumes(root):
    """({identifier: year} of the bound volumes, when it was made) off volumes.json, (None, 0) when there is none."""
    got = read_json(Path(root) / VOLUMES)
    return (got["volumes"], got["at"]) if got else (None, 0)


def dealt_days(root):
    """The days with a ledger row: laid out, or looked at and holding no crossword (a volume's own row names no day)."""
    return {r.get("date") for r in scan_fetch.ledger_rows(root) if r.get("date")}


def volume_due(item, rows):
    """Whether bound volume `item` is to be laid out: it has no row of its own yet, or a day it left to a per-issue item
    (its row's `deferred`) has since been dealt with and holds no edition, which the volume then lays out."""
    marks = [r for r in rows if r.get("volume") and r.get("item") == item]
    if not marks:
        return True
    empty = {r["date"] for r in rows if r.get("date") and not r.get("edition") and not r.get("volume")}
    return any(d in empty for d in marks[-1].get("deferred") or ())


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
    volumes, volumes_at = read_volumes(root)
    first = read_json(root / "index.json") or {}
    units = []
    if ids is None or time.time() - at >= LISTING_SECONDS:
        units.append({"rel": "_listing", "listing": True, "reason": "item listing stale"})
    if volumes is None or time.time() - volumes_at >= LISTING_SECONDS:
        units.append({"rel": "_volumes", "volumes": True, "reason": "volume listing stale"})
    rows = scan_fetch.ledger_rows(root)
    # The volumes come before the days: a day of theirs a per-issue item covers is left to it (lay_out_volume).
    first_year, last_year = int(FIRST_DAY[:4]), int(LAST_DAY[:4])
    units += [{"rel": f"volume/{v}", "volume": v, "year": y, "reason": "not laid out"}
              for v, y in sorted((volumes or {}).items(), key=lambda kv: (kv[1], kv[0]))
              if first_year <= y <= last_year and volume_due(v, rows)]
    done = dealt_days(root)
    days = issue_days(ids or [], first)

    def found(day):
        return any((first.get(i) or {}).get("pages") for i in days[day])
    todo = sorted((d for d in days if d not in done), key=lambda d: (not found(d), d))
    return units + [{"rel": f"day/{d}", "day": d, "items": days[d], "reason": "not laid out"} for d in todo]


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
    import fcntl  # POSIX only: the desktop imports this module too
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return "busy"
    except OSError:
        pass
    if shutil.disk_usage(root).free / 1e9 < MIN_FREE_GB:
        log(f"under {MIN_FREE_GB} GB free in {root}; no fetch")
        return "disk"
    time.sleep(scan_fetch.DELAY)  # each unit is a process of its own: the pacing between units
    try:
        if unit.get("volumes"):
            found = nation_volumes()
            if not found:
                log("the volume listing came back empty; kept the old one")
                return "failed"
            old = read_volumes(root)[0] or {}
            scan_fetch.write(str(root / VOLUMES), json.dumps({"at": time.time(), "volumes": {**old, **found}}).encode())
            log(f"{len(found)} bound volumes listed")
            return "fetched"
        if unit.get("volume"):
            got = lay_out_volume(root, unit["volume"], unit["year"])
            page_push.push(log=log)
            return got
        if unit.get("listing"):
            ids = scan_fetch.nation_ids()
            if not ids:
                log("the issue listing came back empty; kept the old one")
                return "failed"
            old = read_listing(root)[0] or []
            scan_fetch.write(str(root / LISTING), json.dumps({"at": time.time(), "ids": sorted(set(ids) | set(old))}).encode())
            log(f"{len(ids)} issues listed")
            return "fetched"
        got = lay_out_day(root, unit["day"], unit["items"])
        page_push.push(log=log)  # here, not in a thread: this process ends with its unit
        return got
    except (urllib.error.URLError, OSError, ValueError, KeyError, TypeError, AttributeError, TimeoutError) as e:
        log(f"{unit['rel']}: {type(e).__name__}: {e}; left for the next run")
        return "outage" if down(e) else "failed"


# ------------------------------------------------------------ finding the crossword leaf

def object_texts(xml):
    """[text] per leaf of a djvu.xml, by the leaf's number: an OBJECT's PAGE param ("..._0028.djvu"), else its order."""
    out = {}
    for i, m in enumerate(re.finditer(r"<OBJECT\b(.*?)</OBJECT>", xml, re.S)):
        pm = re.search(r'name="PAGE"\s+value="[^"]*?_(\d+)\.djvu"', m.group(1))
        out[int(pm.group(1)) if pm else i] = " ".join(re.findall(r"<WORD[^>]*>([^<]*)</WORD>", m.group(1)))
    return [out.get(k, "") for k in range(max(out) + 1)] if out else []


def hocr_texts(base):
    """[text] per leaf from the item's hOCR search text cut by its page index, or None when either is missing or the
    offsets do not fit the text."""
    index, text = scan_fetch.get(base + "_hocr_pageindex.json.gz"), scan_fetch.get(base + "_hocr_searchtext.txt.gz")
    if not index or not text:
        return None
    index = json.loads(gzip.decompress(index))
    text = gzip.decompress(text).decode("utf-8", "replace")
    if not index or index[0][0] != 0 or any(a[1] != b[0] for a, b in itertools.pairwise(index)) or index[-1][1] != len(text):
        return None
    return [text[start:end] for start, end, *_ in index]


def saved_texts(root, item):
    """[text] per leaf of the first pass's saved djvu.xml.gz of `item`, or None where it saved none."""
    path = Path(root) / item / "djvu.xml.gz"
    if not path.exists():
        return None
    return object_texts(gzip.decompress(path.read_bytes()).decode("utf8", "replace")) or None


def has_lists(text):
    """Whether a leaf's `text` holds the clue lists' ACROSS and DOWN headings."""
    return all(p.search(text) for p in ACROSS_DOWN)


def crossword_leaves(texts, count):
    """The leaves of an issue of `count` leaves, texts per leaf `texts` (None: no text) that hold the crossword,
    fewest first: those with the clue lists, those of the last TAIL leaves first; with no text, REGULAR's places. []
    where a text shows none (no page names a crossword)."""
    if texts is None:
        return [count - k for k in REGULAR if count - k >= 0]
    hits = [i for i, t in enumerate(texts) if has_lists(t)]
    tail = [i for i in hits if i >= len(texts) - TAIL]
    if hits:
        return (tail or hits)[:MOST_LEAVES]
    if any(CROSSWORD.search(t) for t in texts[-TAIL:]):
        return [count - k for k in REGULAR if count - k >= 0]
    return []


# ------------------------------------------------------------ laying an edition out

def padded(data, pad=NATION_PAD):
    """(JPEG bytes, width, height) of the leaf `data` with white added to its right (`pad` times as wide)."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    img = Image.open(io.BytesIO(data))
    img.load()
    white = 255 if img.mode == "L" else (255, 255, 255)
    canvas = Image.new(img.mode, (round(img.width * pad), img.height), white)
    canvas.paste(img, (0, 0))
    out = io.BytesIO()
    canvas.save(out, "JPEG", quality=JPEG_QUALITY)
    return out.getvalue(), canvas.width, canvas.height


def leaf_url(meta, item, leaf):
    """BookReaderImages.php's address of leaf `leaf` of `item` (scale 1, the whole leaf)."""
    zipname = item + ("_jp2.zip" if item + "_jp2.zip" in {f["name"] for f in meta["files"]} else "_jp2.tar")
    return f"https://{meta['server']}/BookReader/BookReaderImages.php?" + urllib.parse.urlencode(
        {"zip": f"{meta['dir']}/{zipname}", "file": f"{item}_jp2/{item}_{leaf:04d}.jp2", "id": item, "scale": 1, "rotate": 0})


def leaf_bytes(root, item, leaf, meta):
    """The leaf's JPEG: the first pass's file when it saved one, else archive.org's; None where archive.org has none."""
    saved = Path(root) / item / f"leaf_{leaf:04d}.jpg"
    if saved.exists():
        return saved.read_bytes()
    data = scan_fetch.get(leaf_url(meta, item, leaf))
    return data if data and data.startswith(b"\xff\xd8") else None


def move_dir(tmp, d, sleep=time.sleep):
    """Rename directory `tmp` to `d` (which does not exist), retrying a PermissionError after each of MOVE_WAITS."""
    for wait in (*MOVE_WAITS, None):
        try:
            tmp.rename(d)
            return
        except PermissionError:
            if wait is None:
                raise
        sleep(wait)
        if d.exists():
            return


def edition_dir(day):
    """Where the edition of issue `day` is laid out."""
    return Path(downloads.ARCHIVE_ORG) / EDITION_ITEM.format(day[:4]) / day


def viewer_page(scandata, leaf):
    """The N of archive.org's /page/nN for leaf `leaf` of an item with scandata.xml `scandata`: its viewer counts only the
    leaves in the access formats, and a bound volume leaves its leaf 0 out, so leaf 412 is n411. None for a leaf left out."""
    out = set()
    for page in ElementTree.fromstring(scandata).iter("page"):
        if (page.findtext("addToAccessFormats") or "").strip().lower() == "false":
            out.add(int(page.get("leafNum")))
    return None if leaf in out else leaf - sum(1 for n in out if n < leaf)


def lay_out(day, item, leaves, count, pad=NATION_PAD, scandata=None):
    """Write the edition dir of `day`: the leaves ({leaf: JPEG bytes}) of `item`, padded, in a hidden dir beside the
    editions that is renamed in whole, its pages.json written last and the edition recorded (media_manifest), and kept for
    the gaming PC, whose reader reads only its own disk (page_push.stage; fetch_unit sends it). Returns it."""
    parent = Path(downloads.ARCHIVE_ORG) / EDITION_ITEM.format(day[:4])
    d = parent / day
    work = parent / f".nation-{day}"  # made here so its files get this folder's access entries, which a rename never adds
    shutil.rmtree(work, ignore_errors=True)
    tmp = work / day
    tmp.mkdir(parents=True)
    pages, files = [], {}
    for leaf, data in sorted(leaves.items()):
        jpeg, width, height = padded(data, pad)
        files[f"leaf_{leaf:04d}.jpg"] = jpeg
        pages.append({"leaf": leaf, "width": width, "height": height, "file": item})
    shown = pages[0]["leaf"] if scandata is None else viewer_page(scandata, pages[0]["leaf"])
    url = f"https://archive.org/details/{item}/page/n{shown}/mode/1up"
    files["pages.json"] = json.dumps({"item": parent.name, "edition": day, "date": day, "leaves": count,
                                      "crossword_pages": pages, "source": item, "pad": pad, "url": url}, indent=1).encode()
    for name, body in files.items():
        (tmp / name).write_bytes(body)
    move_dir(tmp, d)
    shutil.rmtree(work, ignore_errors=True)
    media_manifest.record_edition(d)
    page_push.stage(parent.name, day, files, log=log)
    return d


def lay_out_day(root, day, items):
    """Lay out the issue of `day` from the first of `items` whose text names a crossword; a ledger row either way."""
    root = Path(root)
    for item in items:
        base = f"https://archive.org/download/{item}/{item}"
        meta = json.loads(scan_fetch.get(f"https://archive.org/metadata/{item}") or "null")
        if not meta or not meta.get("files"):
            log(f"{item}: no metadata (not public?)")
            continue
        texts = saved_texts(root, item)
        if texts is None:
            texts = hocr_texts(base)
        count = len(texts) if texts else int(meta.get("metadata", {}).get("imagecount") or 0)
        leaves = crossword_leaves(texts, count)
        got = {}
        for leaf in leaves:
            data = leaf_bytes(root, item, leaf, meta)
            if data:
                got[leaf] = data
        if got:
            d = lay_out(day, item, got, count)
            scan_fetch.append_row(str(root), {"item": item, "date": day, "edition": f"{d.parent.name}/{d.name}",
                                              "leaves": sorted(got), "count": count, "by": "text" if texts else "place"})
            log(f"{day}: {len(got)} crossword page(s) of {item}, leaves {sorted(got)}")
            return "fetched"
    scan_fetch.append_row(str(root), {"item": items[0], "date": day, "edition": None, "leaves": []})
    log(f"{day}: no crossword page found in {', '.join(items)}")
    return "fetched"


# ------------------------------------------------------------ the bound volumes

def nation_volumes():
    """{identifier: year} of the bound volumes of collection pub_nation (nation<vol>(jan|jul)newy), the search paged."""
    query = urllib.parse.quote("collection:pub_nation AND identifier:nation*newy*")
    out, page = {}, 1
    while True:
        got = json.loads(scan_fetch.get(f"https://archive.org/advancedsearch.php?q={query}&fl[]=identifier&fl[]=date"
                                        f"&sort[]=identifier+asc&rows={LISTING_ROWS}&page={page}&output=json"))
        docs = got["response"]["docs"]
        out.update({d["identifier"]: int(str(d["date"])[:4]) for d in docs if d.get("identifier") and d.get("date")})
        if len(docs) < LISTING_ROWS:
            return out
        page += 1


def is_puzzle_page(text):
    """Whether a volume leaf's `text` is a crossword page: the clue lists' headings, or enough letter counts (MIN_COUNTS)."""
    return has_lists(text) or len(CLUE_COUNTS.findall(text)) >= MIN_COUNTS


def head_dates(text, years):
    """The ISO dates of `text`'s "Month D, YYYY" strings that are real days of one of `years`."""
    out = set()
    for m in HEAD_DATE.finditer(text):
        try:
            day = datetime.date(int(m.group(3)), MONTHS.index(m.group(1).lower()) + 1, int(m.group(2)))
        except ValueError:
            continue
        if day.year in years:
            out.add(day.isoformat())
    return out


def issue_weekday(texts, years):
    """The weekday most of a volume's printed dates fall on, the weekday of its issues (0 Monday; the weekly came out on a
    Saturday in 1958 and a Monday in 1969, and kept it for a volume)."""
    days = collections.Counter()
    for text in texts:
        days.update(datetime.date.fromisoformat(d).weekday() for d in head_dates(text, years))
    return days.most_common(1)[0][0] if days else None


def issue_span(texts, years, weekday):
    """(first, last) ISO days a volume's issues fall in: the earliest and latest date on `weekday` that two leaves or more
    print (a running head repeats), a week wider either way (the issue whose head prints once). None where none repeats."""
    count = collections.Counter()
    for text in texts:
        count.update(d for d in head_dates(text, years) if datetime.date.fromisoformat(d).weekday() == weekday)
    repeated = sorted(d for d in count if count[d] >= 2)
    if not repeated:
        return None
    week = datetime.timedelta(days=7)
    return ((datetime.date.fromisoformat(repeated[0]) - week).isoformat(), (datetime.date.fromisoformat(repeated[-1]) + week).isoformat())


def window_date(texts, years, weekday=None, span=None):
    """The issue date of the leaves `texts` (an issue's, ending on its puzzle leaf): of the dates the leaves print that fall
    on `weekday` (all of them when None) and within `span` ((first, last) days, any when None), the most printed (a running head repeats on every other page, a date in a letter
    or an advertisement seldom does), the one printed first on a tie (the front page's date comes before the issue's
    references to other days); None with no date at all."""
    count, first = collections.Counter(), {}
    for i, text in enumerate(texts):
        for day in head_dates(text, years):
            if (weekday is None or datetime.date.fromisoformat(day).weekday() == weekday) and (
                    span is None or span[0] <= day <= span[1]):
                count[day] += 1
                first.setdefault(day, i)
    return max(count, key=lambda d: (count[d] >= 2, count[d], -first[d])) if count else None


def volume_issues(texts, year):
    """[(ISO day, leaf)] of a bound volume's puzzle leaves, one a day and the days increasing: each puzzle leaf is dated by
    the leaves of its issue, those since the puzzle leaf before it but no more than an issue's length (the median gap
    between the volume's puzzle leaves: an issue whose page was left out of the binding does not lend its date to the next),
    window_date's, `year` or the next year (a half-year can run into January), on the volume's issue weekday and in its span
    of issue days (issue_span: a June date a letter in a July volume mentions is no issue's). A puzzle leaf
    that prints no such date, or a day not after the one before it, is left out. Of a day's puzzle leaves the one with the
    clue lists' headings, else the last, is the issue's."""
    years = (year, year + 1)
    puzzle = [i for i, t in enumerate(texts) if is_puzzle_page(t)]
    gaps = sorted(b - a for a, b in itertools.pairwise(puzzle))
    span = gaps[len(gaps) // 2] if gaps else len(texts)
    weekday = issue_weekday(texts, years)
    bounds = issue_span(texts, years, weekday) if weekday is not None else None
    by_day = {}
    for n, leaf in enumerate(puzzle):
        low = max(puzzle[n - 1] + 1 if n else 0, leaf + 1 - span)
        day = window_date(texts[low:leaf + 1], years, weekday, bounds)
        if day:
            held = by_day.get(day)
            if held is None or (has_lists(texts[leaf]), leaf) > (has_lists(texts[held]), held):
                by_day[day] = leaf
    out, latest = [], ""
    for day, leaf in sorted(by_day.items()):
        if day > latest:
            out.append((day, leaf))
            latest = day
    return out


def lay_out_volume(root, item, year):
    """Lay out the issues of bound volume `item` of `year` (one unit): each puzzle leaf of volume_issues as its issue's edition, but a
    day with an edition already, or whose per-issue item is not dealt with yet (it is left to that item: `deferred`, laid out
    here once the item holds none), not. One row for the volume, then; a leaf archive.org does not serve is left out."""
    root = Path(root)
    base = f"https://archive.org/download/{item}/{item}"
    meta = json.loads(scan_fetch.get(f"https://archive.org/metadata/{item}") or "null")
    if not meta or not meta.get("files"):
        log(f"{item}: no metadata (not public?)")
        return "failed"
    texts = hocr_texts(base)
    if not texts:
        log(f"{item}: no usable text; nothing laid out")
        scan_fetch.append_row(str(root), {"item": item, "date": None, "volume": True, "issues": 0, "laid": [], "deferred": []})
        return "fetched"
    ids, _ = read_listing(root)
    pending = set(issue_days(ids or [], read_json(root / "index.json") or {})) - dealt_days(root)
    scandata = scan_fetch.get(f"{base}_scandata.xml")
    if not scandata:
        log(f"{item}: no scandata, so no leaf's link is known")
        return "failed"
    found = volume_issues(texts, year)
    laid, deferred = [], []
    for day, leaf in found:
        if edition_dir(day).exists():
            continue
        if day in pending:
            deferred.append(day)
            continue
        data = leaf_bytes(root, item, leaf, meta)
        if not data:
            log(f"{item}: leaf {leaf} of {day} not served")
            continue
        d = lay_out(day, item, {leaf: data}, len(texts), VOLUME_PAD, scandata)
        scan_fetch.append_row(str(root), {"item": item, "date": day, "edition": f"{d.parent.name}/{d.name}", "leaves": [leaf],
                                          "count": len(texts), "by": "volume"})
        laid.append(day)
    scan_fetch.append_row(str(root), {"item": item, "date": None, "volume": True, "issues": len(found), "laid": laid,
                                      "deferred": deferred})
    log(f"{item}: {len(found)} puzzle leaves, {len(laid)} laid out, {len(deferred)} left to per-issue items")
    return "fetched"

