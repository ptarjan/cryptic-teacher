#!/usr/bin/env python3
"""The printed clues of an archive.org scan, cut out for the annotator.

    python3 tools/scan_crop.py times-18826    # prints the crop's path

A puzzle tools/file_archive_org_puzzles.py filed is OCR of a newspaper page,
and a clue its readers cut short or garbled ("Mournful supporter in English
lac") is still whole on the page. This cuts the box the filer's readers read
the clues in out of the page: the filer's ledger (<cache>/filed.jsonl, or the Gale pages' filed-gale.jsonl) names
the edition, leaf and number that filed the id, and the RapidOCR cache under
<crops>/rapid/ holds the box it read. The crop is cached as
<crops>/clues/<id>.png and cut again when the reading's cache is newer; the verdict
it found sits beside it as <id>.json, so a later run does not read the ledgers
(~140 MB, once per annotation run) again. Delete the .json after a refile.

Prints why there is no crop (not filed off a scan, the edition or its reading
no longer cached) on stdout and exits 0: "no scan to show" is an answer, and a
non-zero exit made every annotation session that asked count a failed tool call.
--help prints this and exits 0.
"""
import fnmatch
import hashlib
import json
import os
import pathlib
import re
import sys
import time
import downloads
import file_archive_org_puzzles as filer
from fetch_puzzle import read_puzzle_file, resolve_puzzle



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
    with open(path, "rb") as f:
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
    with open(path, "rb") as f:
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
    ledgers = [p for p in (cache / "filed.jsonl", cache / downloads.GALE_LEDGER.name) if p.exists()]
    if not ledgers:
        raise NoCrop(f"no ledger at {cache / 'filed.jsonl'}")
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


def _rapid_matches(rapid, pattern, fresh):
    """The files of folder `rapid` named like `pattern`, sorted, from the listing this process holds. The
    folder is listed once per process; `fresh` lists it again only when the held listing is older than
    RELIST_AFTER seconds (a name written since is found by clue_box's own name probe)."""
    held = _LISTINGS.get(rapid)
    if held is None or (fresh and time.monotonic() - held[1] > RELIST_AFTER):
        try:
            held = (os.listdir(rapid), time.monotonic())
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
        named = [rapid / f"{d.name}_{number}.{filer.reader_key('ch')}.json"] if fresh else []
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


def crop(pid, cache=None, crops=None):
    """The path of `pid`'s clue crop, cut if missing or stale; NoCrop says why
    not. `cache` and `crops` default to the filer's."""
    cache, crops = cache or filer.CACHE, crops or filer.CROPS
    puzzle = read_puzzle_file(resolve_puzzle(pid))
    if (puzzle.get("source") or {}).get("acquiredBy") != filer.TOOL:
        raise NoCrop(f"{pid} was not filed off an archive.org scan")
    wanted = _wanted(puzzle)
    out = crops / "clues" / f"{pid}.png"
    memo = out.with_suffix(".json")
    d = v = None
    try:  # the verdict found last time: no pass over the ~140 MB of ledgers
        held = json.loads(memo.read_text())
        d, v = cache / held["edition"], {"number": held["number"], "leaf": held["leaf"]}
        box, reading = clue_box(d, v["number"], crops, wanted)
        if not d.is_dir():
            raise NoCrop("edition gone")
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
            try:
                memo.parent.mkdir(parents=True, exist_ok=True)
                missed.write_text(str(why))
            except OSError:
                pass
            raise
        memo.parent.mkdir(parents=True, exist_ok=True)
        try:  # kept before the reading is looked for, so a missing reading does not send every rerun back over the ledgers
            memo.write_text(json.dumps({"edition": str(d.relative_to(cache)), "number": v["number"], "leaf": v["leaf"]}))
        except OSError:
            pass
        box, reading = clue_box(d, v["number"], crops, wanted)
    boxed = out.with_suffix(".box")  # the window the crop was cut from: a crop of another window is cut again
    try:
        same = json.loads(boxed.read_text()) == list(box)
    except (OSError, ValueError):
        same = False
    if same and out.exists() and out.stat().st_mtime >= reading.stat().st_mtime:
        return out
    leaf = d / f"leaf_{v['leaf']:04d}.jpg"
    if not leaf.exists():
        raise NoCrop(f"{leaf} is no longer cached")
    out.parent.mkdir(parents=True, exist_ok=True)
    img = filer.page(d, v["leaf"])
    chosen = box
    if box[2] is None:
        box = (box[0], box[1], img.width, box[3])
    img.crop(box).convert("L").save(out)
    try:
        boxed.write_text(json.dumps(list(chosen)))
    except OSError:
        pass
    return out


def page_leaf(pid, cache=None):
    """The path of the cached page image (the whole leaf) the filer's ledger says `pid` was filed from, for a
    puzzle whose clue window was never read (no RapidOCR reading: the 1930s Times and other Gale pages, whose
    clues were read another way), so crop() has no box to cut. The page is the print itself: a clue can be read
    off it and a correction cites it, but it is no crop and the annotator is not shown it. NoCrop says why not
    (no verdict filed the id, the leaf is no longer cached)."""
    if (read_puzzle_file(resolve_puzzle(pid)).get("source") or {}).get("acquiredBy") != filer.TOOL:
        raise NoCrop(f"{pid} was not filed off an archive.org scan")
    d, v = verdict(pid, cache or filer.CACHE)
    leaf = d / f"leaf_{v['leaf']:04d}.jpg"
    if not leaf.exists():
        raise NoCrop(f"{leaf} is no longer cached")
    return leaf


def main(argv):
    if len(argv) != 1 or argv[0].startswith("-"):
        print(__doc__.strip())
        return 0
    try:
        print(crop(argv[0]))
    except NoCrop as why:
        print(f"scan_crop: no crop, nothing to read off a scan: {why}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
