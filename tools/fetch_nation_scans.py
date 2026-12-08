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
reads the editions they lay out behind all its other work (edition_queue.LAST_PAPERS).

A plan() lists, off two small files and no network:
  - {"listing": True}   the collection's issue list, searched again every LISTING_SECONDS (scan_fetch.nation_ids, paged);
  - {"day": D}          an issue (its item, and the "_0" copy of it some dates have) not laid out yet, those whose first
                        pass (`scan_fetch.py nation`) found a crossword page first, then by date.
An issue's crossword leaf is found by its text: the leaf whose words hold the clue lists' ACROSS and DOWN headings (a
page whose text names none: the regular place, the last pages of the issue). A leaf the first pass saved is copied,
not fetched again. Requests are DELAY seconds apart. An issue with no crossword in its text keeps a ledger row only.

Files under downloads.NATION_SCANS:
  index.json    the first pass (`scan_fetch.py nation`): its issues' saved text and leaves are used, not fetched again
  ids.json      the collection's issue list and when it was made
  issues.jsonl  one row an issue day dealt with here (scan_fetch.LEDGER)
"""
import datetime
import fcntl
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

import downloads
import media_manifest
import scan_fetch

#: What fetch_unit reaches besides this module (tests check it).
MODULES = ("downloads", "local_config", "media_manifest", "scan_fetch")
LISTING = "ids.json"
LISTING_SECONDS = 7 * 86400
MIN_FREE_GB = 30
#: The first day of the Nation's weekly cryptic (series.py: 1943), and the last day its printed numbers are known to
#: (fa.NATION_ANCHORS ends with 1949-12-03): the issues between them are the plan's. The bound volumes after 1949 are
#: no per-issue items and are laid out by another step.
FIRST_DAY, LAST_DAY = "1943-01-01", "1949-12-31"
#: The item dir of an edition's year under downloads.ARCHIVE_ORG: fa.NATION.item matches it.
EDITION_ITEM = "NationScans{}"
#: How much wider than the scan the laid-out page is: the Nation's grid is 0.46 of the page's width, and a page 1.8
#: times as wide shows it 0.26, 840px at fa.SCAN_WIDTH, in the middle of grid_shaped's 500-1100.
NATION_PAD = 1.8
#: The crossword's place when a text names no page: leaves from the end of the issue (the regular place, read off
#: the 1944-49 issues whose text names one: 2 from the end 57 times in 123, 3 42, 4 18, 5 5).
REGULAR = (2, 3, 4)
#: The words of the clue lists' headings, and of a page that names a crossword.
ACROSS_DOWN = (re.compile(r"\bACROSS\b"), re.compile(r"\bDOWN\b"))
CROSSWORD = re.compile(r"crossword", re.IGNORECASE)
#: How many of an issue's last leaves a page with the clue lists is looked for in, and most leaves one issue lays out.
TAIL = 8
MOST_LEAVES = 3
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


def dealt_days(root):
    """The days with a ledger row: laid out, or looked at and holding no crossword."""
    return {r.get("date") for r in scan_fetch.ledger_rows(root)}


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
    first = read_json(root / "index.json") or {}
    units = []
    if ids is None or time.time() - at >= LISTING_SECONDS:
        units.append({"rel": "_listing", "listing": True, "reason": "item listing stale"})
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
        if unit.get("listing"):
            ids = scan_fetch.nation_ids()
            if not ids:
                log("the issue listing came back empty; kept the old one")
                return "failed"
            old = read_listing(root)[0] or []
            scan_fetch.write(str(root / LISTING), json.dumps({"at": time.time(), "ids": sorted(set(ids) | set(old))}).encode())
            log(f"{len(ids)} issues listed")
            return "fetched"
        return lay_out_day(root, unit["day"], unit["items"])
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

def padded(data):
    """(JPEG bytes, width, height) of the leaf `data` with white added to its right (NATION_PAD)."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    img = Image.open(io.BytesIO(data))
    img.load()
    white = 255 if img.mode == "L" else (255, 255, 255)
    canvas = Image.new(img.mode, (round(img.width * NATION_PAD), img.height), white)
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


def lay_out(day, item, leaves, count):
    """Write the edition dir of `day`: the leaves ({leaf: JPEG bytes}) of `item`, padded, in a hidden dir beside the year
    dirs that is renamed in whole, its pages.json written last and the edition recorded (media_manifest). Returns it."""
    parent = Path(downloads.ARCHIVE_ORG) / EDITION_ITEM.format(day[:4])
    d = parent / day
    work = Path(downloads.ARCHIVE_ORG) / f".nation-{day}"
    shutil.rmtree(work, ignore_errors=True)
    tmp = work / day
    tmp.mkdir(parents=True)
    pages = []
    for leaf, data in sorted(leaves.items()):
        jpeg, width, height = padded(data)
        (tmp / f"leaf_{leaf:04d}.jpg").write_bytes(jpeg)
        pages.append({"leaf": leaf, "width": width, "height": height, "file": item})
    url = f"https://archive.org/details/{item}/page/n{pages[0]['leaf']}/mode/1up"
    (tmp / "pages.json").write_text(json.dumps({"item": parent.name, "edition": day, "date": day, "leaves": count,
                                                "crossword_pages": pages, "source": item, "url": url}, indent=1))
    parent.mkdir(parents=True, exist_ok=True)
    move_dir(tmp, d)
    shutil.rmtree(work, ignore_errors=True)
    media_manifest.record_edition(d)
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
