#!/usr/bin/env python3
"""Fetch Canberra Times crossword articles (OCR text + grid image) from Trove.

Usage:
  python3 tools/fetch_trove.py search 1975                  # list one year's hits
  python3 tools/fetch_trove.py search 1988 --query '"english cryptic"'
  python3 tools/fetch_trove.py fetch 102010719 [ID ...]     # OCR + grid for articles
  python3 tools/fetch_trove.py fetch --year 1975 [--limit N]  # every hit in a listing
  python3 tools/fetch_trove.py fetch [--seconds N]          # every hit in every cached listing
  python3 tools/fetch_trove.py zones [ID ...] [--limit N]    # clue columns (below)
  python3 tools/fetch_trove.py solutions [ID ... | --want TSV [--year Y]] [--limit N]  # solution grids, full scale
  --out DIR     where everything lands (default downloads.TROVE)
  --delay S     minimum seconds between requests (default 1.0)
  --title N     Trove newspaper title id (default 11, The Canberra Times)
  --grid-width PX  fetch the grid from the smallest pyramid level that is at
                least this wide (default 600, ~40px a cell on a 15x15)
  --seconds N   fetch/zones start no article after N seconds; the ones not
                started are counted "left for the next run" (tools/ocr_full_pass.sh
                runs both this way, so the corpus queue fetches in bounded slices)

The standing pass fetches through tools/edition_queue.py instead, one
unit an article or an article's zones (plan(), fetch_unit()), several at
once: every request any process sends waits until --delay has passed since
the last one started (pace(), <out>/pace under a lock), so Trove still sees
at most one request a second.

Layout under --out:
  refused.json            written when Trove's bot check is met: fetching is parked (below)
  index/<year>.jsonl      one search hit per line (id, date, page, title, snippet,
                          query), the union of every query run for that year
  <id>/meta.json          date, page id, article zones (page pixel boxes), grid box
  <id>/ocr.txt            Trove's OCR text, one printed line per line
  <id>/grid.jpg           the grid zone cut from the page scan (see --grid-width)

`zones` caches the page scan's text zones (every zone but the grid) in
downloads.TROVE_CLUES/<id>/zone<N>.png, which tools/file_trove_puzzles.py
reads with tools/ocr_clues.py's readers and the VLM.
`solutions` caches, for each article that prints "Yesterday's solution" as a grid of its own,
that grid at the top pyramid level (~40+ px a cell) as SOLUTIONS_DIR (trove-solutions)/<id>/zone<N>_full.png
(N its place in meta.json's zones), fetching the article first when it is not cached; --limit
counts grids made. An article with none is marked <id>/solution_grid.none. The nightly unit of a
new article does the same. Trust only <id>/solution_full.json (its "images" are paths relative to <id>/, possibly
into a sibling article of the date): other zone*_full.png files are rejected crops. These are not clue zones: media_manifest.zone_number tells them apart.
`zones`: given ids it fetches those; given none it fetches the articles whose filing
ledger row (<out>/filed.jsonl) is pending and that have no zones yet, oldest
first. Filers only read caches, so this is how a pending article gets its
clue columns; the next filing run then reads them.

PARKED: Trove refuses this script. A page may answer "Making sure you're not a
bot" (Anubis); that is a refusal and it is obeyed. The check is not computed or
answered, the request is not retried, no other backend, header or identity is
tried, and no cookie is loaded or saved (the jar.txt an earlier version left is
not read). The first such page writes <out>/refused.json with the reason; while
it stands no request is sent, the queue plans no fetch unit, and a command
counts what it left and ends quietly. Articles already cached are still read
and filed. Delete refused.json only once Trove permits the script again.

No account and no API key. Two anonymous mechanisms, both plain HTTP:

- Search. The SPA calls /api/search/137 with an `apikey` header it derives as
  md5("Wonder" + <x-ctx cookie>) with leading zeros stripped
  (installApikeyInterceptor in /static/js/app.*.js). x-ctx is set by any SPA
  page. Results page with startPos; at most 5000 per query.
- Articles. /newspaper/article/<id> is server-rendered: data-page-id and one
  div.zone per text block with page-pixel x/y/w/h. /newspaper/rendition/
  nla.news-article<id>.txt is the OCR. /newspaper/image/info/<page> gives the
  tile pyramid; tile (col,row) of level L is /imageservice/nla.news-page<page>/
  tile<L>-<col>-<row>, 256px, where page pixel p sits at p*scale + offset.
"""
import argparse
import datetime
import glob
import hashlib
import html
import http.client
import http.cookiejar
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import downloads
import http_fetch
import json_merge

#: The tools modules a queue unit's fetch_unit may load, loaded as the unit
#: starts (under the queue's code lock, edition_queue.snapshot).
#: test_edition_queue.py checks this is what code_reach finds it reaching.
MODULES = ("desktop_busy", "desktop_hosts", "downloads", "footprint", "http_fetch", "json_merge", "local_config",
           "media_manifest", "ocr_clues", "saved_scans", "scan_queue", "trove_grid", "trove_pairs", "trove_solution_ocr")


def atomic(path, mode="w"):
    """Open `path` for writing whole or not at all: a kill mid-write leaves
    the old file (or none), never a cut-off one that exists and so is skipped
    as fetched forever (meta.json, a zone's PNG) or read as an index."""
    return json_merge.atomic(path, mode, sync=False)

BASE = "https://trove.nla.gov.au"
# The UA, timeout and default gap are Trove's row in tools/http_fetch.py HOSTS.
POLICY = http_fetch.policy_for(BASE)
UA = POLICY.ua
TILE = 256
#: Trove's bot check, by its script block or its title.
CHALLENGE_RE = re.compile(r'''id="anubis_challenge"|<title>\s*Making sure you(?:'|’|&#39;|&#x27;)re not a bot''')
#: The one record that the check was met (<out>/refused.json): while it stands nothing is sent.
REFUSED_JSON = "refused.json"
WHY = ("Trove answers this script with its \"Making sure you're not a bot\" page. It refused the script on "
       "2026-12-30, so the page is not answered by script and fetching is parked; cached articles are still read.")


def refusal(out=str(downloads.TROVE)):
    """Why fetching into cache `out` is parked (its refused.json), None when it is not."""
    path = os.path.join(out, REFUSED_JSON)
    if not os.path.exists(path):
        return None
    try:
        with open(path) as f:
            return json.load(f)["why"]
    except (OSError, ValueError, KeyError, TypeError):
        return WHY


class Refused(RuntimeError):
    """Trove's bot check, met now or recorded: no further request is sent."""


class Transient(RuntimeError):
    """A timeout, reset or 5xx that outlasted its retries: skip the article."""


class ArticleError(RuntimeError):
    """This one article cannot be fetched; the next may be fine."""


RETRIES, BACKOFF = 4, 5.0   # tries per request; sleep BACKOFF * 3**n between
#: No article holds the queue: a request that fails once the article has had
#: this long is not retried, and the article is left for the next run.
ITEM_SECONDS = 300
#: This many articles failing back to back means Trove itself is down: the
#: run stops (exit 4) instead of failing through the rest.
FAILURES_IN_A_ROW = 10


class Trove:
    def __init__(self, out, delay, min_width):
        self.out, self.delay, self.last, self.min_width = out, delay, 0.0, min_width
        os.makedirs(out, exist_ok=True)
        # In memory only: the saved jar.txt holds a pass this script no longer uses.
        self.jar = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar))
        self.op.addheaders = [("User-Agent", UA), ("Referer", BASE + "/")]
        self.requests, self.seconds = 0, 0.0
        #: time.time() after which a failed request is not retried.
        self.deadline = float("inf")

    def _open(self, url, headers):
        self.pace()
        self.check_refused()  # another unit may have met the check while this one waited
        t = time.time()
        try:
            r = self.op.open(urllib.request.Request(url, headers=headers), timeout=POLICY.timeout)
            body, status = r.read(), r.status
        except urllib.error.HTTPError as e:
            body, status = e.read(), e.code
        self.last = time.time()
        self.requests += 1
        self.seconds += self.last - t
        return status, body

    def pace(self):
        """Wait until `delay` seconds have passed since the last request any
        process sending to Trove from this cache started (<out>/pace, its
        time under a lock), and mark this one started: the fetch units run
        at once but ask Trove at most one request a `delay` between them."""
        import fcntl
        with open(os.path.join(self.out, "pace"), "a+") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.seek(0)
            try:
                last = float(f.read().strip() or 0)
            except ValueError:
                last = 0.0
            wait = max(last, self.last) + self.delay - time.time()
            if wait > 0:
                time.sleep(min(wait, self.delay))
            f.seek(0)
            f.truncate()
            f.write(f"{time.time():.3f}")
            f.flush()

    def check_refused(self):
        why = refusal(self.out)
        if why:
            raise Refused(why)

    def refuse(self, url):
        """Record that `url` answered with the bot check, and raise Refused."""
        if refusal(self.out) is None:
            with atomic(os.path.join(self.out, REFUSED_JSON)) as f:
                json.dump({"why": WHY, "url": url, "seen": datetime.datetime.now(datetime.timezone.utc).isoformat(
                    timespec="seconds")}, f)
        raise Refused(WHY)

    def _open_retry(self, url, headers):
        """_open, retried with backoff on timeouts, resets and HTTP 5xx. The bot
        check, whatever its status, is Refused at once."""
        err, tries = "", 0
        for n in range(RETRIES):
            if n:
                pause = BACKOFF * 3 ** (n - 1)
                if time.time() + pause > self.deadline:
                    break
                time.sleep(pause)
            tries += 1
            self.check_refused()
            try:
                status, body = self._open(url, headers)
            except (urllib.error.URLError, OSError, http.client.HTTPException) as e:
                err = f"{type(e).__name__}: {e}"
                continue
            if CHALLENGE_RE.search(body[:20000].decode("utf-8", "replace")):
                self.refuse(url)
            if status < 500:
                return status, body
            err = f"HTTP {status}: {body[:100]!r}"
            # app_affinity pins every request to one backend; a backend that
            # 503s keeps 503ing, so the retry asks for another one.
            for c in [c for c in self.jar if c.name == "app_affinity"]:
                self.jar.clear(c.domain, c.path, c.name)
        raise Transient(f"{err} for {url} after {tries} tries")

    def get(self, url, headers=None, ok=(200,)):
        if url.startswith("/"):
            url = BASE + url
        status, body = self._open_retry(url, headers or {})
        if status not in ok:
            raise RuntimeError(f"HTTP {status} for {url}: {body[:200]!r}")
        return status, body

    def apikey(self, renew=False):
        """The search apikey. `renew` drops the x-ctx cookie held and takes a new
        one: Trove stops honouring an old x-ctx, so a jar kept for weeks answers
        every search 401 "Unauthorized" while pages and tiles still load."""
        for c in [c for c in self.jar if c.name == "x-ctx"] if renew else []:
            self.jar.clear(c.domain, c.path, c.name)
        ctx = next((c.value for c in self.jar if c.name == "x-ctx"), None)
        if ctx is None:
            self.get("/search/category/newspapers")
            ctx = next((c.value for c in self.jar if c.name == "x-ctx"), "")
        return hashlib.md5(f"Wonder{ctx}".encode()).hexdigest().lstrip("0")

    def search(self, query, title, year):
        hdr = {"apikey": self.apikey(), "Accept": "application/json"}
        renewed = False
        limits = json.dumps({"title": [str(title)], "decade": [str(year)[:3]],
                             "year": [str(year)]})
        hits, start, total = [], 0, None
        while total is None or start < min(total, 5000):
            q = urllib.parse.urlencode({"terms": f"( {query} )", "limits": limits,
                                        "pageSize": 100, "startPos": start})
            status, body = self.get(f"/api/search/137?{q}", hdr, ok=(200, 401))
            if status == 401 and not renewed:
                renewed = True
                hdr["apikey"] = self.apikey(renew=True)
                continue
            if status == 401:
                raise RuntimeError(f"HTTP 401 for the search even with a new x-ctx: {body[:200]!r}")
            j = json.loads(body)
            total = j["totalRecords"]
            works = j.get("works") or []
            if not works:
                break
            for w in works:
                hits.append({"id": w["id"], "date": w.get("date"), "page": w.get("page"),
                             "title": w.get("title"),
                             "snippet": re.sub(r"<[^>]+>", "", " ".join(w.get("snippets") or []))})
            start += len(works)
        return total, hits

    def fetch_article(self, aid):
        d = os.path.join(self.out, str(aid))
        os.makedirs(d, exist_ok=True)
        _, page = self.get(f"/newspaper/article/{aid}")
        text = page.decode("utf-8", "replace")
        zones = [{"page": int(p), "x": int(x), "y": int(y), "w": int(w), "h": int(h)} for p, x, y, w, h in
                 re.findall(r'class="zone onPage[^"]*" data-page-id="(\d+)" data-x="(\d+)" '
                            r'data-y="(\d+)" data-w="(\d+)" data-h="(\d+)"', text)]
        if not zones:
            raise ArticleError(f"article {aid}: no zones in the article page")
        t = re.search(r"<title>(.*?)</title>", text, re.DOTALL)
        meta = {"id": str(aid), "title": html.unescape(t.group(1).strip()) if t else "",
                "page_id": zones[0]["page"], "zones": zones}
        _, ocr = self.get(f"/newspaper/rendition/nla.news-article{aid}.txt")
        paras = [html.unescape(re.sub(r"<[^>]+>", "", p)).strip()
                 for p in re.findall(r"<p>(.*?)</p>", ocr.decode("utf-8", "replace"), re.DOTALL)]
        with atomic(os.path.join(d, "ocr.txt")) as f:
            f.write("\n".join(p for p in paras if p) + "\n")
        grid, img, level = grid_zone(zones, lambda z: self.crop(z["page"], z))
        meta["grid"] = grid
        if grid:
            with atomic(os.path.join(d, "grid.jpg"), "wb") as f:
                img.save(f, format="JPEG", quality=92)
            meta["grid_level"], meta["grid_px"] = level, list(img.size)
        with atomic(os.path.join(d, "meta.json")) as f:
            json.dump(meta, f, indent=1)
        import media_manifest
        media_manifest.record(media_manifest.TROVE_INPUTS, d, article=str(aid), files=media_manifest.trove_files(d))
        media_manifest.record(media_manifest.TROVE_TITLES, d, article=str(aid), title=meta["title"])
        return meta

    def crop(self, page_id, box, pad=10, min_width=None, margin=None):
        from PIL import Image
        min_width = self.min_width if min_width is None else min_width
        _, body = self.get(f"/newspaper/image/info/{page_id}")
        info = ET.fromstring(body)
        levels = info.find("levels")
        if margin is not None:
            # a margin of `margin` of the zone's longer side on every side, clamped to the page
            pad = round(margin * max(box["w"], box["h"]))
            box = {"x": max(0, box["x"] - pad), "y": max(0, box["y"] - pad)} | {
                "w": min(int(info.findtext("width")), box["x"] + box["w"] + pad) - max(0, box["x"] - pad),
                "h": min(int(info.findtext("height")), box["y"] + box["h"] + pad) - max(0, box["y"] - pad)}
            pad = 0
        # The smallest level that still renders the box at least min_width px
        # wide; tiles are most of the requests, so this sets the pace.
        levels = sorted(levels, key=lambda e: float(e.findtext("scale")))
        lv = next((e for e in levels if box["w"] * float(e.findtext("scale")) >= min_width),
                  levels[-1])
        level, scale = int(lv.get("id")), float(lv.findtext("scale"))
        xo, yo = int(lv.findtext("xoffset")), int(lv.findtext("yoffset"))
        x1, y1 = (box["x"] - pad) * scale + xo, (box["y"] - pad) * scale + yo
        x2 = (box["x"] + box["w"] + pad) * scale + xo
        y2 = (box["y"] + box["h"] + pad) * scale + yo
        c1, r1, c2, r2 = int(x1) // TILE, int(y1) // TILE, int(x2) // TILE, int(y2) // TILE
        canvas = Image.new("L", ((c2 - c1 + 1) * TILE, (r2 - r1 + 1) * TILE), 255)
        for c in range(c1, c2 + 1):
            for r in range(r1, r2 + 1):
                _, tile = self.get(f"/imageservice/nla.news-page{page_id}/tile{level}-{c}-{r}")
                if tile:
                    canvas.paste(Image.open(io.BytesIO(tile)).convert("L"),
                                 ((c - c1) * TILE, (r - r1) * TILE))
        ox, oy = c1 * TILE, r1 * TILE
        return canvas.crop((int(x1) - ox, int(y1) - oy, int(x2) - ox, int(y2) - oy)), level


def grid_zone(zones, crop):
    """(zone, image, level) of the crossword grid: the largest roughly square zone at least 300px wide whose
    picture, `crop(zone)` -> (image, level), is a grid (is_grid). Shape alone took a column of clues for one
    (1 June 1985: Across 1-15, 465x469), which then was left out of the clue zones. (None, None, None) when
    no zone qualifies: every zone is then a clue zone."""
    sq = [z for z in zones if z["w"] >= 300 and 0.75 <= z["w"] / z["h"] <= 1.33]
    for z in sorted(sq, key=lambda z: z["w"] * z["h"], reverse=True):
        img, level = crop(z)
        if is_grid(img):
            return z, img, level
    return None, None, None


def is_grid(img):
    """Whether `img` shows a crossword grid, empty or filled: ruled lines both ways, or solid black squares.
    Measured on 2,013 saved crops: clue text has at most 1 rule and under 3% solid ink; grids have 5 rules
    or more, and those without a drawn frame (2 or 3) have 15% solid ink or more."""
    from PIL import Image, ImageFilter
    g = img.convert("L")
    g = g.resize((300, max(30, round(300 * g.height / g.width))), Image.BOX)

    def rules(im):
        """Long upright rules in the middle one of three bands (a band, so a tilted rule still counts)."""
        found = []
        for k in range(3):
            band = im.crop((0, k * im.height // 3, im.width, (k + 1) * im.height // 3)).point(lambda p: 255 if p < 160 else 0)
            col = band.resize((im.width, 1), Image.BOX).tobytes()
            found.append(sum(c >= 153 and (i == 0 or col[i - 1] < 153) for i, c in enumerate(col)))
        return sorted(found)[1]

    if min(rules(g), rules(g.transpose(Image.TRANSPOSE))) >= 5:
        return True
    solid = g.point(lambda p: 255 if p < 128 else 0).filter(ImageFilter.MinFilter(9)).filter(ImageFilter.MaxFilter(9))
    return solid.histogram()[255] >= 0.15 * g.width * g.height


#: Smallest zone width in pixels: Trove's level 6, half the top resolution,
#: which RapidOCR reads as well as the top one.
ZONE_WIDTH = 220
ZONES_DIR = str(downloads.TROVE_CLUES)
#: Where `solutions` writes <id>/solution_full.json and its grid PNGs (not the clue zones' dir).
SOLUTIONS_DIR = str(downloads.TROVE.parent / "trove-solutions")


def zone_images(zones, aid):
    import media_manifest
    return [p for p in glob.glob(os.path.join(zones, str(aid), "zone*.png"))
            if media_manifest.zone_number(os.path.basename(p)) is not None]


def fetch_zones(tv, out, zones, aid):
    """Cache article `aid`'s text zones (every zone but the grid) under `zones`;
    the ones it already holds are kept, only the missing ones are fetched."""
    with open(os.path.join(out, str(aid), "meta.json")) as f:
        meta = json.load(f)
    d = os.path.join(zones, str(aid))
    os.makedirs(d, exist_ok=True)
    for i, z in enumerate(meta["zones"]):
        p = os.path.join(d, f"zone{i}.png")
        if z != meta.get("grid") and not os.path.exists(p):
            img, _ = tv.crop(z["page"], z, pad=4)
            with atomic(p, "wb") as f:
                img.save(f, format="PNG")
    import media_manifest
    media_manifest.record(media_manifest.TROVE_INPUTS, d, article=str(aid), zones=media_manifest.trove_zone_names(d))
    media_manifest.record(media_manifest.TROVE_ZONES, d, article=str(aid), readings=bool(zone_images(zones, aid)),
                           complete=zones_complete(out, zones, aid))


#: What marks an article that prints the day before's solution as a grid of its own.
YESTERDAY_RE = re.compile(
    r"yesterday\W{0,3}s?\s+(?:\w+\s+){0,2}(?:solution|cryptic|quick|crossword)|solution\s+to\s+yesterday",
    re.IGNORECASE)
#: Pyramid level for a solution grid: the top one (~40px a cell and more), whatever the zone's width.
FULL_WIDTH = 10 ** 9
#: Written beside the zones when an article has no solution zone to fetch, so a rerun skips it.
NO_SOLUTION = "solution_grid.none"
#: Written beside the zones when one is cached: {"version", "fetched" (UTC), "images": [names], "sizes", "level",
#: "margin"}. A json of an older SOLUTION_VERSION is not trusted: the grid is fetched again (v1 crops cut the
#: grid's frame off; v2 keeps SOLUTION_MARGIN of the zone's longer side on every side, clamped to the page).
SOLUTION_JSON = "solution_full.json"
SOLUTION_VERSION = 2
SOLUTION_MARGIN = 0.05


def solution_zones(meta, ocr):
    """[(index in meta["zones"], zone)] that may be the solution grid article `meta` prints, smallest first (the
    solution is a thumbnail beside the puzzle): every zone at least 300px wide and not much taller than wide
    (a grid with its caption under it is up to ~1.8 tall; clue columns are 3) other than the puzzle's own grid
    (meta["grid"], the largest square one). A "Solution" article (1968-81) is the grid alone, so its own grid
    zone counts too. filled_lattice() judges each; the OCR's "Yesterday's" is no longer asked for (the scan's
    text is often cut or misread: 1985)."""
    grid = meta.get("grid")
    solution_only = not YESTERDAY_RE.search(ocr) and "solution" in (meta.get("title") or "").lower()
    boxes = [(i, z) for i, z in enumerate(meta["zones"])
             if (z != grid or solution_only) and z["w"] >= 300 and 0.55 <= z["w"] / z["h"] <= 1.33]
    return sorted(boxes, key=lambda iz: iz[1]["w"] * iz[1]["h"])


def looks_like_grid(img, cells=None):
    """Whether grey image `img` holds a filled solution grid: filled_lattice() in the image or, for one with a
    caption or a neighbour under the grid, in a square window of it (the lattice fit takes the image's largest
    patch of ink, which then spans the caption). With `cells` (the puzzle's side, 13 or 15) a grid that is
    surely of the other size is refused: the Quick's 13x13 solution printed beside a 15x15 cryptic."""
    if cells and wrong_size(img, cells):
        return False
    if filled_lattice(img):
        return True
    # A caption or a neighbouring column joins the grid's ink: look at square windows, with and without
    # the image's sides trimmed (the page's column rules and the next column's text lie there).
    for trim in (0,):
        w0, h = img.size
        t = round(w0 * trim)
        w = w0 - 2 * t
        if h > 1.15 * w:
            step = max(10, (h - w) // 6)
            if any(filled_lattice(img.crop((t, y, t + w, y + w))) for y in range(0, max(1, h - w + 1), step)):
                return True
    return False


#: How much more the rules of the other cell count must stand out than the puzzle's own before an image is
#: refused as of the wrong size. Measured on 276 saved grids that read back at 93%+ of a held puzzle's blocks:
#: the wrong count stood out by up to 0.041 over the right one (never more); 0.05 refused none of them and
#: 152 of the 842 saved pairs (121 of them a 13x13 against a 15x15 puzzle). An estimate nearer than this is
#: unsure, and the image is kept.
SIZE_MARGIN = 0.05


def rule_contrast(gray, n):
    """How much more ink lies on the n+1 rules of an n x n lattice fitted to grey array `gray` than midway
    between them (the image's rules sit on the lattice only at the grid's own cell count); None when no
    lattice fits."""
    import numpy
    import trove_grid
    import trove_solution_ocr as so
    try:
        x0, y0, px, py = so.lattice(gray, n)
    except (ValueError, IndexError):
        return None
    ink = gray < trove_grid.otsu(gray)

    def contrast(axis, o, p):
        prof = ink.mean(axis)
        on = [prof[max(0, i - 1):i + 2].max() for i in (int(round(o + k * p)) for k in range(n + 1)) if 0 <= i < len(prof)]
        off = [prof[j] for j in (int(round(o + (k + .5) * p)) for k in range(n + 1)) if 0 <= j < len(prof)]
        return numpy.mean(on) - numpy.mean(off) if on and off else None
    cx, cy = contrast(0, x0, px), contrast(1, y0, py)
    return None if cx is None or cy is None else float((cx + cy) / 2)


def wrong_size(img, cells):
    """Whether grey image `img` is surely a grid of the other GRID_CELLS count than `cells`: the other count's
    rules fit it better by SIZE_MARGIN (an image whose fits are not both found is kept)."""
    import numpy
    gray = numpy.asarray(img.convert("L"))
    own, other = rule_contrast(gray, cells), None
    for n in GRID_CELLS:
        if n != cells:
            other = rule_contrast(gray, n)
    return own is not None and other is not None and other - own > SIZE_MARGIN


#: A solution grid is 13 or 15 cells square.
GRID_CELLS = (13, 15)


def filled_lattice(img):
    """Whether `img` holds a roughly square lattice of GRID_CELLS cells with black squares and letter
    ink in most of its white cells (the reader's own lattice fit and paper measure, trove_solution_ocr:
    clue text fits no square lattice, an empty puzzle grid has no ink in its cells; measured on 40 saved
    crops: lattice pitches within 0.85-1.18, blocks 10%+ of the cells, 80%+ of the lights inked)."""
    import numpy
    import trove_solution_ocr as so
    gray = numpy.asarray(img.convert("L"))
    fits = []
    for n in GRID_CELLS:
        try:
            lat = so.lattice(gray, n)
            paper = so.cell_paper(gray, lat, n)
        except (ValueError, IndexError):
            continue
        if None in paper.values():
            continue
        v = numpy.array(list(paper.values()))
        lit = v[v >= so.BLOCK_PAPER]
        if not len(lit) or len(lit) == len(v) or len(lit) >= len(v) * 0.97:
            continue
        blocks = v[v < so.BLOCK_PAPER]
        fits.append((float(lit.min() - blocks.max()), lat[2] / lat[3], float((lit < 0.95).mean())))
    # The cell count whose blocks and lights are cleanest apart is the grid's (an empty 13x13 read as 15x15
    # straddles its rules and looks inked); that fit must be square and its lights inked.
    if not fits:
        return False
    _, sq, inked = max(fits)
    return 0.85 <= sq <= 1.18 and inked >= 0.8


def solution_images(zones, aid):
    """The full-scale solution grids cached for `aid` (those fetch_solution accepted: it records them
    in solution_full.json, so a rejected crop left on the disk does not count)."""
    try:
        with open(os.path.join(zones, str(aid), SOLUTION_JSON)) as f:
            j = json.load(f)
        return [os.path.join(zones, str(aid), n) for n in j["images"]] if j.get("version") == SOLUTION_VERSION else []
    except (OSError, ValueError, KeyError):
        return []


def fetch_solution(tv, out, zones, aid, cells=None, own=None):
    """Cache article `aid`'s printed solution grid at full scale as <zones>/<aid>/zone<N>_full.png
    (fetching the article first when it is not cached). Returns a line for the log, None when the
    article is already done; one with no such zone is marked (NO_SOLUTION) and not asked again.
    `cells` is the puzzle's side (looks_like_grid refuses a grid surely of the other size) and `own` its
    series (trove_pairs.series_key; the article's own when not given): the solution may sit in another
    crossword article of the page's date, but only one of that series."""
    d = os.path.join(zones, str(aid))
    if solution_images(zones, aid) or none_marked(d):
        return None
    got = grid_from(tv, out, zones, aid, cells)
    tried = got[3]
    for sib in () if got[0] else siblings(out, aid, own)[:4]:
        got = grid_from(tv, out, zones, sib, cells)
        tried += got[3]
        if got[0]:
            got = (os.path.join("..", sib, got[0]),) + got[1:3] + (tried,)
            break
    os.makedirs(d, exist_ok=True)
    if not got[0]:
        with atomic(os.path.join(d, NO_SOLUTION)) as f:
            f.write(f"{NONE_VERSION}: no solution grid, {tried} zone(s) tried\n")
        return f"{aid}: no solution zone ({tried} tried)"
    with atomic(os.path.join(d, SOLUTION_JSON)) as f:
        json.dump({"version": SOLUTION_VERSION, "fetched": datetime.datetime.now(datetime.timezone.utc).isoformat(
            timespec="seconds"), "images": [got[0]], "sizes": [got[1]], "level": got[2], "margin": SOLUTION_MARGIN}, f)
    return f"{aid}: {got[0]} {got[1][0]}x{got[1][1]} (level {got[2]})"


#: A marker written by an older rule (NONE_VERSION differs) is asked again and rewritten.
NONE_VERSION = "v4"


def none_marked(d):
    try:
        with open(os.path.join(d, NO_SOLUTION)) as f:
            return f.read().startswith(NONE_VERSION)
    except OSError:
        return False


def grid_from(tv, out, zones, aid, cells=None):
    """(image name, size, level, zones tried) of the solution grid article `aid` prints, saved under
    <zones>/<aid>/ (the article fetched first when not cached); name None when it prints none. An image
    already there that differs is moved aside (<name>.replaced-<n>), never overwritten."""
    if not os.path.exists(os.path.join(out, str(aid), "meta.json")):
        tv.fetch_article(aid)
    with open(os.path.join(out, str(aid), "meta.json")) as f:
        meta = json.load(f)
    with open(os.path.join(out, str(aid), "ocr.txt")) as f:
        ocr = f.read()
    tried = 0
    for i, z in solution_zones(meta, ocr):
        img, level = tv.crop(z["page"], z, min_width=FULL_WIDTH, margin=SOLUTION_MARGIN)
        tried += 1
        if looks_like_grid(img, cells):
            name = f"zone{i}_full.png"
            os.makedirs(os.path.join(zones, str(aid)), exist_ok=True)
            keep_old(os.path.join(zones, str(aid), name), img)
            with atomic(os.path.join(zones, str(aid), name), "wb") as f:
                img.save(f, format="PNG")
            # the smallest ruled zone is the solution, a larger one the page's own puzzle
            return name, list(img.size), level, tried
    return None, None, None, tried


def keep_old(path, img):
    """Move the file at `path` aside as <path>.replaced-<n> when it holds a different image than `img` (the new
    one is about to be saved under its name); the old image is kept, never deleted."""
    import io
    from PIL import Image
    if not os.path.exists(path):
        return
    try:
        with Image.open(path) as old:
            if old.size == img.size and old.convert("L").tobytes() == img.convert("L").tobytes():
                return
    except OSError:
        pass
    n = 1
    while os.path.exists(f"{path}.replaced-{n}"):
        n += 1
    os.rename(path, f"{path}.replaced-{n}")


_INDEX = {}


def index_by_date(out, year):
    """{date: [(id, title, snippet)]} of the Canberra index's hits of `year`."""
    if year not in _INDEX:
        by = {}
        try:
            text = downloads.read_text(os.path.join(out, "index", f"{year}.jsonl"))
            for h in map(json.loads, filter(None, text.split("\n"))):
                try:
                    day = datetime.datetime.strptime(h["date"], "%A %d %B %Y").date()
                except (KeyError, TypeError, ValueError):
                    continue
                by.setdefault(day, []).append((str(h["id"]), h.get("title") or "", h.get("snippet") or ""))
        except OSError:
            pass
        _INDEX[year] = by
    return _INDEX[year]


CROSSWORDISH = re.compile(r"crossword|cryptic|quick|solution", re.IGNORECASE)


def day_hits(out, day, titles=False):
    """The ids (with `titles`, (id, title)) of the index's crossword-looking articles of `day` (a date)."""
    return [(a, t) if titles else a for a, t, s in index_by_date(out, day.year).get(day, ())
            if CROSSWORDISH.search(t) and not re.search(r"quiz", t, re.IGNORECASE)]


def meta_title(out, aid):
    """Article `aid`'s meta.json title ("07 Jan 1985 - ..."), "" when it is not cached."""
    try:
        with open(os.path.join(out, str(aid), "meta.json")) as f:
            return json.load(f).get("title") or ""
    except (OSError, ValueError):
        return ""


def siblings(out, aid, own=None):
    """The other crossword articles of article `aid`'s date of series `own` (trove_pairs.same_series; the
    article's own series when not given), off the index and its meta.json title ("07 Jan 1985 - ..."). The
    Quick's grid or the other cryptic's is never the solution of this one's puzzle."""
    import trove_pairs
    title = meta_title(out, aid)
    try:
        day = datetime.datetime.strptime(title[:11], "%d %b %Y").date()
    except ValueError:
        return []
    if own is None:
        own = trove_pairs.series_key(title[12:])
        own = None if own == "solution" else own
    return [a for a, t in day_hits(out, day, titles=True)
            if a != str(aid) and trove_pairs.same_series(own, trove_pairs.series_key(t))]


def puzzle_cells(pid):
    """The side (13 or 15) of puzzle `pid`'s grid when it is held and square, else None."""
    import puzzle_paths
    try:
        path = puzzle_paths.find(pid)
        with open(path) as f:
            dims = json.load(f)["dimensions"]
    except (SystemExit, OSError, TypeError, KeyError, ValueError):
        return None
    return dims["cols"] if dims["cols"] == dims["rows"] and dims["cols"] in GRID_CELLS else None


def pair_rows(solutions):
    """[(puzzle id, article id, lag in days)] of <solutions>/pairs.tsv, the last line of a puzzle standing."""
    rows = {}
    try:
        with open(os.path.join(solutions, PAIRS), encoding="utf-8") as f:
            for line in f:
                c = line.rstrip("\n").split("\t")
                if len(c) >= 2:
                    rows[c[0]] = (c[0], c[1], int(c[3][3:]) if len(c) > 3 and re.fullmatch(r"lag\d+", c[3]) else 1)
    except OSError:
        pass
    return list(rows.values())


def rejudge(solutions, out=None):
    """The ids in `solutions` whose saved grid the rules now refuse, each with its solution_full.json
    withdrawn (images []; the PNGs are kept) so fetch_solution looks at the page's other zones again.
    Refused: a grid surely of the other size than a puzzle paired with the article (looks_like_grid's
    `cells`), a grid taken from another article of the date (a sibling) whose series is not the article's
    (`out`, the Trove articles, gives the titles), and any that looks_like_grid refuses outright."""
    import trove_pairs
    from PIL import Image
    paired_cells = {}
    for pid, aid, _ in pair_rows(solutions):
        n = puzzle_cells(pid)
        if n:
            paired_cells.setdefault(aid, set()).add(n)
    bad = []
    for aid in sorted(os.listdir(solutions)):
        images = solution_images(solutions, aid)
        if not images:
            continue
        sides = paired_cells.get(aid, set())
        cells = next(iter(sides)) if len(sides) == 1 else None
        refused = not all(looks_like_grid(Image.open(p), cells) for p in images)
        if out and not refused:
            own = trove_pairs.series_key(meta_title(out, aid)[12:])
            for p in images:
                host = os.path.basename(os.path.dirname(os.path.normpath(p)))
                if host != aid:
                    refused |= not trove_pairs.same_series(None if own == "solution" else own,
                                                           trove_pairs.series_key(meta_title(out, host)[12:]))
        if refused:
            with atomic(os.path.join(solutions, aid, SOLUTION_JSON)) as f:
                json.dump({"images": [], "note": "withdrawn: " + " ".join(os.path.basename(p) for p in images)}, f)
            bad.append(aid)
    print(f"{len(bad)} saved grid(s) refused by the rules now: {' '.join(bad)}", flush=True)
    return bad


def own_series_of(out, pid, day):
    """series_key of the article puzzle `pid` was filed from (trove_pairs.own_series), None when unknown."""
    import puzzle_paths
    import trove_pairs
    titles = {a: t for a, t, _ in index_by_date(out, day.year).get(day, ())}
    try:
        path = puzzle_paths.find(pid)
    except SystemExit:
        path = None
    return trove_pairs.own_series(path, titles.get)


def crossword_hits(out, d):
    """[(article id, title)] of the index's crossword-looking articles of date `d` (a quiz is none)."""
    return [(a, t) for a, t, _ in index_by_date(out, d.year).get(d, ())
            if CROSSWORDISH.search(t) and not re.search(r"quiz", t, re.IGNORECASE)]


def pair_candidates(out, pid, day, lags=(1,)):
    """The article ids that may print puzzle `pid`'s solution, best first (trove_pairs.candidates: the next
    day's articles of the puzzle's own series)."""
    import trove_pairs
    own = own_series_of(out, pid, day)
    return list(dict.fromkeys((a, d) for a, d, _ in trove_pairs.candidates(
        lambda d: crossword_hits(out, d), own, day, lags)))


def puzzle_day(pid):
    """The date of Canberra puzzle `pid` (canberra-YYMMDD)."""
    m = re.fullmatch(r"canberra-(\d\d)(\d\d)(\d\d)", pid)
    yy = int(m.group(1))
    return datetime.date(1900 + yy if yy > 50 else 2000 + yy, int(m.group(2)), int(m.group(3)))


def want_priority(cols):
    """The priority column (the last, 1 or 2) of a want-list row's `cols`: 1 where there is none."""
    return int(cols[4]) if len(cols) > 4 and cols[4].isdigit() else 1


def wanted_puzzles(want, year=None):
    """[(puzzle id, date)] of the Canberra rows of the want-list tsv: priority 1 (no answers) before 2
    (a model's answers a printed key would check), each oldest first."""
    rows = {}
    with open(want, encoding="utf-8") as f:
        for line in f:
            cols = line.rstrip("\n").split("\t")
            if re.fullmatch(r"canberra-\d{6}", cols[0]):
                day = puzzle_day(cols[0])
                if year is None or day.year == year:
                    rows[(cols[0], day)] = min(want_priority(cols), rows.get((cols[0], day), 9))
    return sorted(rows, key=lambda r: (rows[r], r[1]))


PAIRS = "pairs.tsv"


def paired(solutions):
    """{puzzle id: article id} of <solutions>/pairs.tsv: the article whose grid is that puzzle's printed solution
    by the paper's own series and lag (the desktop reader pairs by block agreement and may refuse it)."""
    try:
        with open(os.path.join(solutions, PAIRS), encoding="utf-8") as f:
            pairs = dict(line.rstrip("\n").split("\t")[:2] for line in f if "\t" in line)
        return {pid: aid for pid, aid in pairs.items() if solution_images(solutions, aid)}
    except OSError:
        return {}


def solve_puzzle(tv, out, solutions, pid, day, lags=(1,)):
    """Fetch the solution grid of puzzle `pid` from the first article of pair_candidates that prints one,
    and record the pair in pairs.tsv. Returns a log line."""
    cands = pair_candidates(out, pid, day, lags)
    cells, own = puzzle_cells(pid), own_series_of(out, pid, day)
    for aid, when in cands:
        if none_marked(os.path.join(solutions, aid)):
            continue
        fetch_solution(tv, out, solutions, aid, cells, own)
        if solution_images(solutions, aid):
            with open(os.path.join(solutions, PAIRS), "a", encoding="utf-8") as f:
                f.write(f"{pid}\t{aid}\t{day}\tlag{(when - day).days}\n")
            return f"{pid}: {aid} {os.path.basename(solution_images(solutions, aid)[0])}"
    return f"{pid}: no solution grid in {len(cands)} candidate article(s)"


#: Written into a Quick article's solution_full.json once every solution-looking grid of it is cached (fetch_thumbnails).
THUMBNAILS = "thumbnails"
#: A zone narrower than this share of its height is a clue column (solution_zones takes 0.55 to 1.33 as a grid's): from 1983
#: to 1989 the paper printed "Yesterday's solution" as a small grid inside such a column, under the clues.
TALL_RATIO = 0.55
#: The width a tall zone is looked at first, to find the grid inside it cheaply (tiles are the pace of a fetch).
LOCATE_WIDTH = 240
#: How many of a tall zone's largest ink patches grid_frame looks through.
THUMB_PATCHES = 12


def thumbnails_done(zones, aid, tall=False):
    """Whether article `aid`'s solution_full.json was written by fetch_thumbnails (every solution-looking zone of it,
    its tall ones too when `tall`: THUMBNAILS is 1 without them, 2 with them)."""
    try:
        with open(os.path.join(zones, str(aid), SOLUTION_JSON)) as f:
            j = json.load(f)
        return int(j.get(THUMBNAILS) or 0) >= (2 if tall else 1) and j.get("version") == SOLUTION_VERSION
    except (OSError, ValueError, TypeError):
        return False


def tall_zones(meta):
    """[(index in meta["zones"], zone)] of the clue columns of an article: at least 300 wide, narrower than TALL_RATIO of
    their height, other than the puzzle's own grid. solution_zones never takes them; a thumbnail may lie inside."""
    return [(i, z) for i, z in enumerate(meta["zones"])
            if z != meta.get("grid") and z["w"] >= 300 and z["w"] / z["h"] < TALL_RATIO]


def grid_frame(img):
    """(x0, y0, x1, y1) of the grid inside the tall zone image `img`, or None: one of its THUMB_PATCHES largest ink patches
    that is square (0.85-1.18, as zone_frame takes a grid) and spans most of the image's width (a column's text is no such
    patch). The lattice and the letters in it are judged after, by looks_like_grid and thumbnail_for."""
    import numpy
    import trove_grid
    gray = numpy.asarray(img.convert("L"))
    ink = gray < trove_grid.otsu(gray)
    for _, (x0, y0, x1, y1) in trove_grid.patches(ink)[:THUMB_PATCHES]:
        if 0.7 * gray.shape[1] <= x1 - x0 and 0.85 <= (x1 - x0) / max(1, y1 - y0) <= 1.18:
            return x0, y0, x1, y1
    return None


def tall_thumbnail(tv, z):
    """The full-scale crop of the grid inside tall zone `z` (a page box), or None when its cheap look at LOCATE_WIDTH finds
    no square patch (grid_frame) or the crop is no filled grid (looks_like_grid)."""
    pad = 10
    low, _ = tv.crop(z["page"], z, pad=pad, min_width=LOCATE_WIDTH)
    box = grid_frame(low)
    if box is None:
        return None
    sx, sy = (z["w"] + 2 * pad) / low.size[0], (z["h"] + 2 * pad) / low.size[1]
    where = {"page": z["page"], "x": round(z["x"] - pad + box[0] * sx), "y": round(z["y"] - pad + box[1] * sy),
             "w": round((box[2] - box[0]) * sx), "h": round((box[3] - box[1]) * sy)}
    img, _ = tv.crop(z["page"], where, min_width=FULL_WIDTH, margin=SOLUTION_MARGIN)
    return img if looks_like_grid(img) else None


def fetch_thumbnails(tv, out, zones, aid, tall=False):
    """Cache EVERY solution-looking grid of article `aid` at full scale (<zones>/<aid>/zone<N>_full.png) and list them
    all in its solution_full.json (marked "thumbnails"): from 1989 the Quick's article prints both "Yesterday's quick" and
    "Yesterday's cryptic" as two small square zones of its own, the paper's cryptic's solution among them (fetch_solution
    keeps only the smallest, which is the Quick's). With `tall`, a grid inside a clue column that prints a "Yesterday's"
    heading is cut out too (tall_thumbnail). Which grid is a puzzle's is not told here: its block pattern does that
    (thumbnail_for). An earlier solution_full.json is moved aside, never deleted, and what it listed stays listed.
    Returns the image paths."""
    if thumbnails_done(zones, aid, tall):
        return solution_images(zones, aid)
    if not os.path.exists(os.path.join(out, str(aid), "meta.json")):
        tv.fetch_article(aid)
    with open(os.path.join(out, str(aid), "meta.json")) as f:
        meta = json.load(f)
    with open(os.path.join(out, str(aid), "ocr.txt")) as f:
        ocr = f.read()
    d = os.path.join(zones, str(aid))
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, SOLUTION_JSON)
    names, sizes, level = [], [], None
    try:
        with open(path) as f:
            old = json.load(f)
        if old.get("version") == SOLUTION_VERSION:
            names, sizes, level = list(old.get("images") or []), list(old.get("sizes") or []), old.get("level")
    except (OSError, ValueError):
        pass

    def keep(i, img):
        name = f"zone{i}_full.png"
        keep_old(os.path.join(d, name), img)
        with atomic(os.path.join(d, name), "wb") as f:
            img.save(f, format="PNG")
        if name not in names:
            names.append(name)
            sizes.append(list(img.size))
    for i, z in solution_zones(meta, ocr):
        img, level = tv.crop(z["page"], z, min_width=FULL_WIDTH, margin=SOLUTION_MARGIN)
        if looks_like_grid(img):
            keep(i, img)
    if tall and YESTERDAY_RE.search(ocr):
        for i, z in tall_zones(meta):
            img = tall_thumbnail(tv, z)
            if img is not None:
                keep(i, img)
    if os.path.exists(path):
        n = 1
        while os.path.exists(f"{path}.replaced-{n}"):
            n += 1
        os.rename(path, f"{path}.replaced-{n}")
    with atomic(path) as f:
        json.dump({"version": SOLUTION_VERSION, "fetched": datetime.datetime.now(datetime.timezone.utc).isoformat(
            timespec="seconds"), "images": names, "sizes": sizes, "level": level, "margin": SOLUTION_MARGIN,
            THUMBNAILS: 2 if tall else 1}, f)
    return solution_images(zones, aid)


def thumbnail_for(images, grid, rival_grids=()):
    """The one of the grid `images` (paths) that is the printed solution of a puzzle whose blocks are `grid` (rows of
    "#" and "."), or None: its framed lattice surely the puzzle's blocks (trove_solution_ocr.zone_fits), its lights
    holding letters, and no other image of the list, nor a grid in `rival_grids` (the Quick's own, when the images are
    its thumbnails), fitting as surely. Never by position or caption: a Quick's solution has the Quick's blocks, so
    it cannot be a cryptic's however it is placed."""
    import trove_solution_ocr as T
    fits = []
    for p in images:
        gray = T.zone_gray(p, len(grid))
        fit = T.zone_fits(gray, grid, [])
        if fit is not None and fit[0][1] and T.zone_filled(gray, grid):
            fits.append((p, gray))
    if len(fits) != 1:
        return None
    p, gray = fits[0]
    for g in rival_grids:
        if g and len(g) == len(grid) and list(g) != list(grid):
            try:
                if T.zone_lattice(gray, g)[2]:
                    return None
            except ValueError:
                pass
        elif g and list(g) == list(grid):
            return None
    return p


def puzzle_grid_of(pid):
    """The block grid (rows of "#" and ".") of held puzzle `pid`, None when it is not held."""
    import puzzle_paths
    import trove_solution_ocr
    try:
        with open(puzzle_paths.find(pid)) as f:
            return trove_solution_ocr.puzzle_grid(json.load(f))
    except (SystemExit, OSError, ValueError, KeyError, IndexError):
        return None


def quick_candidates(out, day, lags=(1,)):
    """[(Quick article id, date)] that may print the thumbnail of the cryptic of `day`: the Quick's article of each lag
    in `lags`, a lag past the first only when no crossword article of the days between is indexed (a day the paper did
    not print: a weekend's solution comes a day late)."""
    import trove_pairs
    got = []
    for lag in lags:
        if any(crossword_hits(out, day + datetime.timedelta(days=k)) for k in range(1, lag)):
            break
        got += [(a, d) for a, d, _ in trove_pairs.candidates(lambda d: crossword_hits(out, d), "quick", day, (lag,))]
    return list(dict.fromkeys(got))


def solve_by_thumbnail(tv, out, solutions, pid, day, lags=(1,)):
    """Look for puzzle `pid`'s printed solution among the thumbnails of the next day's articles that solve_puzzle does not
    reach: the Quick's article's square zones (trove_pairs.same_series never offers it: a cryptic's grid is not "the
    Quick's"), then the puzzle's own series' articles' clue columns (a grid inside one, tall_thumbnail). A pair is recorded in
    pairs.tsv when one image has the puzzle's own blocks (thumbnail_for). Returns a log line; "no solution" names the cause."""
    grid = puzzle_grid_of(pid)
    if not grid:
        return f"{pid}: no solution looked for, the puzzle is not held"
    quick = quick_candidates(out, day, lags)
    own = [(a, d) for a, d in pair_candidates(out, pid, day, lags) if a not in {q for q, _ in quick}]
    cands = [(a, d, False) for a, d in quick] + [(a, d, True) for a, d in own]
    if not cands:
        return f"{pid}: no solution thumbnail, no crossword article of its series or the Quick's indexed on the next day"
    import trove_solution_ocr
    why = []
    for aid, when, tall in cands:
        images = fetch_thumbnails(tv, out, solutions, aid, tall)
        if not images:
            why.append(f"{aid} has no solution-looking grid")
            continue
        rival = trove_solution_ocr.zone_grid(Path(out) / aid / "grid.jpg") if (Path(out) / aid / "grid.jpg").exists() else None
        hit = thumbnail_for(images, grid, [rival] if rival else [])
        if hit:
            with open(os.path.join(solutions, PAIRS), "a", encoding="utf-8") as f:
                f.write(f"{pid}\t{aid}\t{day}\tlag{(when - day).days}\n")
            return f"{pid}: {aid} {os.path.basename(hit)}"
        why.append(f"{aid} holds {len(images)} grid(s), none with its blocks")
    if all("no solution-looking grid" in w for w in why):
        return f"{pid}: no solution thumbnail printed in {len(why)} article(s) ({'; '.join(why)})"
    return f"{pid}: no solution thumbnail matches its blocks ({'; '.join(why)})"


def wanted_articles(want, year=None, out=None):
    """[(article id, date)] of the Canberra rows of the want-list tsv (solutions_wanted.py --tsv),
    oldest first, those of `year` only when given. The edition is trove/<article>/<date>; a row whose
    edition is trove/<date> (no article in the index when the list was made) is looked up in the
    index (`out`) for the crossword-looking articles of that date and the two after."""
    rows, rank = [], {}
    with open(want, encoding="utf-8") as f:
        for line in f:
            cols = line.rstrip("\n").split("\t")
            if not cols[0].startswith("canberra-") or len(cols) < 2:
                continue
            m = re.fullmatch(r"trove/(?:(\d+)/)?(\d{4}-\d\d-\d\d)", cols[1])
            if not m or (year is not None and not m.group(2).startswith(f"{year}-")):
                continue
            found = [(m.group(1), m.group(2))] if m.group(1) else [
                (a, m.group(2)) for k in range(3) for a in day_hits(
                    out, datetime.date.fromisoformat(m.group(2)) + datetime.timedelta(days=k))] if out else []
            rows += found
            for r in found:
                rank[r] = min(want_priority(cols), rank.get(r, 9))
    return sorted(dict.fromkeys(rows), key=lambda r: (rank[r], r[1]))


def zones_complete(out, zones, aid):
    """Whether `aid` holds every clue zone its meta.json lists, off the disk."""
    import media_manifest
    return bool(zone_images(zones, aid)) and not media_manifest.trove_zones_missing(
        os.path.join(out, str(aid)), os.path.join(zones, str(aid)))


def pending_zones(out, zones):
    """Article ids the filing ledger leaves pending whose zones are not all
    cached: none, or only some of those meta.json lists (its last row an
    article standing: the ledger is appended to)."""
    import media_manifest
    import scan_queue
    rows = scan_queue.ledger_rows(media_manifest.trove_ledger(Path(out)), "article").values()
    fetched, zoned = fetched_ids(out), zoned_ids(zones)
    return sorted(r["article"] for r in rows
                  if r.get("pending") and not _in(zoned, r["article"], lambda a: zones_complete(out, zones, a))
                  and _in(fetched, r["article"], lambda a: _fetched_listed(out, a)))


def _in(held, aid, listed):
    """Whether `aid` is in `held` (a manifest's ids), or listed(aid) when there is none (None)."""
    return str(aid) in held if held is not None else bool(listed(aid))


def _fetched_listed(out, aid):
    """Whether article `aid` is cached, off the disk (no complete trove-titles)."""
    return os.path.exists(os.path.join(out, str(aid), "meta.json"))


def fetched_ids(out):
    """The ids of the articles cached in `out` (meta.json written), off the
    trove-titles manifest once complete; None when it is not (ask the disk)."""
    import media_manifest
    if media_manifest.on_media(out) and media_manifest.complete(media_manifest.TROVE_TITLES):
        return {a for a in media_manifest.memo(media_manifest.TROVE_TITLES, "article", "title") if a}
    return None


def zoned_ids(zones):
    """The ids of the articles with every clue zone cached in `zones`, off the
    trove-zones manifest once complete; None when it is not (ask the disk)."""
    import media_manifest
    if media_manifest.on_media(zones) and media_manifest.complete(media_manifest.TROVE_ZONES):
        return {a for a, r in media_manifest.trove_zones_complete().items() if r}
    return None


def each_article(tv, ids, one, what, stop_at=float("inf")):
    """Call one(aid) for each id and print the line it returns (None: nothing
    to do), starting none at or after time.time() `stop_at`. Returns (failed,
    stopped). An article gets ITEM_SECONDS of
    retries; one that still fails is named with its error and left for the
    next run, and the rest go on, unless FAILURES_IN_A_ROW fail back to back
    (stopped). One that needs a request while fetching is parked is counted
    and passed over, quietly: the rest that need none are still done."""
    failed = in_a_row = parked = 0
    for i, aid in enumerate(ids):
        t = time.time()
        if t >= stop_at:
            print(f"--seconds reached: {len(ids) - i} {what}(s) left for the next run", flush=True)
            break
        tv.deadline = t + ITEM_SECONDS
        try:
            said = one(aid)
        except Refused as e:
            parked, why = parked + 1, str(e)
            continue
        except Exception as e:  # one article's failure is reported, not fatal
            failed += 1
            in_a_row += 1
            print(f"FAILED {what} {aid} after {time.time() - t:.0f}s, left for the next run: "
                  f"{type(e).__name__}: {e}", flush=True)
            if in_a_row >= FAILURES_IN_A_ROW:
                print(f"stopping: {in_a_row} articles in a row failed; Trove looks down", flush=True)
                return failed, True
            continue
        in_a_row = 0
        if said:
            print(said, flush=True)
    if parked:
        print(f"parked, {parked} {what}(s) not fetched: {why}", flush=True)
    return failed, False


def fetch_all_zones(tv, out, zones, ids, limit=None, stop_at=float("inf")):
    """fetch_zones() for up to `limit` of `ids`, through each_article()."""
    def one(aid):
        fetch_zones(tv, out, zones, aid)
        return f"{aid}: {len(zone_images(zones, aid))} zones"
    return each_article(tv, ids[:limit], one, "zones", stop_at)


def plan(out=str(downloads.TROVE), zones=ZONES_DIR):
    """The fetch units due (tools/edition_queue.py), most urgent first, off
    the caches alone: the clue zones of each article the filer left pending
    ({"zones": id}; it files once they land), then each indexed article not
    yet cached ({"article": id}), the latest index year's last. Off the
    trove-dates, trove-titles and trove-zones manifests once each is
    complete (media_manifest.py build), so the queue lists no Trove dir.
    None while fetching is parked (refusal())."""
    if refusal(out):
        return []
    units = [{"zones": aid, "rel": f"zones/{aid}", "reason": "clue zones pending"} for aid in pending_zones(out, zones)]
    import media_manifest
    ids = [aid for aid, _date in media_manifest.trove_hits(out)]
    fetched = fetched_ids(out)
    units += [{"article": aid, "rel": f"article/{aid}", "reason": "not fetched"} for aid in dict.fromkeys(ids)
              if not _in(fetched, aid, lambda a: _fetched_listed(out, a))]
    return units


def fetch_unit(unit, out=str(downloads.TROVE), zones=ZONES_DIR, delay=POLICY.delay, grid_width=600,
               solutions=SOLUTIONS_DIR):
    """In a queue unit's own process: fetch one article or its clue zones,
    under the article's own lock, Trove paced across every unit (pace()).
    Returns "fetched", "current" (nothing left to do), "busy" (another unit
    has it), "failed" (logged) or "outage" (Trove timed out or answered
    5xx through ITEM_SECONDS of retries). While fetching is parked a unit
    is "current": it ends quietly, the unit that met the check saying why."""
    import scan_queue
    aid = unit.get("zones") or unit["article"]
    with scan_queue.source_lock(Path(out) / "fetch", unit["rel"]) as mine:
        if not mine:
            return "busy"
        if unit.get("zones"):
            if zones_complete(out, zones, aid):
                return "current"
            if refusal(out):
                return "current"
            tv = Trove(out, delay, ZONE_WIDTH)

            def run():
                fetch_zones(tv, out, zones, aid)
                return f"{aid}: {len(zone_images(zones, aid))} zones"
        else:
            if os.path.exists(os.path.join(out, aid, "meta.json")):
                return "current"
            if refusal(out):
                return "current"
            tv = Trove(out, delay, grid_width)

            def run():
                m = tv.fetch_article(aid)
                g = f"grid {m['grid_px'][0]}x{m['grid_px'][1]}" if m.get("grid") else "NO GRID ZONE"
                sol = fetch_solution(tv, out, solutions, aid)
                return f"{aid} {m['title']}: {len(m['zones'])} zones, {g}" + (f"; {sol}" if sol else "")
        tv.deadline = time.time() + ITEM_SECONDS
        t = time.time()
        try:
            print(run(), flush=True)
        except Refused as e:
            print(f"parked {unit['rel']}: {e}", flush=True)
            return "current"
        except Exception as e:  # the unit's failure is its exit, logged
            print(f"FAILED {unit['rel']} after {time.time() - t:.0f}s, left for the next run: "
                  f"{type(e).__name__}: {e}", flush=True)
            return "outage" if isinstance(e, Transient) else "failed"
        return "fetched"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["search", "fetch", "zones", "solutions"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--query", default='"cryptic crossword"')
    ap.add_argument("--title", default="11")
    ap.add_argument("--year", type=int)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--delay", type=float, default=POLICY.delay)
    ap.add_argument("--grid-width", type=int, default=600)
    ap.add_argument("--out", default=str(downloads.TROVE))
    ap.add_argument("--zones-out", default=ZONES_DIR, help="where `zones` writes")
    ap.add_argument("--solutions-out", default=SOLUTIONS_DIR, help="where `solutions` writes")
    ap.add_argument("--seconds", type=float)
    ap.add_argument("--rejudge", action="store_true",
                    help="solutions: re-judge the grids already saved, then look again at the ones the rules refuse")
    ap.add_argument("--requests", help="solutions: take the puzzles of this tsv (desktop's request: article, puzzle, date, ...)"
                    " instead of --want's, and look for them at --lags too")
    ap.add_argument("--lags", default="1", help="solutions: days later to look, e.g. 1 or 2-9 (pairs.tsv records lagN)")
    ap.add_argument("--thumbnails", action="store_true",
                    help="solutions: look only in the Quick article's solution thumbnails (solve_by_thumbnail), for the puzzles "
                    "not yet paired at a lag of one; a pair needs the thumbnail to have the puzzle's own blocks")
    ap.add_argument("--want", help="solutions: the want-list tsv (solutions_wanted.py --tsv) to take articles from")
    a = ap.parse_args()
    stop_at = time.time() + a.seconds if a.seconds else float("inf")
    tv = Trove(a.out, a.delay, ZONE_WIDTH if a.cmd == "zones" else a.grid_width)
    t0 = time.time()
    failed, stopped = 0, False
    if a.cmd == "solutions":
        by_puzzle = not a.args
        lo, _, hi = a.lags.partition("-")
        lags = tuple(range(int(lo), int(hi or lo) + 1))
        if a.rejudge:
            # the withdrawn articles' puzzles (paired a day later: "Yesterday's solution") look again, by puzzle
            # so that the grid's size and series are the puzzle's
            gone = set(rejudge(a.solutions_out, a.out))
            days = {pid: puzzle_day(pid) for pid, aid, lag in pair_rows(a.solutions_out) if aid in gone and lag == 1}
            lags, ids = (1,), list(days)
        elif by_puzzle:
            done = paired(a.solutions_out)
            if a.thumbnails:
                done = {pid for pid, aid, lag in pair_rows(a.solutions_out) if lag == 1 and solution_images(a.solutions_out, aid)}
            days = dict(wanted_puzzles(a.want, a.year)) if a.want else {}
            if a.requests:
                with open(a.requests, encoding="utf-8") as fh:
                    asked = {r.split("\t")[1] for r in fh.read().splitlines()[1:]}
                days = {pid: day for pid, day in days.items() if pid in asked}
            ids = [pid for pid in days if pid not in done]
        else:
            ids = a.args
        print(f"{len(ids)} {'puzzle' if by_puzzle else 'article'}(s) to look for a solution grid for", flush=True)
        made = []

        def one(aid):
            if a.limit and len(made) >= a.limit:
                return None
            said = (solve_by_thumbnail if a.thumbnails else solve_puzzle)(tv, a.out, a.solutions_out, aid, days[aid], lags) \
                if by_puzzle else fetch_solution(tv, a.out, a.solutions_out, aid)
            if said and "no solution" not in said:
                made.append(aid)
            return said
        failed, stopped = each_article(tv, ids, one, "solution", stop_at)
    elif a.cmd == "zones":
        ids = a.args or pending_zones(a.out, a.zones_out)
        print(f"{len(ids)} article(s) need clue zones", flush=True)
        failed, stopped = fetch_all_zones(tv, a.out, a.zones_out, ids, a.limit, stop_at)
    elif a.cmd == "search":
        year = a.year or int(a.args[0])
        try:
            total, hits = tv.search(a.query, a.title, year)
        except Refused as e:
            print(f"parked: {e}", file=sys.stderr)
            return 0
        os.makedirs(os.path.join(a.out, "index"), exist_ok=True)
        path = os.path.join(a.out, "index", f"{year}.jsonl")
        # A year's index is the union of every query run for it, keyed by id.
        known = {}
        if os.path.exists(path):
            with open(path) as f:
                known = {h["id"]: h for h in map(json.loads, f)}
        new = [h for h in hits if h["id"] not in known]
        for h in new:
            h["query"] = a.query
            known[h["id"]] = h
        with atomic(path) as f:
            f.writelines(json.dumps(h) + "\n" for h in known.values())
        import media_manifest
        for h in new:
            media_manifest.record(media_manifest.TROVE_DATES, path, article=str(h["id"]), date=h.get("date"))
        print(f"{year} {a.query}: {total} hits, {len(new)} new, {len(known)} in {path}")
    else:
        ids = list(a.args)
        years = [a.year] if a.year else [] if ids else sorted(
            int(os.path.basename(p)[:-6]) for p in glob.glob(os.path.join(a.out, "index", "*.jsonl")))
        for year in years:
            text = downloads.read_text(os.path.join(a.out, "index", f"{year}.jsonl"))
            ids += [json.loads(line)["id"] for line in text.split("\n") if line]
        # Cached articles are skipped before any request, so a run with
        # nothing new costs a stat per indexed article.
        ids = [aid for aid in dict.fromkeys(ids) if not os.path.exists(os.path.join(a.out, str(aid), "meta.json"))]
        print(f"{len(ids)} article(s) to fetch", flush=True)

        def one(aid):
            if os.path.exists(os.path.join(a.out, str(aid), "meta.json")):
                return None
            t = time.time()
            m = tv.fetch_article(aid)
            g = f"grid {m['grid_px'][0]}x{m['grid_px'][1]}" if m.get("grid") else "NO GRID ZONE"
            return f"{aid} {m['title']}: {len(m['zones'])} zones, {g}, {time.time() - t:.1f}s"
        failed, stopped = each_article(tv, ids[:a.limit], one, "article", stop_at)
    if failed:
        print(f"{failed} article(s) failed; rerun to retry them", file=sys.stderr)
    print(f"{tv.requests} requests, {tv.seconds:.1f}s in HTTP, {time.time() - t0:.1f}s wall",
          file=sys.stderr)
    return 4 if stopped else 0


if __name__ == "__main__":
    sys.exit(main())
