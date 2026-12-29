#!/usr/bin/env python3
# Does the annotator get the printed clues of a puzzle filed off a scan?
#
#     python3 tests/test_scan_crop.py
#
# A scratch cache holds one edition, its ledger row and the RapidOCR reading's
# box, for times-18826 (filed by tools/file_archive_org_puzzles.py):
#   - tools/scan_crop.py cuts that box out of the leaf, and cuts it again only
#     when the reading is newer;
#   - a puzzle not filed off a scan, or missing from the ledger, has no crop;
#   - validate_annotations.scan_read lets a row through only when its evidence
#     says it was read off the scan and the scan can be shown.
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
import _path  # puts tools/ on sys.path
os.chdir(REPO)


import json
import time
import types
from PIL import Image
import file_archive_org_puzzles as filer
import scan_crop
import validate_annotations as V
from _check import plain as check, fails

tmp = Path(tempfile.mkdtemp())
atexit.register(shutil.rmtree, tmp, True)
cache, crops = tmp / "editions", tmp / "crops"
d = cache / "NewsUK1992UKEnglish" / "1992-01-28_64240"
d.mkdir(parents=True)
Image.new("L", (400, 600), 255).save(d / "leaf_0015.jpg")
(cache / "filed.jsonl").write_text(json.dumps({
    "edition": "NewsUK1992UKEnglish/1992-01-28_64240",
    "verdicts": [{"number": 18826, "leaf": 15, "id": "times-18826", "wrote": True}]}) + "\n")
reading = crops / "rapid" / "1992-01-28_64240_18826.ch.json"
reading.parent.mkdir(parents=True)
# The window's reading holds the clue words the puzzle was filed with (none would cut the page's full width).
clue_words = sorted(scan_crop._wanted(scan_crop.read_puzzle_file(scan_crop.resolve_puzzle("times-18826"))))
reading.write_text(json.dumps({"box": [10, 300, 210, 580], "words": [[10, 300, 210, 580, " ".join(clue_words)]]}))
scan_crop.CLUE_CROPS = local = tmp / "local"  # where a view writes; <crops>/clues is the folder of before, read only


def written():  # every file but the ledger's id index, which is no crop
    return {p: p.stat().st_mtime_ns for p in tmp.rglob("*") if p.is_file() and "index" not in p.parts}
unasked = written()
check("can_crop says yes to a puzzle with a reading", scan_crop.can_crop("times-18826", cache, crops))
check("and no to one not filed off a scan, or never filed",
      not scan_crop.can_crop("cryptic-29000", cache, crops) and not scan_crop.can_crop("times-18844", cache, crops))
check("asking writes nothing: no crop, memo or miss", written() == unasked)

out = scan_crop.crop("times-18826", cache, crops)
check("the crop is the reading's box", Image.open(out).size == (200, 280))
before = out.stat().st_mtime_ns
time.sleep(0.01)
scan_crop.crop("times-18826", cache, crops)
check("a cached crop is not cut again", out.stat().st_mtime_ns == before)
os.utime(reading, ns=(before + 10**9, before + 10**9))
scan_crop.crop("times-18826", cache, crops)
check("a newer reading is cut again", out.stat().st_mtime_ns != before)

def refused(pid, cache=cache):
    try:
        scan_crop.crop(pid, cache, crops)
    except scan_crop.NoCrop as why:
        return str(why)
    return None
check("a puzzle not filed off a scan has none", "not filed off" in (refused("cryptic-29000") or ""))
check("a puzzle the ledger never filed has none", "no verdict" in (refused("times-18844") or ""))

check("the crop paths are the filer's", (scan_crop.CACHE, scan_crop.CROPS) == (filer.CACHE, filer.CROPS))
scan_crop.CACHE, scan_crop.CROPS = cache, crops
key = ("times-18826", "7-down")
V.SOURCE_CLUE_WRONG[key] = ("Mournful", "Mournful x", V.SCAN_READ + "the page prints it whole")
check("a row read off the scan passes", V.scan_read(*key))
V.SOURCE_CLUE_WRONG[key] = ("Mournful", "Mournful x", "OCR misread: a letter")
check("a misread row is not a scan read", not V.scan_read(*key))
V.SOURCE_CLUE_WRONG[key] = ("Mournful", "Mournful x", V.SCAN_READ + "the page prints it whole")
# A page whose clue window was never read (a Gale page) has no crop, but its cached leaf shows the print.
reading.rename(reading.with_name("held-aside.json"))
scan_crop._LISTINGS.clear()
# CI has no PyMuPDF: the page is opened and tiled by stand-ins, and what is asked is which page is cut and how it is marked.
opened = []
scan_crop._page = lambda p: opened.append(p) or types.SimpleNamespace(rect=(0, 0, 400, 600))
scan_crop.grid_window = lambda page: None
scan_crop._tiles = lambda page, region, to: Image.new("L", (40, 60), 0).save(to)
was = out.stat().st_mtime_ns
cut = scan_crop.crop("times-18826", cache, crops)
check("no reading: the page itself is cut", cut == out and opened == [d / "leaf_0015.jpg"] and out.stat().st_mtime_ns != was and scan_crop.from_pdf("times-18826", crops))
check("its marker names the leaf", json.loads(out.with_suffix(".box").read_text())["edition"] == "NewsUK1992UKEnglish/1992-01-28_64240")
check("can_crop agrees", scan_crop.can_crop("times-18826", cache, crops))
paper = {"source": {"acquiredBy": scan_crop.edition_commit.TOOL, "url": "https://archive.org/details/NewsUK1992UKEnglish/"
                    "Jan%2028%201992%2C%20The%20Times%2C%20%2364240%2C%20UK%20%28en%29/page/n15/mode/1up"}}
check("with no verdict in the ledger the source url names the leaf",
      scan_crop.held_leaf("times-0", paper, cache) == d / "leaf_0015.jpg")
check("the page leaf is shown instead", scan_crop.page_leaf("times-18826", cache) == d / "leaf_0015.jpg")
check("a row read off a page with no reading passes", V.scan_read(*key))
V.SOURCE_CLUE_WRONG[key] = ("Mournful", "Mournful x", "OCR misread: a letter")
check("a misread row is still no scan read there", not V.scan_read(*key))
V.SOURCE_CLUE_WRONG[key] = ("Mournful", "Mournful x", V.SCAN_READ + "the page prints it whole")
try:
    scan_crop.page_leaf("cryptic-29000", cache)
    check("a puzzle not filed off a scan has no page", False)
except scan_crop.NoCrop as why:
    check("a puzzle not filed off a scan has no page", "not filed off" in str(why))
try:
    scan_crop.page_leaf("times-18844", cache)
    check("a puzzle the ledger never filed has no page", False)
except scan_crop.NoCrop as why:
    check("a puzzle the ledger never filed has no page", "no verdict" in str(why))
(d / "leaf_0015.jpg").rename(d / "leaf_gone.jpg")
check("a page no longer cached fails the scan read", not V.scan_read(*key))
(d / "leaf_gone.jpg").rename(d / "leaf_0015.jpg")
reading.with_name("held-aside.json").rename(reading)  # the window's reading is back for the lookups below
scan_crop._LISTINGS.clear()
scan_crop.CACHE = tmp / "nowhere"
check("a scan read with no scan to show fails", not V.scan_read(*key))
# The id index: indexed lookups give what streaming the ledger gives, also after an append.
os.environ["CT_LEDGER_INDEX_DIR"] = str(tmp / "index")
led = tmp / "idx" / "filed.jsonl"
led.parent.mkdir()
def vrow(ed, *ids):
    return json.dumps({"edition": ed, "verdicts": [{"id": i, "wrote": True} for i in ids]}) + "\n"
led.write_text(vrow("A/1", "times-1", "times-2") + vrow("A/2", "times-1") + "not json\n" + vrow("A/3", "times-10"))
def _naming(pid):
    return list(scan_crop._rows_naming(led, pid))
def same(pid):
    # streaming matches any line containing the text (times-1 inside times-10); verdict() keeps exact ids
    names = lambda rows: [r for r in rows if any(v.get("id") == pid for v in r.get("verdicts", []))]
    return names(scan_crop._rows_for_id(led, pid)) == names(_naming(pid))
check("indexed rows equal streamed rows", all(same(p) for p in ("times-1", "times-2", "times-10", "times-9")))
check("an indexed id finds its rows", len(scan_crop._rows_for_id(led, "times-1")) == 2)
with open(led, "a") as fh:
    fh.write(vrow("A/4", "times-1", "times-9"))
    fh.write(vrow("A/5", "times-9")[:-1])  # a torn final line is not a row
check("an append is picked up", len(scan_crop._rows_for_id(led, "times-1")) == 3 and same("times-9"))
check("a torn final line is not a row", len(scan_crop._rows_for_id(led, "times-9")) == 1)
led.write_text(vrow("B/1", "times-1"))  # rewritten shorter, then a different file
check("a shrunk ledger is indexed afresh", len(scan_crop._rows_for_id(led, "times-1")) == 1 and same("times-1"))
led.write_text(vrow("C/1", "times-7") + vrow("C/2", "times-1") * 3)
check("a rewritten ledger is indexed afresh", same("times-1") and len(scan_crop._rows_for_id(led, "times-7")) == 1)
led.write_text(vrow("D/1", "times-3") * 40)
scan_crop._rows_for_id(led, "times-3")
class Counting:
    seen = 0
    def findall(self, line):
        Counting.seen += 1
        return real_id.findall(line)
real_id, scan_crop._ID = scan_crop._ID, Counting()
copy = led.with_name("copy.jsonl")
copy.write_bytes(led.read_bytes())
os.replace(copy, led)  # a new inode, the same bytes: a remount of the share
check("a ledger with a new inode is not read again", len(scan_crop._rows_for_id(led, "times-3")) == 40 and Counting.seen == 0)
with open(led, "a") as fh:
    fh.write(vrow("D/2", "times-3"))
check("only the appended line is read after it", len(scan_crop._rows_for_id(led, "times-3")) == 41 and Counting.seen == 1)
led.write_text(vrow("D/1", "times-3") + vrow("E/1", "times-3") * 39 + vrow("E/2", "times-3") * 2)  # the same first bytes, other later ones
check("a rewrite that keeps the first bytes is indexed afresh", len(scan_crop._rows_for_id(led, "times-3")) == 42 and Counting.seen > 41)
scan_crop._ID = real_id

# A second lookup in one process reads neither the index file nor lists the readings folder again.
led2 = tmp / "second.jsonl"
led2.write_text(vrow("E/1", "times-5") * 3)
first = len(scan_crop._rows_for_id(led2, "times-5"))
for idx_file in scan_crop._index_dir().glob("*.json"):
    idx_file.unlink()  # a re-read of the file would find none and index the ledger again
Counting.seen = 0
scan_crop._ID = Counting()
second = len(scan_crop._rows_for_id(led2, "times-5"))
scan_crop._ID = real_id
check("a second lookup uses the index the process holds, not the file", (first, second, Counting.seen) == (3, 3, 0))
with open(led2, "a") as fh:
    fh.write(vrow("E/2", "times-5"))
check("and still catches up a ledger that grew", len(scan_crop._rows_for_id(led2, "times-5")) == 4)

listed = []
real_listdir = os.listdir
os.listdir = lambda p=".": listed.append(str(p)) or real_listdir(p)
try:
    boxes = [scan_crop.clue_box(d, 18826, crops) for _ in range(3)]
    n_hit = len(listed)
    try:
        scan_crop.clue_box(d, 99999, crops)
    except scan_crop.NoCrop:
        pass
    n_all = len(listed)
finally:
    os.listdir = real_listdir
check("a lookup that finds no reading does not list the folder again", n_all <= 1)
check("a second box lookup does not list the readings folder again", len({b for b, _ in boxes}) == 1 and n_hit <= 1)
late = crops / "rapid" / f"{d.name}_99999.ch.json"
late.write_text(json.dumps({"box": [1, 2, 3, 4], "words": []}))
check("a reading made after the listing is found by a new listing", scan_crop.clue_box(d, 99999, crops)[0] == (1, 2, 3, 4))

# The listing is shared on the local disk: another process (this one with its own listing dropped) does not list the folder.
listed.clear()
os.listdir = lambda p=".": listed.append(str(p)) or real_listdir(p)
try:
    scan_crop._listing(crops / "rapid")
    first = len(listed)
    scan_crop._LISTINGS.clear()
    again = scan_crop._rapid_matches(crops / "rapid", f"{d.name}_18826.*.json", False)
    check("a second process reuses the kept listing", first <= 1 and len(listed) == first and bool(again))
    kept = next((tmp / "index").glob("listing-*.json"))
    old = json.loads(kept.read_text())
    kept.write_text(json.dumps({**old, "at": 0}))
    scan_crop._listing(crops / "rapid")
    check("an old listing of an unchanged folder is reused", len(listed) == first or old["mtime"] != (crops / "rapid").stat().st_mtime)
    kept.write_text(json.dumps({**old, "at": 0, "mtime": 0}))
    check("an old listing of a changed folder is made again",
          late.name in scan_crop._listing(crops / "rapid") and len(listed) > first)
finally:
    os.listdir = real_listdir

# The pictures are written on the local disk alone.
old_folder = crops / "clues"
check("a view writes nothing under the old folder", not old_folder.exists() and (local / "clues" / "times-18826.png").exists())
os.utime(reading, ns=(time.time_ns() - 10**10,) * 2)
scan_crop.crop("times-18826", cache, crops, local=tmp / "before")
shutil.copytree(tmp / "before" / "clues", old_folder)  # pictures kept where they were before


def old_state():
    return {p.name: (p.stat().st_mtime_ns, p.read_bytes()) for p in old_folder.iterdir()}


held = old_state()
fresh = tmp / "fresh"
check("a current picture in the old folder is served as it is, nothing written",
      scan_crop.crop("times-18826", cache, crops, local=fresh) == old_folder / "times-18826.png"
      and not fresh.exists() and old_state() == held)
os.utime(reading, ns=(time.time_ns() + 10**10,) * 2)
check("a stale one is cut again on the local disk, the old folder untouched",
      scan_crop.crop("times-18826", cache, crops, local=fresh) == fresh / "clues" / "times-18826.png"
      and old_state() == held)

# The cap: the longest unread go first, never one read within the hour or one whose page is gone.
scan_crop.downloads.share_unreachable = lambda: False
capped = tmp / "capped" / "clues"
capped.mkdir(parents=True)


def picture(pid, age, leaf=15):
    (capped / f"{pid}.box").write_text("[0, 0, 1, 1]")
    (capped / f"{pid}.json").write_text(json.dumps({"edition": str(d.relative_to(cache)), "number": 1, "leaf": leaf}))
    (capped / f"{pid}.png").write_bytes(b"x" * 1000)
    os.utime(capped / f"{pid}.png", (time.time() - age,) * 2)


picture("times-1", 5 * 3600, leaf=99)
picture("times-2", 4 * 3600)
picture("times-3", 3 * 3600)
picture("times-4", 60)
scan_crop.CLUE_CAP = 3000
scan_crop.cap_clue_crops(cache, tmp / "capped")
check("the cap holds, the longest unread that can be redrawn going first",
      sorted(p.stem for p in capped.glob("*.png")) == ["times-1", "times-3", "times-4"]
      and sum(p.stat().st_size for p in capped.glob("*.png")) <= scan_crop.CLUE_CAP)
scan_crop.CLUE_CAP = 0
scan_crop.cap_clue_crops(cache, tmp / "capped")
check("one read within the hour or with no page to cut it from stays",
      sorted(p.stem for p in capped.glob("*.png")) == ["times-1", "times-4"])

there = tmp / "lent"
there.mkdir()
for name in ("times-7.png", "times-7.t10.png", "times-7.t2.png"):
    (there / name).write_bytes(b"\x89PNG")
os.environ[scan_crop.LENT_ENV] = str(there)
check("a cloud session reads the pictures lent to it",
      [p.name for p in (scan_crop.crop("times-7"), *scan_crop.more_tiles("times-7"))]
      == ["times-7.png", "times-7.t2.png", "times-7.t10.png"] and scan_crop.lent("times-8") == [])
try:
    said = scan_crop.zoom("times-7", (0, 0, 1, 1))
except scan_crop.NoCrop as e:
    said = str(e)
check("and is told it cannot zoom, and what it has", "not here to zoom into" in str(said) and "times-7.t10.png" in str(said))
del os.environ[scan_crop.LENT_ENV]

print(f"scan_crop:{'all checks passed' if not fails else f'{len(fails)} FAILED'}")
sys.exit(1 if fails else 0)
