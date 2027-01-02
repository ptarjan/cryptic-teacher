#!/usr/bin/env python3
# Does tools/scan_queue.py read the never-read first, never send the queue
# back to the start, keep N sources in flight, stop at its deadline, and let
# only one run hold a ledger?
#
#     python3 tests/test_scan_queue.py
#
# A filer keys each source by its inputs alone; an explicit --reread BEFORE
# reads the rest again, oldest-read first, resuming across capped runs: the
# ordering and the keying are asserted here, on both filers' run(). Temp
# dirs only; no OCR, no network.
import atexit
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
os.environ.setdefault("CT_VLM_BLIP_SECONDS", "0")  # no link-blip waits (90 s) on a fake unreachable VLM

tmp = tempfile.mkdtemp()
atexit.register(shutil.rmtree, tmp, True)

# The write path's modules load before any item, not on the first one: a fresh
# interpreter, so nothing the checks below import can have loaded them.
LAZY = """
import sys; sys.path.insert(0, ".")
import scan_queue as q
before = {m for m in ("puzzle_integrity", "fetch_puzzle", "ocr_clues") if m in sys.modules}
list(q.parallel([], lambda: None))
print(sorted(before), all(m in sys.modules for m in ("puzzle_integrity", "fetch_puzzle", "ocr_clues")))
"""
# Not niced: a niced start is starved by the runner's other scripts running side by side.
lazy = subprocess.run([sys.executable, "-I", "-c", LAZY], cwd=REPO / "tools",
                      capture_output=True, text=True).stdout.rstrip("\n")
if lazy != "[] True":
    print(f"FAIL a run loads the write path up front: {lazy}")
    sys.exit(1)
print("ok   a run loads the write path's modules before any item")


os.chdir(REPO / "tools")
import _path  # puts tools/ on sys.path

import io, json, os, time
from pathlib import Path
import scan_queue as q

fails = 0
# The stretches that took longest between two checks, printed at the end, so the CI log shows where the seconds go.
_slow, _mark = [], [time.monotonic()]
def _slowest():
    print("slowest stretches before a check (s):")
    for gap, what in sorted(_slow, reverse=True)[:15]:
        print(f"  {gap:7.1f}  {what}")
atexit.register(_slowest)
def check(what, want, got):
    global fails
    _now = time.monotonic()
    _slow.append((_now - _mark[0], what))
    _mark[0] = _now
    if want == got:
        print(f"ok   {what}")
    else:
        fails += 1
        print(f"FAIL {what}: expected {want!r}, got {got!r}")

rows = {"a": {"readAt": "2026-10-02"}, "c": {"readAt": "2026-09-01"}, "d": {}}
# A held clue the vote now mends (VOTE_MENDED) asks its edition read again,
# once: a read after the change closes it; other blanks ask nothing.
_sources = q.sources
row = lambda at, why: {"readAt": at, "verdicts": [{"id": "times-1", "blank": {"2-down": why}}]}
q.sources = lambda: {"times-1": ("archive", "ed/1", row("2026-10-01T00:00:00+00:00", "'wear.for': a stray mark inside a word"))}
check("a held speck-joined clue asks its edition read again", ["ed/1"], [r["source"] for r in q.vote_mended_requests()])
q.sources = lambda: {"times-1": ("archive", "ed/1", row("2099-01-01T00:00:00+00:00", "'wear.for': a stray mark inside a word"))}
check("read since, it asks nothing (mirror)", [], q.vote_mended_requests())
q.sources = lambda: {"times-1": ("archive", "ed/1", row("2026-10-01T00:00:00+00:00", "starts mid-clue"))}
check("another blank asks nothing (mirror)", [], q.vote_mended_requests())
q.sources = lambda: {"times-1": ("archive", "ed/1", row("2026-10-09T12:00:00+00:00", "readings differ: Ier / ler"))}
check("a word split at a kept hyphen, read before join_split's changes, asks again from the last",
      [next(at for at, why in reversed(q.VOTE_MENDED) if "readings differ" in why)],
      [r["requestedAt"] for r in q.vote_mended_requests()])
# Each VOTE_MENDED change dates its own reasons: a light no reading laid,
# read after the speck mend but before relaid() took one copy's readers,
# is due; one read after relaid()'s change is not (mirror).
between = "2026-10-09T08:00:00+00:00"
q.sources = lambda: {"times-1": ("archive", "ed/1", row(between, "no reading laid a clue on it"))}
check("a light no reading laid, read before relaid's change, asks again", ["ed/1"],
      [r["source"] for r in q.vote_mended_requests()])
q.sources = lambda: {"times-1": ("archive", "ed/1", row("2026-10-09T10:00:00+00:00", "no reading laid a clue on it"))}
check("a light no reading laid, read after relaid's change, asks nothing (mirror)", [], q.vote_mended_requests())
# Every blank must be one a change mends: a re-read leaves any other blank,
# so the puzzle would be held again.
two = lambda at, a, b: {"readAt": at, "verdicts": [{"id": "times-1", "blank": {"2-down": a, "3-down": b}}]}
old = "2026-10-01T00:00:00+00:00"
q.sources = lambda: {"times-1": ("archive", "ed/1", two(old, "no reading laid a clue on it",
                                                        "'wear.for': a stray mark inside a word"))}
check("blanks each some change mends ask again, at the later change",
      [max(next(at for at, why in reversed(q.VOTE_MENDED) if any(w in b for w in why))
           for b in ("no reading laid a clue on it", "a stray mark inside a word"))],
      [r["requestedAt"] for r in q.vote_mended_requests()])
q.sources = lambda: {"times-1": ("archive", "ed/1", two(old, "no reading laid a clue on it", "starts mid-clue"))}
check("a blank no change mends beside them asks nothing (mirror)", [], q.vote_mended_requests())
q.sources = _sources
check("never read first in the caller's order, then the stale oldest-read first (none: first)",
      ["b", "e", "d", "c", "a"],
      q.order(["a", "b", "c", "d", "e"], rows, lambda row: row is None))

got = sorted(r for _, r in q.parallel([(-1,), (-2,), (-3,)], abs, workers=2))
check("a pool of two reads every item", [1, 2, 3], got)
check("nothing starts after the deadline", [], list(q.parallel([(-1,)], abs, workers=2, deadline=time.monotonic() - 1)))
check("serial when one worker, in order", [1, 2], [r for _, r in q.parallel([(-1,), (-2,)], abs)])

import puzzle_integrity
def refuse(path, puzzle, generator): raise puzzle_integrity.RefusedWrite("refusing to write x-1: SHAPE", [])
def boom(path, puzzle, generator): raise OSError("disk full")
v = {}
check("a refused write is a verdict, not a crash", (False, {"refusedWrite": "refusing to write x-1: SHAPE"}),
      (q.file_puzzle(refuse, "t", "p", {"id": "x-1"}, v), v))
v = {}
import contextlib
with contextlib.redirect_stderr(io.StringIO()):
    ok = q.file_puzzle(boom, "t", "p", {"id": "x-1"}, v)
check("any other write error is a writeFailed verdict", (False, "OSError: disk full"), (ok, v.get("writeFailed")))
v = {}
check("a write that goes through says so, and a file new to the corpus counts as a new whole puzzle",
      (True, {"wrote": True, "newWhole": True}),
      (q.file_puzzle(lambda path, puzzle, generator: None, "t", "p", {"id": "x-1"}, v), v))
held = Path(tmp) / "held.json"
held.write_text('{"entries": [{"number": 1, "direction": "across", "solution": "A"}, {"number": 2, "direction": "down", "solution": ""}]}')
v = {}
check("(mirror) a held file still unanswered, written again, is no new whole puzzle", (True, {"wrote": True}),
      (q.file_puzzle(lambda path, puzzle, generator: None, "t", str(held), {"id": "x-1"}, v), v))

# A refile meets the held file here, whichever scan filer wrote it: a light
# holding the clue a source_clue_wrong row prints keeps it against any other
# reading (ftcryptic-6817 28-across, the blank "____" read back as "-" with a
# count gained), and a reading that is the held words and the page's ACROSS or
# DOWN heading words keeps the held words (6817 16-down "And across A degree
# to depend on", 4645 28-across "kept up down"). 9a3b978b2a did neither.
import source_rows
def light(number, direction, text, **clue):
    return {"number": number, "direction": direction, "position": {"x": number, "y": 0}, "length": 5,
            "clue": {"text": text, **clue}}
def held_of(*entries):
    return {"id": "ftcryptic-6817", "entries": list(entries)}
def keeps(held, *fresh):
    puzzle = held_of(*fresh)
    return q.keep_held_text(puzzle, held), [e["clue"] for e in puzzle["entries"]]
PRINTED = '"Until the ____ and the shadows flee away" (Song Of Solomon)'
source_rows.SOURCE_CLUE_WRONG[("ftcryptic-6817", "28-across")] = ('"Until the', PRINTED, "Scan reads: " + PRINTED)
try:
    check("a light a source_clue_wrong row prints as held keeps it over another reading, the reading's count with it",
          (["28-across"], [{"text": PRINTED, "enumeration": "3,5", "separators": [{"at": 3, "mark": ","}], "asPrinted": ["____"]}]),
          keeps(held_of(light(28, "across", PRINTED, asPrinted=["____"])),
                light(28, "across", '"Until the -and the shadows flee away"', enumeration="3,5",
                      separators=[{"at": 3, "mark": ","}])))
    check("(mirror) a row printing other words than the held clue's keeps nothing", ([], ['"Until the -and']),
          (lambda r: (r[0], [c["text"] for c in r[1]]))(
              keeps(held_of(light(28, "across", '"Until the ... and the shadows')),
                    light(28, "across", '"Until the -and'))))
    check("(mirror) a light the reading moved takes the reading's clue", [],
          keeps(held_of(light(28, "across", PRINTED)), {**light(28, "across", "Other words"), "length": 8})[0])
    fresh = light(28, "across", PRINTED)
    check("a reading equal to the held clue is no keep", [], keeps(held_of(light(28, "across", PRINTED)), fresh)[0])
finally:
    del source_rows.SOURCE_CLUE_WRONG[("ftcryptic-6817", "28-across")]
for held_text, fresh_text in (("A degree to depend on — but only just!", "And across A degree to depend on — but only just!"),
                              ("Manifestly, such exports must be kept up", "Manifestly, such exports must be kept up down"),
                              ("Starting overtime, what is the matter?", "Across Starting overtime, what is the matter? And down"),
                              ("Opening clue", "DOWN Opening clue"),
                              ("1 across in tiny NE exchange", "across in tiny NE exchange")):  # ftcryptic-9141
    check(f"a reading that is the held clue plus heading words, or less its opening reference number, keeps the held clue: {held_text[:30]!r}",
          (["5-down"], held_text), (lambda r: (r[0], r[1][0]["text"]))(keeps(held_of(light(5, "down", held_text)), light(5, "down", fresh_text))))
for held, fresh_text in (("And across A degree to depend on", "A degree to depend on"),  # the held clue is the damaged one
                         ("Down and out in London", "Down and out in Paris"),  # a clue that really opens on "down"
                         ("Take it down", "Take it up"),
                         ("Look up", "Across the way look up"),  # words besides the heading's
                         ("Look up", "Look up and sideways down"),
                         ("7 Across the river", "Over the river")):
    got = keeps(held_of(light(5, "down", held)), light(5, "down", fresh_text))
    check(f"(mirror) {held!r} to {fresh_text!r} is no heading leftover, the reading stands", ([], fresh_text), (got[0], got[1][0]["text"]))
check("a held clue that really ends on a heading word is its own words: the same reading is no change", [],
      keeps(held_of(light(5, "down", "Cut down")), light(5, "down", "Cut down"))[0])
check("a held clue that really ends on a heading word keeps it when the reading adds another", (["5-down"], "Cut down"),
      (lambda r: (r[0], r[1][0]["text"]))(keeps(held_of(light(5, "down", "Cut down")), light(5, "down", "Cut down down"))))
held_annotated = held_of({**light(5, "down", "Opening clue"), "solution": "ABCDE", "annotation": {"definitions": []}})
got = keeps(held_annotated, {**light(5, "down", "And across Opening clue"), "solution": "ABCDE"})
check("a kept clue takes the held annotation when the answer is the same", (["5-down"], True),
      (got[0], "annotation" in held_annotated["entries"][0]))
# end to end: the write path's puzzle holds the held words, the verdict says which
path = Path(tmp) / "refile.json"
path.write_text(json.dumps(held_of(light(5, "down", "Opening clue"))))
written, v = [], {}
q.file_puzzle(lambda p, puzzle, generator: written.append(puzzle), "t", path,
              held_of(light(5, "down", "And across Opening clue")), v)
check("file_puzzle writes the held words over a heading leftover and names the light",
      (["Opening clue"], ["5-down"]), ([e["clue"]["text"] for e in written[0]["entries"]], v.get("heldClues")))

# A reading that only loses words of a held clue no row names (nation-1279 1-down, ftcryptic-3676 11-down) keeps the held clue, its
# count, words' marks and hint, unless a reader of another engine prints the short form too, or the words are not the clue's.
import file_archive_org_puzzles as fa
FELLOW, SHORT = "Fellow on line could be securing something", "Fellow on line securing something"
def longer(held_text, fresh_text, *others, sources=None, key="1978-10-05_6817", typed=()):
    puzzle = {**held_of(light(11, "down", fresh_text), *others), "number": 6817}
    before = {**held_of(light(11, "down", held_text), *(light(1, "across", "Bird in the hand") for _ in others)), "number": 6817}
    real, fa.union_sources = fa.union_sources, lambda *a: {"11-down": sources or {}}
    try:
        return q.keep_longer_text(puzzle, before, key, typed), puzzle["entries"][0]["clue"]["text"]
    finally:
        fa.union_sources = real
bird = light(1, "across", "Bird in the hand")
for held_text, fresh_text in ((FELLOW, SHORT), ("Spots? They might be in back of the 9.", "Spots? They might be in back of the."),
                              ("Open the door on a French Watergate", "Open the door of Watergate")):
    check(f"a reading that loses words of the held clue keeps it: {held_text!r}", (["11-down"], held_text), longer(held_text, fresh_text))
check("two readers of one engine that print the short form are one vote: the held clue stays", (["11-down"], FELLOW),
      longer(FELLOW, SHORT, sources={"ch": SHORT, "en5": SHORT}))
check("readers of two engines that print the short form: the reading stands", ([], SHORT),
      longer(FELLOW, SHORT, sources={"ch": SHORT, "times": SHORT}))
check("another puzzle's readers say nothing: the held clue stays", (["11-down"], FELLOW),
      longer(FELLOW, SHORT, sources={"ch": SHORT, "times": SHORT}, key="1978-10-05_6818"))
check("a clue typed off the page and settled stands", ([], SHORT), longer(FELLOW, SHORT, typed=True))
for what, held_text, fresh_text in (("words of another clue go", "Beat the leader Bird in the hand", "Beat the leader"),
                                    ("the page's heading words go", "And across A degree to depend on", "A degree to depend on"),
                                    ("another clue altogether is no shortening", "Bill's relations with the tax man", "Virtue"),
                                    ("a longer reading is none either", SHORT, FELLOW)):
    check(f"(mirror) {what}: the reading stands", ([], fresh_text), longer(held_text, fresh_text, bird))
path.write_text(json.dumps(held_of({**light(11, "down", FELLOW, enumeration="2-3"), "solution": "ABCDE", "annotation": {"definitions": []}})))
written, v = [], {}
q.file_puzzle(lambda p, puzzle, generator: written.append(puzzle), "t", path,
              held_of({**light(11, "down", SHORT), "solution": "ABCDE"}), v)
check("file_puzzle keeps the longer held clue with its count and hint, and names the light",
      ([({"text": FELLOW, "enumeration": "2-3"}, {"definitions": []})], ["11-down"]),
      ([(e["clue"], e.get("annotation")) for e in written[0]["entries"]], v.get("heldClues")))

# A clue holding another clue (two run together, or one read into its
# middle) or the page's text is never written, whatever the filer.
wrote = []
for what, text in (("another clue's number and text", "Did Newman, for the life of 2 Flower sacred to Lake Poet him, so express regret?"),
                   ("a list's heading", "Bilingual agreement on the DOWN board"),
                   ("a bracket it never pairs", "Just a Liberal) reformer beheaded!"),
                   ("the page's text", "There's some depression about the pages being spotty (6. The solution of Saturday's Prize Puzzle No 18,262 will appear next Saturday")):
    v = {}
    ok = q.file_puzzle(lambda path, puzzle, generator: wrote.append(path), "t", "p",
                       {"id": "x-1", "entries": [{"number": 23, "direction": "across", "clue": {"text": text}}]}, v)
    check(f"a clue holding {what} is a refusedWrite, nothing written", (False, True, []),
          (ok, v.get("refusedWrite", "").startswith("refusing to write x-1: 23-across holds"), wrote))

# The reading splits such a clue at its own count, closed or not, or at its
# own number after the page's text.
import ocr_clues
for text, enum, want in (
        ("There's some depression about the pages being spotty (6. The solution of Saturday's Prize Puzzle", "6",
         "There's some depression about the pages being spotty"),
        ("A sort of wave, with ins and outs (5 _ Concise crossword, page 9", "5", "A sort of wave, with ins and outs"),
        ("Turns leaves (4. _", "4", "Turns leaves"),
        ("Taken from Henry (2 Hen. IV) on stage (5) 7 Next", "5", "Taken from Henry (2 Hen. IV) on stage")):
    check(f"cut at its own count: {text[:30]!r}", want, ocr_clues.cut_at_count(text, enum))
for text, lid, want in (
        ("The solution of Saturday's Prize Puzzle No 18., 812 will appear next Saturday. Parker 27 Totally without "
         "vitality", "27-across", "Totally without vitality"),
        ("Sound of a bell. 13 Down's partner", "13-across", "Sound of a bell. 13 Down's partner"),):
    check(f"cut at its own number: {text[:30]!r}", want, ocr_clues.trimmed(text, lid))

# One item that raises is logged with its error and stands as failed()'s
# result (or is left out), in a pool and serially; the rest still read.
import contextlib, io
def bad(x):
    if x == 2:
        raise ValueError("height and width must be > 0")
    return x
for workers in (1, 2):
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        got = sorted((i[0], r) for i, r in q.parallel([(1,), (2,), (3,)], bad, workers=workers,
                                                      failed=lambda item, e: f"failed: {e}"))
        left = sorted(r for _, r in q.parallel([(1,), (2,), (3,)], bad, workers=workers))
    check(f"workers={workers}: a raising item stands as failed()'s result, the rest read",
          [(1, 1), (2, "failed: ValueError: height and width must be > 0"), (3, 3)], got)
    check(f"workers={workers}: without failed() it is left out", [1, 3], left)
    check(f"workers={workers}: the log names the item and the error", True,
          "failed 2: ValueError: height and width must be > 0" in err.getvalue())

ledger = Path(tmp) / "filed.jsonl"
with q.lock(ledger) as first:
    with q.lock(ledger) as second:
        check("a second run on the same ledger does not get it", (True, False), (first, second))
with q.lock(ledger) as again:
    check("the ledger is free once the first run ends", True, again)

# The run holding the ledger adds its rows under its own hold (a second flock would wait on itself for ever);
# another thread, or process, still waits the hold out.
import threading
held_led = Path(tmp) / "held.jsonl"
other = threading.Thread(target=q.append, args=(held_led, [{"edition": "theirs"}]), daemon=True)
with q.lock(held_led):
    q.append(held_led, [{"edition": "mine"}])
    other.start()
    other.join(0.5)
    waited = other.is_alive()
other.join(30)
check("the holder appends under its own hold; another writer waits for its end",
      (True, ["mine", "theirs"]), (waited, [r["edition"] for r in q.jsonl_rows(held_led)]))

# The archive.org filer: a row keyed by code and files together reads as
# done for its files (a change of code alone makes nothing due); --reread
# BEFORE reads the rows last read before it, the never-read first, then the
# oldest-read, and a capped rerun resumes rather than restarts.
import file_archive_org_puzzles as f
f.vlm.reachable = lambda: False
cache = Path(tmp) / "cache"
eds = []
for name in ("1990-01-01_1", "1990-01-02_2", "1990-01-03_3", "1990-01-04_4"):
    d = cache / "NewsUK1990UKEnglish" / name
    d.mkdir(parents=True)
    eds.append(d)
f.edition_dirs = lambda cache, paper=None: eds
f.scan = lambda d: {"date": "1990-01-01", "item": "x", "solutions": [], "puzzles": []}
f.input_hash = lambda d: "files"
f.held_numbers = lambda series="times": set()
aledger = Path(tmp) / "a.jsonl"
scan = f.scan(None)
aledger.write_text("".join(json.dumps(r) + "\n" for r in [
    {"edition": "NewsUK1990UKEnglish/1990-01-01_1", "hash": "old", "scan": scan, "filesHash": "files",
     "solutionsSeen": [], "verdicts": [], "readAt": "2026-10-01T00:00:00+00:00"},
    {"edition": "NewsUK1990UKEnglish/1990-01-02_2", "hash": "old", "scan": scan, "filesHash": "files",
     "solutionsSeen": [], "verdicts": []},
    {"edition": "NewsUK1990UKEnglish/1990-01-03_3", "scan": scan, "filesHash": "files"},
    {"edition": "NewsUK1990UKEnglish/1990-01-04_4", "hash": "old", "scan": scan, "filesHash": "files",
     "solutionsSeen": [], "verdicts": [], "readAt": "2026-10-03T00:00:00+00:00"}]))
def aread(**kw):
    before = {json.loads(l)["edition"]: json.loads(l).get("readAt") for l in aledger.read_text().splitlines()}
    f.run(cache, ledger=aledger, out=io.StringIO(), **kw)
    after = {json.loads(l)["edition"]: json.loads(l).get("readAt") for l in aledger.read_text().splitlines()}
    return [e.split("_")[1] for e in after if after[e] != before[e]]
check("archive.org: after the key change only the never-read edition is read", ["3"], aread())
check("archive.org: and then nothing", [], aread())
stamp = q.when("2026-10-02T00:00:00+00:00")
check("archive.org: --reread BEFORE reads the oldest-read first (none: first), one a run, then stops",
      [["2"], ["1"], []], [aread(limit=1, reread=stamp) for _ in range(3)])
f.vlm.reachable, f.vlm.version = (lambda: True), (lambda: "v1")
aread()
check("archive.org: an edition read without the VLM is read again once it answers", ["v1"] * 4,
      [r.get("vlm") for r in q.ledger_rows(aledger, "edition").values()])
f.vlm.version = lambda: "v2"
aread()
check("archive.org: a new VLM model reads every edition again (the whole-corpus rank: run() reads all that is due)",
      ["v2"] * 4, [r.get("vlm") for r in q.ledger_rows(aledger, "edition").values()])

# The VLM goes down mid-run: the editions read after it failed carry no
# "vlm", a pass while it is still down leaves them, and the first pass once
# it answers reads them again. read_edition's second value is the worker's
# vlm_reader.reachable(), which a failed ask turns False (checked below).
def vlm_rows():
    return {json.loads(l)["edition"][-1]: "vlm" in json.loads(l) for l in aledger.read_text().splitlines()}
real_read = f.read_edition
f.input_hash = lambda d: "files2"
f.read_edition = lambda d, found: ([], d.name < "1990-01-03")
aread()
check("archive.org: editions read after the VLM went down mid-run carry no vlm",
      {"1": True, "2": True, "3": False, "4": False}, vlm_rows())
f.vlm.reachable = lambda: False
check("archive.org: while it is still down, nothing is due", [], aread())
f.vlm.reachable = lambda: True
f.read_edition = lambda d, found: ([], True)
time.sleep(1.1)  # readAt is to the second, and aread() spots a read by it
check("archive.org: once it answers, the next pass reads them again", ["3", "4"], aread())
check("archive.org: and they carry the VLM now", {"1": True, "2": True, "3": True, "4": True}, vlm_rows())
f.read_edition, f.input_hash = real_read, (lambda d: "files")

real_scan = f.scan
def raising(d):
    raise ValueError("height and width must be > 0")
f.scan = raising
f.input_hash = lambda d: "new files"
err = io.StringIO()
with contextlib.redirect_stderr(err):
    rows = f.run(cache, ledger=aledger, out=io.StringIO(), workers=2)
check("archive.org: an edition whose scan raises is logged and kept as failed, the run goes on",
      (4, True), (sum(1 for r in rows if r["scan"].get("failed")), "failed " in err.getvalue()))
f.scan, f.input_hash = real_scan, (lambda d: "files")

# The Trove filer, the same way.
import file_trove_puzzles as F
F.vlm.reachable = lambda: False
tcache = Path(tmp) / "trove"
for a in ("100", "200", "300"):
    (tcache / a).mkdir(parents=True)
    (tcache / a / "meta.json").write_text("{}")
tledger = Path(tmp) / "t.jsonl"
tpuzzles = Path(tmp) / "tpuzzles"  # not the corpus: reading it outlasts a 0.1s slice
tpuzzles.mkdir()
tledger.write_text(json.dumps({"article": "100", "inputs": F.inputs_of(tcache / "100"), "skip": "x", "readAt": "2026-10-01"}) + "\n"
                   + json.dumps({"article": "200", "inputs": F.inputs_of(tcache / "200"), "skip": "x", "readAt": "2026-09-01"}) + "\n")
read = []
clock = [0.0]  # a read "takes" pause seconds of this clock, not of the runner's: the slice is judged on it
def slow(d, taken):
    read.append(d.name)
    clock[0] += pause[0]
    return {"skip": "test"}, None, None
pause = [0.2]
F.consider = slow
def tread(**kw):
    read.clear()
    real_monotonic, time.monotonic = time.monotonic, lambda: clock[0]
    try:
        F.run(tcache, ledger=tledger, out=io.StringIO(), puzzles=tpuzzles, **kw)
    finally:
        time.monotonic = real_monotonic
    return list(read)
check("Trove: a read article stands, only the never-read one is read", ["300"], tread())
pause[0] = 2  # a slice that a loaded runner's setup can not use up before the first read starts
check("Trove: --reread BEFORE reads the oldest-read first, one a slice, the ledger saved after each, then stops",
      [["200"], ["100"], []], [tread(seconds=1, reread=stamp) for _ in range(3)])
pause[0] = 0.2
F.vlm.reachable, F.vlm.version = (lambda: True), (lambda: "v1")
check("Trove: an article read without the VLM is read again once it answers", 3, len(tread()))
F.vlm.version = lambda: "v2"
check("Trove: a new VLM model alone makes nothing due", [], tread())
real_consider = F.consider_article
F.consider_article = lambda d: (read.append(d.name) or ({"skip": "test"}, None, None, d.name < "200"))
check("Trove: every article is read through a mid-run outage", ["100", "200", "300"], sorted(tread(reread=q.when("2100-01-01T00:00:00+00:00"))))
F.vlm.reachable = lambda: False
check("Trove: while the VLM is down, the articles read without it wait", [], tread())
F.vlm.reachable = lambda: True
check("Trove: once it answers, the next pass reads them again", ["200", "300"], sorted(tread()))
F.consider_article = real_consider
check("Trove: articles= reads those again, and no other", ["200"], tread(articles=["200"]))

# A failed ask is what turns a worker's reachable() False mid-run.
import importlib, vlm_reader
importlib.reload(vlm_reader)
from PIL import Image
vlm_reader.URL, vlm_reader._UP[vlm_reader.MODEL] = "http://127.0.0.1:9", True
vlm_reader.CACHE = Path(tmp) / "vlm"
try:
    vlm_reader.ask(Image.new("L", (4, 4)), "outage test")
except RuntimeError:
    pass
check("a VLM that stops answering mid-run reads as down for the rest of that worker's run", False,
      vlm_reader.reachable())
# A torn ledger line (two SMB appenders: one row cut short, NUL padded, the
# other's text after it) is recovered or skipped, never a crash.
torn = Path(tmp) / "torn.jsonl"
torn.write_bytes(b'{"edition": "a", "n": 1}\n{"edition": "b", "x": "cut' + b"\x00" * 9
                 + b'{"edition": "c", "n": 3}\n{"edition": "d", "n": 4}\n')
check("a torn line keeps the complete row inside it", ["a", "c", "d"], sorted(q.ledger_rows(torn, "edition")))
check("jsonl_rows reads past a torn line", [1, 3, 4], [r["n"] for r in q.jsonl_rows(torn)])
check("a line of only NULs is no row", [], q.parse_line(b"\x00\x00\x00", "t:1"))
check("NULs inside a whole row are stripped", [{"a": 1}], q.parse_line(b'{"a":\x00 1}', "t:1"))
# jsonl_rows parses a file once while it is unchanged; an append, a same-size
# rewrite or a delete is seen at once; a half-written last line is no row.
jl = Path(tmp) / "cache.jsonl"
jl.write_text('{"n": 1}\n')
check("jsonl_rows reads a file", [{"n": 1}], q.jsonl_rows(jl))
_loads, calls = q.json.loads, []
q.json.loads = lambda s: (calls.append(s), _loads(s))[1]
check("an unchanged file is served from cache", [{"n": 1}], q.jsonl_rows(jl))
check("...without re-parsing", [], calls)
with open(jl, "a") as fh:
    fh.write('{"n": 2}\n{"n": 3')
check("an append is seen, a half line is not a row", [{"n": 1}, {"n": 2}], q.jsonl_rows(jl))
with open(jl, "a") as fh:
    fh.write('}\n')
check("the line completed is a row", [{"n": 1}, {"n": 2}, {"n": 3}], q.jsonl_rows(jl))
jl.write_text('{"n": 7}\n{"n": 8}\n{"n": 9}\n')
check("a same-size rewrite is seen", [{"n": 7}, {"n": 8}, {"n": 9}], q.jsonl_rows(jl))
os.replace(jl, jl.with_name("moved"))
jl.write_text('{"n": 4}\n{"n": 5}\n{"n": 6}\n')
os.utime(jl, ns=(1, 1))
check("a replaced file is seen", [{"n": 4}, {"n": 5}, {"n": 6}], q.jsonl_rows(jl))
jl.write_text('{"n": 4}\n{"n": 5}\n{"n": 6}\n')
q.jsonl_rows(jl)
calls.clear()
q.json.loads = lambda s: (calls.append(s), _loads(s))[1]
with open(jl, "a") as fh:
    fh.write('{"n": 10}\n')
check("an append parses only the new line", [{"n": 4}, {"n": 5}, {"n": 6}, {"n": 10}], q.jsonl_rows(jl))
check("...just that one", ['{"n": 10}'], calls)
with open(jl, "r+") as fh:
    fh.write('{"n": 0}')
    fh.seek(0, 2)
    fh.write('{"n": 11}\n')
check("an in-place edit of old rows plus an append is seen whole",
      [{"n": 0}, {"n": 5}, {"n": 6}, {"n": 10}, {"n": 11}], q.jsonl_rows(jl))
q.json.loads = _loads
q.jsonl_rows(jl).append({"x": 1})
check("a caller's list edits do not leak into the cache", 5, len(q.jsonl_rows(jl)))
jl.unlink()
check("a deleted file has no rows", [], q.jsonl_rows(jl))

# A ledger on a network mount gets a new inode at every mount: the same bytes
# (same size and mtime, edges standing) are not parsed again, and an append
# after it parses only the new line.
led = Path(tmp) / "kept-ledger.jsonl"
led.write_text('{"edition": "e1", "verdicts": [{"id": "times-1"}]}\n')
q._kept(str(led))
parsed = []
_parse_line = q.parse_line
q.parse_line = lambda line, where: (parsed.append(line), _parse_line(line, where))[1]
st = os.stat(led)
moved = Path(tmp) / "kept-ledger.moved"
shutil.copyfile(led, moved)
os.utime(moved, ns=(st.st_atime_ns, st.st_mtime_ns))
os.replace(moved, led)
check("a ledger with a new inode and the same bytes is not parsed again", ({"times-1"}, 0),
      (set(q._kept(str(led))), len(parsed)))
with open(led, "a") as fh:
    fh.write('{"edition": "e2", "verdicts": [{"id": "times-2"}]}\n')
check("...and an append after it parses just the new line", ({"times-1", "times-2"}, 1),
      (set(q._kept(str(led))), len(parsed)))
q.parse_line = _parse_line

print(f"FAILS {fails}")

if fails:
    print("test_scan_queue: failed")
    sys.exit(1)
print("test_scan_queue: all passed")
