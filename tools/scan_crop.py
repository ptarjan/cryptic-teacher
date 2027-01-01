#!/usr/bin/env python3
"""The printed clues of an archive.org scan, cut out for the annotator.

    python3 tools/scan_crop.py times-18826    # prints the crop's path

A puzzle tools/file_archive_org_puzzles.py filed is OCR of a newspaper page,
and a clue its readers cut short or garbled ("Mournful supporter in English
lac") is still whole on the page. This cuts the box the filer's readers read
the clues in out of the page: the filer's ledger (<cache>/filed.jsonl, or the Gale pages' filed-gale.jsonl) names
the edition, leaf and number that filed the id, and the RapidOCR cache under
<crops>/rapid/ holds the box it read. The crop is cached on this machine's own disk as
<CLUE_CROPS>/clues/<id>.png and cut again when the reading's cache is newer; the verdict
it found sits beside it as <id>.json, so a later run does not read the ledgers
(~140 MB, once per annotation run) again. Delete the .json after a refile. The pictures
there are kept under CLUE_CAP, the least recently read going first. A current picture in
<crops>/clues/ (the media disk, where they were kept before) is served as it is, and
nothing is written there.

With no reading (the 1930s Times and other Gale pages, whose clues were read another way, or an edition whose
reading is gone) it cuts the page itself: the archive.org leaf the puzzle was filed from, or
the Gale page PDF GALE_<docId>.pdf, the docId being the one in the puzzle's source.url, out of its
series' Fetched folder: the window around the page's crossword grid (the clues lie under it), cached
the same way. A window that misses the clues is zoomed into by hand:

    python3 tools/scan_crop.py times-899 0.55 0.60 1.0 1.0   # x0 y0 x1 y1, fractions of page 0

which cuts that region at the page's own resolution (long side at most ZOOM_MAX px) and prints its path.
Several crops and zooms go in one call, each id followed by its four fractions or by none, one line
each ("<id>: <path>"), so no run needs a shell function or loop (its permission check refuses those):

    python3 tools/scan_crop.py times-899 0.55 0.60 1.0 1.0 times-901 times-902 0 0 0.5 0.5

Prints why there is no crop (not filed off a scan, the edition or its reading
no longer cached) on stdout and exits 0: "no scan to show" is an answer, and a
non-zero exit made every annotation session that asked count a failed tool call.
--help prints this and exits 0.
"""
import collections
import datetime
import errno
import fnmatch
import hashlib
import json
import os
import pathlib
import re
import sys
import time
import urllib.parse
import dir_cache
import downloads
import edition_commit
from fetch_puzzle import resolve_puzzle
from puzzle_io import read_puzzle_file
from ocr_clues import reader_key

#: Where the filer (file_archive_org_puzzles) keeps its editions and its crops: its CACHE and CROPS. Named here because
#: every view of a scanned puzzle asks for a crop, nearly always one cut or missed before, and loading the filer for two
#: paths costs half a CPU second (12-24). The filer's CROPS is part of every scan's code key, so it cannot import this
#: one; test_scan_crop.py holds the two equal.
CACHE = downloads.ARCHIVE_ORG
CROPS = pathlib.Path(os.path.expanduser("~/.cache/archive_org_crops"))
#: Where the clue pictures cut for reading and their markers are written (<CLUE_CROPS>/clues/): the machine's own disk,
#: never under CROPS, which is on the media disk.
CLUE_CROPS = pathlib.Path(os.path.expanduser("~/.cache/cryptic-teacher/clue-crops"))
#: The most the pictures there take, in bytes (cap_clue_crops, after each cut).
CLUE_CAP = 10 ** 9


#: Seconds a "no verdict filed this id" answer stands (the ledgers grow as the filer runs).
MISS_TTL = 3600


class NoCrop(Exception):
    """Why a puzzle has no crop."""


def _rows_naming(path, needle):
    """The ledger rows whose line mentions `needle`, in order. The ledger is
    hundreds of MB once parsed (scan_queue.jsonl_rows made every annotate_check
    on a scan puzzle peak near 700 MB, on a box whose swap was full), and one
    puzzle is a handful of its lines: only those are parsed. A final line still
    being appended (no newline yet) is not a row, as in scan_queue._parsed."""
    import scan_queue
    with open(dir_cache.local_copy(path), "rb") as f:
        for n, line in enumerate(f, 1):
            if line.endswith(b"\n") and needle.encode() in line:
                yield from scan_queue.parse_line(line, f"{path.name}:{n}")


_ID = re.compile(rb'"id"\s*:\s*"([^"\\]+)"')


def _index_dir():
    return pathlib.Path(os.environ.get("CT_LEDGER_INDEX_DIR") or pathlib.Path.home() / ".cache" / "ct-ledger-index")


def _hash_at(f, start, n=4096):
    f.seek(start)
    return hashlib.sha1(f.read(n)).hexdigest()


#: The id indexes this process has read or built, by index file: a run over many ids parsed
#: the same ~100 MB JSON again for each (the disk checks below still run, so a grown or
#: rewritten ledger is caught up or indexed afresh as before).
_INDEXES = {}


def _load_index(path, f):
    """{'sig', 'len', 'tail', 'ids': {id: [offsets]}} brought up to date with the ledger.
    The ledger is append-only: only the bytes past the indexed length are read (up
    to the last newline); a shrunk or rewritten file (first bytes, or the bytes the
    index ends at, changed) is indexed afresh. The inode is no part of the check: a
    ledger on a network mount gets a new one at each mount (see scan_queue._kept), and
    every check then read both ledgers (~220 MB) over the share to index them again.
    Written tmp + rename, so concurrent checks are safe."""
    idx_path = _index_dir() / (hashlib.sha1(str(path.resolve()).encode()).hexdigest()[:16] + ".json")
    size = os.fstat(f.fileno()).st_size
    idx = None
    try:
        idx = _INDEXES.get(idx_path) or json.loads(idx_path.read_text())
        # sig was [inode, head hash] before the tail was kept: the head hash is its last item
        tail = _hash_at(f, max(0, idx["len"] - 4096), min(4096, idx["len"]))
        head = _hash_at(f, 0, min(4096, idx["len"]))  # of the indexed bytes alone: an append to a short ledger leaves it
        if idx["sig"][-1] != head or idx["len"] > size or tail != idx.setdefault("tail", tail):
            idx = None
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        idx = None
    if idx is None:
        idx = {"len": 0, "ids": {}}
    _INDEXES[idx_path] = idx
    if idx["len"] == size:
        return idx
    ids, pos = idx["ids"], idx["len"]
    f.seek(pos)
    while pos < size:
        line = f.readline()
        if not line.endswith(b"\n") or pos + len(line) > size:
            break
        for m in set(_ID.findall(line)):
            ids.setdefault(m.decode("utf-8", "replace"), []).append(pos)
        pos += len(line)
    idx["len"] = pos
    idx["sig"] = [_hash_at(f, 0, min(4096, pos))]
    idx["tail"] = _hash_at(f, max(0, pos - 4096), min(4096, pos))
    try:
        idx_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = idx_path.with_name(f"{idx_path.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(idx))
        os.replace(tmp, idx_path)
    except OSError:
        pass  # a read-only cache: the index is still good for this call
    return idx


def _rows_indexed(path, needle):
    """The rows of `path` whose "id" fields include `needle`, found by seeking to
    the lines the id index names."""
    import scan_queue
    with open(dir_cache.local_copy(path), "rb") as f:
        lines = []
        for off in _load_index(path, f)["ids"].get(needle, []):
            f.seek(off)
            lines.append((off, f.readline()))
    rows = []
    for off, line in lines:
        if line.endswith(b"\n"):
            rows.extend(scan_queue.parse_line(line, f"{path.name}@{off}"))
    return rows


def _rows_for_id(path, pid):
    try:
        return _rows_indexed(path, pid)
    except Exception:
        return list(_rows_naming(path, pid))


def verdict(pid, cache):
    """(edition dir, verdict) of the ledger row that filed `pid`."""
    ledgers = [p for p in (downloads.ledger("filed.jsonl", cache), downloads.ledger(downloads.GALE_LEDGER.name, cache)) if p.exists()]
    if not ledgers:
        raise NoCrop(f"no ledger at {downloads.ledger('filed.jsonl', cache)}")
    ledger = ", ".join(map(str, ledgers))
    found = None
    for row in (r for p in ledgers for r in _rows_for_id(p, pid)):
        for v in (row.get("verdicts") or []) if "edition" in row else []:  # skip a stray fragment row
            if v.get("id") == pid and (found is None or v.get("wrote") or not found[1].get("wrote")):
                found = (cache / row["edition"], v)
    if found is None:
        raise NoCrop(f"{ledger} has no verdict filing {pid}")
    return found


#: The file names of each readings folder this process has listed (tens of thousands on the network share) and
#: when: {folder: (names, time.monotonic() of the listing)}.
_LISTINGS = {}
#: A held listing is listed again, on a miss, only when it is older than this many seconds: a run over many
#: puzzles that lack a reading listed the whole folder again for each (12-04: it stalled the machine's disk).
RELIST_AFTER = 600


def _listing(folder):
    """The names in `folder`, from a copy on the local disk that every process shares. The folder itself is
    listed only when the copy is older than RELIST_AFTER seconds and the folder has changed since: through the
    Mac's file share one listing takes over 25 s and loads the media disk, and every check needed one."""
    mtime = os.stat(folder).st_mtime
    kept = _index_dir() / f"listing-{hashlib.sha1(str(folder).encode()).hexdigest()}.json"
    try:
        copy = json.loads(kept.read_text())
        if copy["mtime"] == mtime or 0 <= time.time() - copy["at"] < RELIST_AFTER:
            return copy["names"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    copy = {"mtime": mtime, "at": time.time(), "names": os.listdir(folder)}
    try:
        kept.parent.mkdir(parents=True, exist_ok=True)
        part = kept.with_suffix(f".{os.getpid()}")
        part.write_text(json.dumps(copy))
        os.replace(part, kept)
    except OSError:
        pass  # no room for the copy: this process still has its listing
    return copy["names"]


def _rapid_matches(rapid, pattern, fresh):
    """The files of folder `rapid` named like `pattern`, sorted, from the listing this process holds
    (_listing); `fresh` lists it again only when the held listing is older than
    RELIST_AFTER seconds (a name written since is found by clue_box's own name probe)."""
    held = _LISTINGS.get(rapid)
    if held is None or (fresh and time.monotonic() - held[1] > RELIST_AFTER):
        try:
            held = (_listing(rapid), time.monotonic())
        except FileNotFoundError:
            return []
        _LISTINGS[rapid] = held
    return [rapid / name for name in sorted(fnmatch.filter(held[0], pattern))]


def _tokens(text):
    return set(re.findall(r"[a-z]{3,}", str(text).lower()))


def _wanted(puzzle):
    """The words of the puzzle's filed clue texts."""
    return _tokens(" ".join(str((e.get("clue") or {}).get("text") or "") for e in puzzle.get("entries") or []))


def _window_score(words, wanted):
    """How many of the puzzle's own clue words the window's reading holds."""
    return len(wanted & _tokens(" ".join(str(w[4]) for w in words)))


def clue_box(d, number, crops, wanted=None):
    """(box, cache file) the filer's RapidOCR read the clues of `number` in.

    A reading file holds the last window read ("box") and the earlier ones ("more"), the
    page being read in several windows: the last is not always the one the filed clues came
    from (a strip 140 px wide that read nothing, a window cut at the column's right, the
    next puzzle's column). With `wanted` (the clue words the puzzle was filed with) the window
    whose reading holds most of them is the box, the smaller on a tie; without, the last read."""
    rapid = crops / "rapid"
    pattern = f"{d.name}_{number}.*.json"
    for fresh in (False, True):  # a name the kept listing lacks (or lost) is looked for by name, then in an old listing's new one
        named = [rapid / f"{d.name}_{number}.{reader_key('ch')}.json"] if fresh else []
        best = None
        for path in named + _rapid_matches(rapid, pattern, fresh):
            try:
                cached = json.loads(path.read_text())
            except FileNotFoundError:
                continue  # the name is not there (or went since it was listed): the next one
            if isinstance(cached, dict):
                if not wanted:
                    return tuple(cached["box"]), path
                for win in [cached, *(cached.get("more") or ())]:
                    try:
                        box = tuple(win["box"])
                        key = (_window_score(win.get("words") or (), wanted), -(box[2] - box[0]) * (box[3] - box[1]))
                    except (KeyError, TypeError, IndexError):
                        continue
                    if best is None or key > best[0]:
                        best = (key, box, path)
        if best:
            box = best[1]
            if best[0][0] * 2 < len(wanted):
                # No window's reading holds even half the clue words filed: the clues lie outside
                # every window read (a Times page whose only window was the strip left of the grid).
                # The rows of the window, the page's full width: the grid comes with the clues.
                box = (0, box[1], None, box[3])
            return box, best[2]
    raise NoCrop(f"no RapidOCR reading of {d.name} No {number} under {crops / 'rapid'}")


def can_crop(pid, cache=None, crops=None):
    """Whether crop(pid) would give a crop, asked without cutting or writing one. A caller that only
    needs the yes or no asks here: a cut is ~3 MB of tiles kept under the crops cache."""
    try:
        crop(pid, cache, crops, cut=False)
    except NoCrop:
        return False
    return True


#: The folder of the pictures home lent this cloud session (tools/cloud_pictures.py), set by tools/cloud_run.sh alone.
LENT_ENV = "CT_LENT_PICTURES"


def lent(pid):
    """The pictures of `pid` home lent to this cloud session, its first and then its tiles in order; [] when there are
    none. The page itself stays at home, so they are all there is of it here."""
    d = os.environ.get(LENT_ENV)
    first = pathlib.Path(d or ".") / f"{pid}.png"
    return [first, *_tiles_in(first.parent, pid)] if d and first.is_file() else []


def _tiles_in(d, pid):
    return sorted(d.glob(f"{pid}.t[0-9]*.png"), key=lambda p: int(p.stem.rsplit(".t", 1)[1]))


def _folder(pid, crops=None, local=None):
    """The folder `pid`'s clue picture and its companions are read from: the local one, or <crops>/clues when only that
    one holds a picture."""
    mine = (local or CLUE_CROPS) / "clues"
    old = (crops or CROPS) / "clues"
    return old if not (mine / f"{pid}.png").exists() and (old / f"{pid}.png").exists() else mine


def _used(path):
    """Mark the local picture `path` read now (its access time: the cap drops the longest unread first), leaving its
    modification time, which says whether it is current."""
    try:
        os.utime(path, ns=(time.time_ns(), path.stat().st_mtime_ns))
    except OSError:
        pass


def _to_read(path):
    """The file to open to draw the page image `path`: its copy on the local disk (downloads.local_copy, one paced
    reader of the media disk) when it is on the media disk, else `path`."""
    try:
        return downloads.local_copy(path)
    except OSError as e:
        if e.errno != errno.ENOSPC:  # no room to keep a copy: read the one file being drawn
            raise
        return path


def cap_clue_crops(cache=None, local=None):
    """Keep the local clue pictures under CLUE_CAP (grid_ocr_cache.evict_crops: never one read or cut in the last hour,
    and only one whose page can cut it again). Run after each cut."""
    import grid_ocr_cache
    local = local or CLUE_CROPS

    def kept(path):
        return not source_held(os.path.basename(path)[:-len(".png")], cache, local)
    try:
        grid_ocr_cache.evict_crops({"clues": CLUE_CAP}, {"clues": kept}, root=local)
    except Exception as e:  # housekeeping: the picture asked for is cut already
        print(f"scan_crop: clue picture cap: {e!r}", file=sys.stderr)


def crop(pid, cache=None, crops=None, cut=True, local=None):
    """The path of `pid`'s clue crop, cut if missing or stale; NoCrop says why
    not. `cache` and `crops` default to the filer's: the readings are under `crops`, and
    what is cut is written under `local` (CLUE_CROPS). With no RapidOCR reading to cut
    by, the page itself is cut instead (gale_crop): the Gale PDF the puzzle's docId names, or the leaf it was filed from.
    With `cut` false everything is looked for and nothing is written (can_crop): the
    path is where the crop would be."""
    if pictures := lent(pid):
        return pictures[0]
    cache, crops = cache or CACHE, crops or CROPS
    puzzle = read_puzzle_file(resolve_puzzle(pid))
    if not edition_commit.off_a_scan(puzzle):
        # A page filed by another reader (TLS, Jumbo, Mephisto) still has its Gale page, when its url names one.
        try:
            return gale_crop(pid, puzzle, crops, cut, cache, local)
        except NoCrop as why:
            raise NoCrop(f"{pid} was not filed off an archive.org scan ({why})") from None
    try:
        return _reading_crop(pid, puzzle, cache, crops, cut, local)
    except NoCrop as why:
        try:
            return gale_crop(pid, puzzle, crops, cut, cache, local)
        except NoCrop as pdf_why:
            raise NoCrop(f"{why}; {pdf_why}") from None


def _reading_crop(pid, puzzle, cache, crops, cut, local=None):
    """crop()'s cut by the filer's RapidOCR reading."""
    wanted = _wanted(puzzle)
    local = local or CLUE_CROPS
    out = local / "clues" / f"{pid}.png"
    memo = out.with_suffix(".json")
    d = v = None
    for kept in (memo, crops / "clues" / memo.name):  # the verdict found last time: no pass over the ~140 MB of ledgers
        try:
            held = json.loads(kept.read_text())
            d, v = cache / held["edition"], {"number": held["number"], "leaf": held["leaf"]}
            box, reading = clue_box(d, v["number"], crops, wanted)
            if not d.is_dir():
                raise NoCrop("edition gone")
            break
        except (OSError, ValueError, KeyError, NoCrop):
            d = v = None
    if v is None:
        missed = memo.with_suffix(".miss")  # no verdict last time: not looked for again for an hour
        try:
            if time.time() - missed.stat().st_mtime < MISS_TTL:
                raise NoCrop(missed.read_text())
        except OSError:
            pass
        try:
            d, v = verdict(pid, cache)
        except NoCrop as why:
            if cut:
                try:
                    memo.parent.mkdir(parents=True, exist_ok=True)
                    missed.write_text(str(why))
                except OSError:
                    pass
            raise
        if cut:
            memo.parent.mkdir(parents=True, exist_ok=True)
            try:  # kept before the reading is looked for, so a missing reading does not send every rerun back over the ledgers
                memo.write_text(json.dumps({"edition": str(d.relative_to(cache)), "number": v["number"], "leaf": v["leaf"]}))
            except OSError:
                pass
        box, reading = clue_box(d, v["number"], crops, wanted)
    shown = _folder(pid, crops, local) / out.name
    boxed = shown.with_suffix(".box")  # the window the crop was cut from: a crop of another window is cut again
    try:
        same = json.loads(boxed.read_text()) == list(box)
    except (OSError, ValueError):
        same = False
    if same and shown.exists() and shown.stat().st_mtime >= reading.stat().st_mtime:
        if cut and shown == out:
            _used(out)
        return shown
    leaf = d / f"leaf_{v['leaf']:04d}.jpg"
    if not leaf.exists():
        raise NoCrop(f"{leaf} is no longer cached")
    if not cut:
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    if not memo.exists():  # found in the old folder: the cap asks the local memo where the page is (source_held)
        memo.write_text(json.dumps({"edition": str(d.relative_to(cache)), "number": v["number"], "leaf": v["leaf"]}))
    boxed = out.with_suffix(".box")
    import file_archive_org_puzzles as filer  # only a cut reads the page
    img = filer.page(_to_read(leaf).parent, v["leaf"])  # the copy keeps the leaf's full path, so its paper reads the same
    chosen = box
    if box[2] is None:
        box = (box[0], box[1], img.width, box[3])
    img.crop(box).convert("L").save(out)
    try:
        boxed.write_text(json.dumps(list(chosen)))
    except OSError:
        pass
    cap_clue_crops(cache, local)
    return out


def page_leaf(pid, cache=None):
    """The path of the cached page image (the whole leaf) the filer's ledger says `pid` was filed from, for a
    puzzle whose clue window was never read (no RapidOCR reading: the 1930s Times and other Gale pages, whose
    clues were read another way), so crop() has no box to cut. The page is the print itself: a clue can be read
    off it and a correction cites it, but it is no crop and the annotator is not shown it. NoCrop says why not
    (no verdict filed the id, the leaf is no longer cached)."""
    puzzle = read_puzzle_file(resolve_puzzle(pid))
    if (puzzle.get("source") or {}).get("acquiredBy") != edition_commit.TOOL:
        raise NoCrop(f"{pid} was not filed off an archive.org scan")
    try:
        d, v = verdict(pid, cache or CACHE)
        leaf = d / f"leaf_{v['leaf']:04d}.jpg"
        if not leaf.exists():
            raise NoCrop(f"{leaf} is no longer cached")
        return leaf
    except NoCrop as why:
        try:
            return gale_pdf(puzzle)  # the page the Gale docId names: the print itself
        except NoCrop as pdf_why:
            raise NoCrop(f"{why}; {pdf_why}") from None


#: The folder under downloads.GALE_CROSSWORDS each series' pages are kept in (<folder>/Fetched/GALE_<docId>.pdf).
GALE_FOLDERS = {"times": "Times", "sundaytimes": "Sunday Times", "telegraph": "Telegraph",
                "sundaytel": "Sunday Telegraph", "independent": "Independent", "beelzebub": "Independent on Sunday",
                "indysunday": "Independent on Sunday", "ftcryptic": "FT", "tls": "TLS", "timesjumbo": "TimesJumbo",
                "listener": "Listener", "mephisto": "Mephisto"}
#: Longest side, in pixels, of a cut from a page PDF: past it the cut is shrunk (a model's image reader shrinks it anyway).
ZOOM_MAX = 1600
#: A page is looked at for its grid at this width, and a cell of GRID_CELL pixels holds grid when GRID_INK of it is
#: on a long straight dark line (the frame and bars of a grid, not a column rule: a rule is a line or two wide); a
#: grid is no less than GRID_LIGHT white, GRID_FILL filled with such cells.
GRID_WIDTH, GRID_CELL, GRID_INK, LINE_RUN, GRID_FILL, GRID_LIGHT = 3200, 48, 0.12, 36, 0.3, 0.3
#: A grid's rows and columns of ink repeat at the cell's size with at least this correlation (period).
GRID_PERIODIC = 0.3
#: A bigger grid-shaped block set aside for its irregularity, over this times the pick's score, makes the pick doubtful.
DOUBT = 1.0
#: A period repeats this many times (at least, at most) over the box's length.
GRID_CELLS = (4, 32)
#: The window cut round a grid, in grids' widths and heights: the clues lie under the grid (a 1930s Times page) , beside it (the Independent's) or above it (the Telegraph's).
WINDOW_LEFT, WINDOW_RIGHT, WINDOW_ABOVE, WINDOW_BELOW = 1.0, 1.0, 0.6, 1.3


#: An archive.org page url as edition_commit files it: item, "Jun 14 1979, Financial Times, #27889, ...", leaf.
ARCHIVE_PAGE = re.compile(r"archive\.org/details/([^/]+)/([A-Z][a-z]{2} \d{1,2} \d{4}),[^/]*?#(\d+)[^/]*/page/n(\d+)")


def held_leaf(pid, puzzle, cache=None):
    """The cached leaf image `pid` was filed from: the ledger's verdict names it, or, when no verdict does, the
    archive.org page url in the puzzle's source. NoCrop says why not."""
    cache = cache or CACHE
    if not edition_commit.off_a_scan(puzzle):
        raise NoCrop(f"{pid} was not filed off an archive.org scan")
    try:
        d, v = verdict(pid, cache)
        leaf = d / f"leaf_{v['leaf']:04d}.jpg"
    except NoCrop:
        m = ARCHIVE_PAGE.search(urllib.parse.unquote((puzzle.get("source") or {}).get("url") or ""))
        if not m:
            raise
        day = datetime.datetime.strptime(m.group(2), "%b %d %Y").date()
        leaf = cache / m.group(1) / f"{day}_{m.group(3)}" / f"leaf_{int(m.group(4)):04d}.jpg"
    if not leaf.is_file():
        raise NoCrop(f"{leaf} is no longer cached")
    return leaf


def held_page(pid, puzzle, cache=None):
    """The page itself: the Gale PDF the puzzle's docId names, or the leaf it was filed from (MuPDF opens both)."""
    try:
        return gale_pdf(puzzle)
    except NoCrop as why:
        try:
            return held_leaf(pid, puzzle, cache)
        except NoCrop as leaf_why:
            raise NoCrop(f"{why}; {leaf_why}") from None


def gale_pdf(puzzle):
    """The Path of the Gale page PDF `puzzle`'s source.url docId names, in its series' Fetched folder
    (the one path is statted, no folder listed); NoCrop says why not (no docId, the file or the share absent)."""
    import downloads
    m = downloads.GALE_DOC_ID.search((puzzle.get("source") or {}).get("url") or "")
    if not m:
        return _no("no Gale docId in the source url")
    doc = m.group(1).upper()
    series = str(puzzle.get("id") or "").rsplit("-", 1)[0]
    folders = [GALE_FOLDERS[series]] if series in GALE_FOLDERS else list(dict.fromkeys(GALE_FOLDERS.values()))
    names = [f"GALE_{doc}.pdf"]
    if series == "listener" and puzzle.get("date"):
        names.append(f"{puzzle['date']} GALE_{doc}.pdf")  # gale_listener saves a day's page under its date
    for folder in folders:
        for name in names:
            path = downloads.page_folder(downloads.GALE_CROSSWORDS / folder) / "Fetched" / name
            try:
                if path.is_file():
                    return path
            except OSError:
                pass  # the share is away: the same answer as no file
    return _no(f"no page PDF GALE_{doc}.pdf under {downloads.GALE_CROSSWORDS}")


def _no(why):
    raise NoCrop(why)


def _page(pdf):
    """Page 0 of `pdf` (page 1 is Gale's cover and citation), or NoCrop."""
    try:
        import fitz
    except ImportError:
        raise NoCrop("PyMuPDF (fitz) is not installed") from None
    try:
        return fitz.open(pdf)[0]
    except Exception as e:  # a PDF half-copied or not one: MuPDF raises its own types
        raise NoCrop(f"{pdf} cannot be opened ({e.__class__.__name__})") from None


def long_runs(dark):
    """`dark`, a page's pixels, with only those kept that lie in a horizontal run of LINE_RUN or more. A page has about
    a million runs, so none is looked at by itself but the few that are kept."""
    import numpy as np
    pad = np.zeros((dark.shape[0], 1), dtype=np.int8)
    d = np.diff(np.concatenate([pad, dark.astype(np.int8), pad], axis=1), axis=1)
    (y, x0), x1 = np.nonzero(d == 1), np.nonzero(d == -1)[1]   # row by row, so the nth start has the nth end
    out = np.zeros_like(dark)
    for i in np.flatnonzero(x1 - x0 >= LINE_RUN):
        out[y[i], x0[i]:x1[i]] = True
    return out


def grid_window(page):
    """The (x0, y0, x1, y1) page points round the crossword grid of `page`, or None when no grid is found. The grid is the
    largest blob of cells dense in long straight dark lines, on the page drawn GRID_WIDTH wide; the window is
    that blob widened by WINDOW_LEFT to its left and WINDOW_RIGHT to its right (the clues lie under it, or beside it) and run from WINDOW_ABOVE above it to WINDOW_BELOW below."""
    import fitz
    import numpy as np
    scale = GRID_WIDTH / page.rect.width
    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), colorspace=fitz.csGRAY)
    gray = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width)
    dark = gray < 150
    hm, vm = long_runs(dark), long_runs(dark.T.copy()).T
    lines = hm | vm
    c = GRID_CELL
    rows, cols = lines.shape[0] // c, lines.shape[1] // c
    dense = lines[:rows * c, :cols * c].reshape(rows, c, cols, c).mean(axis=(1, 3)) > GRID_INK
    best, best_score, doubtful, seen = [], 0, 0, set()
    for start in zip(*np.where(dense)):
        if start in seen:
            continue
        blob, todo = [], [start]
        seen.add(start)
        while todo:  # cells within 2 of one another are one blob: a bar or a number's gap breaks the 4-connection
            y, x = todo.pop()
            blob.append((y, x))
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    n = (y + dy, x + dx)
                    if 0 <= n[0] < rows and 0 <= n[1] < cols and dense[n] and n not in seen:
                        seen.add(n)
                        todo.append(n)
        by, bx = [b[0] for b in blob], [b[1] for b in blob]
        light = (gray[min(by) * c:(max(by) + 1) * c, min(bx) * c:(max(bx) + 1) * c] > 200).mean()  # a grid is mostly white squares; a photograph is not
        y0, y1, x0, x1 = min(by) * c, (max(by) + 1) * c, min(bx) * c, (max(bx) + 1) * c
        box = dark[y0:y1, x0:x1]
        regular = regular_grid(box.sum(axis=1).tolist(), box.sum(axis=0).tolist())
        shape = (len(blob), max(by) - min(by) + 1, max(bx) - min(bx) + 1, cols, light)
        score = grid_score(*shape, regular)
        doubtful = max(doubtful, grid_score(*shape, True) - score)  # a bigger grid-shaped block that was not regular
        if score > best_score:
            best, best_score = blob, score
    if not best or doubtful > DOUBT * best_score:
        return None  # nothing found, or a bigger block that may be the grid was set aside: the whole page, not a guess
    ys, xs = [b[0] for b in best], [b[1] for b in best]
    grid = (min(xs) * c / scale, min(ys) * c / scale, (max(xs) + 1) * c / scale, (max(ys) + 1) * c / scale)
    return window_round(grid, page.rect.width, page.rect.height)


def period(profile, shortest=16, longest=120):
    """(lag, r): the lag in [shortest, longest] at which `profile` (the dark pixels in each row, or each column, of a box)
    best correlates with itself, and the correlation there (1 for a perfect period, near 0 for none). A crossword's
    rules and squares repeat at the cell's size; text repeats at its line spacing in one direction only."""
    n = len(profile)
    mean = sum(profile) / n if n else 0.0
    p = [v - mean for v in profile]
    energy = sum(v * v for v in p)
    if energy <= 0:
        return 0, 0.0
    best = (0, 0.0)
    for lag in range(shortest, min(longest, n // 3) + 1):
        r = sum(a * b for a, b in zip(p, p[lag:])) / energy
        if r > best[1]:
            best = (lag, r)
    return best


def regular_grid(rows, cols):
    """Whether a box whose dark pixels per row are `rows` and per column `cols` has a crossword's regularity: both repeat
    (GRID_PERIODIC or more) at about the same size, the squares being square."""
    (lag_y, r_y), (lag_x, r_x) = period(rows), period(cols)
    # The period must be a cell's, not the print's texture (the shortest lag looked at) nor the page's (a box's length).
    cells = all(GRID_CELLS[0] <= len(p) / lag <= GRID_CELLS[1] for p, lag in ((rows, lag_y), (cols, lag_x)) if lag)
    return (r_y >= GRID_PERIODIC and r_x >= GRID_PERIODIC and cells
            and abs(lag_y - lag_x) <= 0.15 * max(lag_y, lag_x))


def grid_score(cells, height, width, cols, light, regular):
    """How good a grid a blob of `cells` dense cells, `height` x `width` cells in its box, on a page `cols` cells wide,
    whose box is `light` white and whose rows and columns are `regular` (regular_grid), makes: 0 for one that is no grid, else its cells
    times how well they fill the box. A grid is a square-ish, well filled, mostly white block of such cells, ruled at even
    intervals both ways, in squares (an advertisement's box has its four sides and text); a photograph's halftone is dark, and a page rule joined
    to text is wide or ragged, however many cells they hold."""
    fill = cells / (height * width)
    if cells >= 20 and 0.5 <= height / width <= 2 and width <= 0.7 * cols and fill >= GRID_FILL and light >= GRID_LIGHT and regular:
        return cells * fill
    return 0


def window_round(grid, page_w, page_h):
    """The window (x0, y0, x1, y1) cut round `grid` (its box, page points): widened by WINDOW_LEFT / WINDOW_RIGHT of
    its width to either side, run from WINDOW_ABOVE of its height above to WINDOW_BELOW below, kept on the page."""
    x0, y0, x1, y1 = grid
    w, h = x1 - x0, y1 - y0
    return (max(0.0, x0 - WINDOW_LEFT * w), max(0.0, y0 - WINDOW_ABOVE * h),
            min(float(page_w), x1 + WINDOW_RIGHT * w), min(float(page_h), y1 + WINDOW_BELOW * h))


def tile_starts(lo, hi, size, step):
    """Where tiles of `size` along [lo, hi] start, `step` apart, the last flush with `hi` (one tile when it fits)."""
    if hi - lo <= size:
        return [lo]
    out = [lo]
    while out[-1] + step < hi - size:
        out.append(out[-1] + step)
    return out + [hi - size]


def tile_boxes(region, scale, tile_w=None, tile_h=None, overlap=None):
    """The (x0, y0, x1, y1) page-point boxes `region` is cut into, row by row, for drawing at `scale` pixels per point:
    tiles of TILE_W x TILE_H pixels overlapping by TILE_OVERLAP, so a clue on one edge is whole in the next."""
    tile_w, tile_h, overlap = tile_w or TILE_W, tile_h or TILE_H, TILE_OVERLAP if overlap is None else overlap
    x0, y0, x1, y1 = region
    w, h = tile_w / scale, tile_h / scale
    return [(x, y, min(x + w, x1), min(y + h, y1))
            for y in tile_starts(y0, y1, h, h - overlap / scale) for x in tile_starts(x0, x1, w, w - overlap / scale)]


def native_scale(page):
    """Pixels per point of the scan `page` shows. A leaf held as a picture (held_leaf) is a page with no image listed
    in it: the file's own width says. Taken for unknown it was drawn at twice its pixels, 28 tiles where 12 hold it all
    (12-27: 15 s of processor time a page, and a bag's view held the burn's tree for 15 minutes)."""
    widths = [i[2] for i in page.get_images()]
    if not widths and not page.parent.is_pdf:
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = None   # our own scans: a whole newspaper leaf can pass Pillow's 179 million pixels
        with Image.open(page.parent.name) as scan:   # the header alone is read
            widths = [scan.width]
    return max(widths, default=2.5 * page.rect.width) / page.rect.width


def _cut(page, region, out):
    """Draw `region` ((x0, y0, x1, y1) page points) of `page` into the PNG `out`: at the embedded scan's own
    resolution (the pixels the print has), shrunk only to ZOOM_MAX on the long side."""
    import fitz
    scale = min(native_scale(page), ZOOM_MAX / max(region[2] - region[0], region[3] - region[1]))
    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), clip=fitz.Rect(*region), colorspace=fitz.csGRAY)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".part")
    pix.save(str(tmp), output="png")
    tmp.replace(out)


#: A tile of the page cut for reading: pixels wide and high, and how far neighbours overlap (a clue on an edge is whole in one).
TILE_W, TILE_H, TILE_OVERLAP = 1500, 1500, 150
#: Pixels per point at most: a scan finer than this is no more legible.
MAX_SCALE = 4.0
#: The share of the scan's own resolution a tile is drawn at: the Times page of 1934 reads at 0.8 as clearly as at 1, in a quarter fewer pixels.
READ_SHARE = 0.8


def _tiles(page, region, out):
    """The region ((x0, y0, x1, y1) page points) drawn at the scan's own resolution (at most MAX_SCALE pixels per point) in
    overlapping tiles (tile_boxes), row by row: the first is `out` itself, the rest `out`'s stem + ".t2.png" and so on.
    Returns the paths, first to last."""
    import fitz
    scale = min(READ_SHARE * native_scale(page), MAX_SCALE)
    out.parent.mkdir(parents=True, exist_ok=True)
    for old in out.parent.glob(f"{out.stem}.t[0-9]*.png"):
        old.unlink()
    paths = []
    for n, box in enumerate(tile_boxes(region, scale), 1):
        path = out if n == 1 else out.with_name(f"{out.stem}.t{n}.png")
        tmp = path.with_name(path.name + ".part")
        page.get_pixmap(matrix=fitz.Matrix(scale, scale), clip=fitz.Rect(*box) & page.rect,
                        colorspace=fitz.csGRAY).save(str(tmp), output="png")
        tmp.replace(path)
        paths.append(path)
    return paths


def more_tiles(pid, crops=None, local=None):
    """The paths of `pid`'s tiles after the first (<id>.t2.png ...) a Gale page was cut into, in order."""
    return lent(pid)[1:] or _tiles_in(_folder(pid, crops, local), pid)


def gale_crop(pid, puzzle, crops, cut=True, cache=None, local=None):
    """The path of the PNG of `pid`'s page (held_page: a Gale page PDF, or the archive.org leaf of a puzzle whose clue
    window was never read) cut for reading, cached as <local>/clues/<pid>.png (CLUE_CROPS; a current one in
    <crops>/clues is served as it is), cut
    again when the PDF is newer or the cutting changed. The window round the crossword grid (grid_window) is cut in
    tiles; a page with no plausible grid is cut whole in tiles, never into a window that may be wrong. Tiles after the
    first sit beside it (more_tiles). The marker (<pid>.box) names the PDF and the cutting. NoCrop says why not (no PDF,
    one that will not open)."""
    pdf = held_page(pid, puzzle, cache)
    out = (local or CLUE_CROPS) / "clues" / f"{pid}.png"
    shown = _folder(pid, crops, local) / out.name
    boxed = shown.with_suffix(".box")
    marker = {"gale": pdf.name, "window": [GRID_WIDTH, WINDOW_LEFT, WINDOW_RIGHT, WINDOW_ABOVE, WINDOW_BELOW,
                                           TILE_W, TILE_H, TILE_OVERLAP, MAX_SCALE, READ_SHARE, GRID_INK, GRID_LIGHT, GRID_PERIODIC, list(GRID_CELLS), ZOOM_MAX]}
    if pdf.suffix == ".jpg":
        marker["edition"] = f"{pdf.parent.parent.name}/{pdf.parent.name}"
    try:
        if (json.loads(boxed.read_text()) == marker and shown.exists()
                and shown.stat().st_mtime >= pdf.stat().st_mtime):
            if cut and shown == out:
                _used(out)
            return shown
    except (OSError, ValueError):
        pass
    try:
        page = _page(_to_read(pdf))  # opened whether or not it is cut: a half-copied PDF is no crop
        if not cut:
            return out
        region = grid_window(page) or tuple(page.rect)  # no grid found: every part of the page, none guessed
        _tiles(page, region, out)
    except OSError as e:
        raise NoCrop(f"{pdf} cannot be read ({e.__class__.__name__})") from None
    try:
        out.with_suffix(".box").write_text(json.dumps(marker))
    except OSError:
        pass
    cap_clue_crops(cache, local)
    return out


def has_gale_doc(puzzle):
    """Whether `puzzle`'s source.url names a Gale docId (no file is looked at)."""
    import downloads
    return bool(downloads.GALE_DOC_ID.search((puzzle.get("source") or {}).get("url") or ""))


def from_pdf(pid, crops=None, local=None):
    """Whether `pid`'s cached crop is a cut of the page itself (gale_crop), not of a reading's window."""
    try:
        return "gale" in json.loads((_folder(pid, crops, local) / f"{pid}.box").read_text())
    except (OSError, ValueError, TypeError):
        return False


def source_held(pid, cache=None, local=None):
    """Whether the page `pid`'s clue crop (<local>/clues/<pid>.png, its tiles .t2.png ... and its .zoom.png) was cut from is
    where crop() cuts it again: the Gale page PDF its marker (<pid>.box) names, in its series' Fetched folder, or the leaf its
    verdict memo (<pid>.json) names, in the edition's folder. A zoom of an id never cropped has no marker: its page is
    the one held_page finds. False when the marker or memo is missing or unreadable beside a crop, and while
    the share does not answer (nothing then says the page is gone, but nothing says it is there): the crop is not given up
    on a doubt. grid_ocr_cache.evict_crops evicts a clue crop only where this is true; the .json, .box and .miss stay."""
    cache = cache or CACHE
    import local_mirror
    if downloads.share_unreachable() or local_mirror.path():  # a partial copy cannot say the page is still there
        return False
    d = (local or CLUE_CROPS) / "clues"
    if not (d / f"{pid}.box").exists() and not (d / f"{pid}.png").exists():
        try:
            held_page(pid, read_puzzle_file(resolve_puzzle(pid)), cache)
            return True
        except (NoCrop, OSError, ValueError):
            return False
    try:
        marker = json.loads((d / f"{pid}.box").read_text())
        if isinstance(marker, dict):  # a Gale page PDF's cut (gale_crop)
            name = marker["gale"]
            if marker.get("edition"):
                return (cache / marker["edition"] / name).is_file()
            series = pid.rsplit("-", 1)[0]
            folders = [GALE_FOLDERS[series]] if series in GALE_FOLDERS else list(dict.fromkeys(GALE_FOLDERS.values()))
            return any((downloads.page_folder(downloads.GALE_CROSSWORDS / f) / "Fetched" / name).is_file() for f in folders)
        held = json.loads((d / f"{pid}.json").read_text())  # a reading's window of a leaf (_reading_crop)
        return (cache / held["edition"] / f"leaf_{held['leaf']:04d}.jpg").is_file()
    except (OSError, ValueError, KeyError, TypeError):
        return False


def zoom(pid, fractions, local=None, nth=""):
    """The path of the PNG of the region `fractions` (x0, y0, x1, y1, each 0-1 of the page) of `pid`'s Gale
    page PDF, at the scan's resolution (_cut); NoCrop says why not. `nth` names a later zoom of the same id in one
    call, which would else overwrite the first."""
    if pictures := lent(pid):
        raise NoCrop("the page is not here to zoom into, only these pictures of it: " + ", ".join(map(str, pictures)))
    puzzle = read_puzzle_file(resolve_puzzle(pid))
    x0, y0, x1, y1 = fractions
    if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
        raise NoCrop("a zoom is x0 y0 x1 y1, fractions of the page with x0 < x1 and y0 < y1")
    page = _page(_to_read(held_page(pid, puzzle)))
    r = page.rect
    out = (local or CLUE_CROPS) / "clues" / f"{pid}.zoom{nth}.png"
    _cut(page, (x0 * r.width, y0 * r.height, x1 * r.width, y1 * r.height), out)
    cap_clue_crops(local=local)
    return out


def _asked(argv):
    """[(id, [x0, y0, x1, y1] or [])] for the arguments, None where they are not ids each with four numbers or none."""
    out = []
    for arg in argv:
        try:
            number = float(arg)
        except ValueError:
            if arg.startswith("-"):
                return None
            out.append((arg, []))
            continue
        if not out:
            return None
        out[-1][1].append(number)
    return out if out and all(len(box) in (0, 4) for _, box in out) else None


def main(argv):
    asked = _asked(argv)
    if asked is None:
        print(__doc__.strip())
        return 0
    zooms = collections.Counter()
    for pid, box in asked:
        try:
            if box:
                zooms[pid] += 1
                line = str(zoom(pid, box, nth=zooms[pid] if zooms[pid] > 1 else ""))
            else:
                line = str(crop(pid))
        except NoCrop as why:
            line = f"scan_crop: no crop, nothing to read off a scan: {why}"
        print(f"{pid}: {line}" if len(asked) > 1 else line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
