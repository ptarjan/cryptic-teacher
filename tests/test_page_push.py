#!/usr/bin/env python3
# Does tools/page_push.py put a page on the PC whole, under its own names, and keep it while the PC is away? The far
# side is this machine: the fake runner runs the PC's own commands locally, in a temp dir.
#
#     python3 tests/test_page_push.py
import _path  # puts tools/ on sys.path
import datetime
import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import gale_inbox as g
import page_push as p
import tgrh_push

tmp = Path(tempfile.mkdtemp())
spool, dest = tmp / "spool", tmp / "new-pages"
lines = []
ITEM = "GaleIndependentSundayPrize1997UKEnglish"
PAGE = {"leaf_0000.jpg": b"\xff\xd8page", "sources-1.json": b"[1]", "pages.json": b'{"leaves": 1}'}


def run(command, data):
    res = subprocess.run(command.split(" -- ", 1)[1], shell=True, input=data, capture_output=True, check=False)
    return res.returncode, (res.stdout + res.stderr).decode()


def push(runner=run):
    return p.push(spool, str(dest), runner, lines.append)


def away(command, data):
    raise tgrh_push.Unreachable


assert push() == 0, "nothing waiting"
assert p.stage(ITEM, "1997-03-09", PAGE, spool)
# The PC off: the page waits, and nothing is raised.
assert push(away) == 0 and len(p.waiting(spool)) == 1 and "1 page(s) wait" in lines[-1], lines
# A copy damaged on the way is not renamed in, and is sent again.
assert push(lambda c, d: run(c, d.replace(b"page", b"pbge") if "tar -C" in c else d)) == 0
assert not (dest / ITEM / "1997-03-09").exists() and len(p.waiting(spool)) == 1
assert push() == 1 and p.waiting(spool) == [], lines
assert {f.name: f.read_bytes() for f in (dest / ITEM / "1997-03-09").iterdir()} == PAGE
assert [f.name for f in (dest / ITEM).iterdir()] == ["1997-03-09"], "no temporary folder is left"
# A date's second page joins the first; two pages of one date go in the order they were laid out.
second = {"leaf_0001.jpg": b"two", "pages.json": b'{"leaves": 2}'}
third = {"leaf_0002.jpg": b"three", "pages.json": b'{"leaves": 3}'}
assert p.stage(ITEM, "1997-03-09", second, spool) and p.stage(ITEM, "1997-03-09", third, spool)
assert push() == 2, lines
assert {f.name: f.read_bytes() for f in (dest / ITEM / "1997-03-09").iterdir()} == {**PAGE, **second, **third}
# A page half written into the spool is not sent.
(spool / "123.Item.1997-03-16").mkdir()
assert push() == 0
# A full spool names the page instead of keeping it.
p.stage(ITEM, "1997-03-23", PAGE, spool)
p.SPOOL_MAX = 1
assert not p.stage(ITEM, "1997-03-30", PAGE, spool, lines.append) and len(p.waiting(spool)) == 1
assert (tmp / p.UNSENT.name).read_text() == f"{ITEM}/1997-03-30\n"
# send_soon returns while a slow PC is still taking the page.
real, release = p.push, tmp / "release"


def slow(log):
    while not release.exists():
        time.sleep(0.01)


p.push = slow
p.send_soon()
sender = p._SENDER[0]
p.send_soon()
assert sender.is_alive() and p._SENDER == [sender], "one pass at a time, and the download does not wait for it"
release.write_text("")
sender.join()
p.push = real

# The fetcher's own page is kept for the PC from the bytes in hand, a second page of its date under the name it got.
g.CACHE, saved = tmp / "cache", []
g.note_edition = lambda *a: None
g.layout = lambda data: ({"pages": [{"found": True, "lattice": True, "width": 4, "height": 5, "bytes": len(data)}]}, data)
g.editions = lambda: {}
p.stage = lambda item, name, files: saved.append((item, name, files))
day, e = datetime.date(1997, 3, 9), {"title": "Cryptic Crossword", "page": 62, "kind": "inda-prize"}
for doc, body in (("FQ1", b"one"), ("FQ2", b"two"), ("FQ2", b"two")):
    d = g.lay_out_fetched(day, doc, body, e, cache=g.CACHE, prod="INDA")
assert [s[:2] for s in saved] == [(ITEM, "1997-03-09")] * 2, "a page the edition holds already is not sent"
sent = {**saved[0][2], **saved[1][2]}
assert sent == {f.name: f.read_bytes() for f in d.iterdir()}, sorted(sent)
assert json.loads(sent["pages.json"])["leaves"] == 2 and sent["leaf_0001.jpg"] == b"two"
g.lay_out_fetched(day, "FQ3", b"three", e, cache=tmp / "other", prod="INDA")
assert len(saved) == 2, "only the fetchers' own cache is copied"
shutil.rmtree(tmp)
print("ok")
