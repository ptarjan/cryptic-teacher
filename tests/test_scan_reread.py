#!/usr/bin/env python3
# Does an annotation that meets a misread clue on an OCR'd puzzle ask its scan
# to be read again, does the burn leave that puzzle alone until the re-read
# lands, and does a re-read that agrees give it back without asking again?
#
#     python3 tests/test_scan_reread.py
#
# annotate_check.misread names what met a misread (a printedClue row HEAD
# lacks, check_anagram_letters); scan_queue.request_reread files one request
# per reading of the clues, only for an OCR channel whose source a filer's
# ledger names; the request is open until that ledger row's readAt passes it;
# prereset_plan --backlog leaves the open ones out. Temp files only.
import atexit
import contextlib
import copy
import io
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
os.chdir(REPO)
import _path  # puts tools/ on sys.path
tmp = Path(tempfile.mkdtemp())
atexit.register(shutil.rmtree, tmp, ignore_errors=True)
os.environ["SCAN_REREAD_REQUESTS"] = str(tmp / "requests.jsonl")
import annotate_check as AC
import fetch_puzzle as F
import puzzle_io
import prereset_plan as P
import scan_queue as q
from _check import want_got_expected as check, fails

pid = "times-18749"
src = F.puzzle_paths.find(pid)
path = tmp / src.name
shutil.copy(src, path)
puzzle = puzzle_io.read_puzzle_file(path)
data = tmp / "data"
data.mkdir()
SHARD = AC.sharded_table.shard_of(pid) + ".json"
(data / "source_clue_wrong").mkdir()
shutil.copy(AC.DATA / "source_clue_wrong" / SHARD, data / "source_clue_wrong" / SHARD)
AC.DATA = data
SHARD_PATH = data / "source_clue_wrong" / SHARD

clues, why = AC.misread(path)
check("a clean annotation met no misread", [], why)
rows = json.loads(SHARD_PATH.read_text())
eid = f"{puzzle['entries'][0]['number']}-{puzzle['entries'][0]['direction']}"
rows[f"{pid}/{eid}"] = ["shown", "printed", "OCR misread: test"]
SHARD_PATH.write_text(json.dumps(rows))
check("a printedClue row HEAD lacks is a misread", ["printedClue"], AC.misread(path)[1])
SHARD_PATH.write_text(json.dumps({k: v for k, v in rows.items() if k != f"{pid}/{eid}"}))
broken = copy.deepcopy(puzzle)
# The file stores a tree, not assembly.anagrams: misprint an anagram's own
# fodder leaf (a leaf with no gives is its own letters), losing its last
# letter, as a scan drops one, so its words still read in the clue.
def anagrams(n):
    if isinstance(n, dict):
        if n.get("op") == "anagram":
            yield n
        for c in n.get("parts", ()):
            yield from anagrams(c)
step = next(leaf for e in broken["entries"] for a in anagrams((e.get("annotation") or {}).get("wordplay"))
            for leaf in a.get("parts", ()) if "words" in leaf and "gives" not in leaf)
step["words"] = step["words"][:-1]
path.write_text(json.dumps(broken))
check("fodder that cannot give its letters is a misread", ["check_anagram_letters"], AC.misread(path)[1])
lost = copy.deepcopy(puzzle)
lost["entries"][0]["annotation"] = None
path.write_text(json.dumps(lost))
check("a clue the run left null is a misread", ["lostClue"], AC.misread(path)[1])

# The filers' ledgers: the archive.org edition this puzzle was filed from.
q.LEDGERS = {"archive": tmp / "a.jsonl", "trove": tmp / "t.jsonl"}
def ledger(read_at):
    q.LEDGERS["archive"].write_text(json.dumps(
        {"edition": "NewsUK1990UKEnglish/1990-01-02_1", "readAt": read_at,
         "verdicts": [{"number": 18749, "id": pid}]}) + "\n")
ledger("2026-10-01T00:00:00+00:00")

publisher = {**puzzle, "source": {**puzzle["source"], "retrievedFrom": "publisher"}}
check("a publisher's puzzle asks for no re-read", None, q.request_reread(publisher, clues, ["printedClue"]))
check("a puzzle no ledger names asks for no re-read", None,
      q.request_reread({**puzzle, "id": "times-1"}, clues, ["printedClue"]))
req = q.request_reread(puzzle, clues, ["check_anagram_letters"])
check("an OCR'd puzzle's misread asks for its edition", ("archive", "NewsUK1990UKEnglish/1990-01-02_1"),
      req and (req["filer"], req["source"]))
check("the same clues ask once", None, q.request_reread(puzzle, clues, ["printedClue"]))
check("it is open until the edition is read again", [pid], [r["id"] for r in q.open_requests()])
def requested(*argv):
    b = io.StringIO()
    with contextlib.redirect_stdout(b):
        q.main(["requested", *argv])
    return b.getvalue().split()
check("`requested archive times` names the edition", ["NewsUK1990UKEnglish/1990-01-02_1"],
      requested("archive", "times"))
check("`requested archive ft` does not", [], requested("archive", "ft"))

# The burn's queue leaves it out while the re-read is open.
# Its own folder: print_backlog walks the index's folder for */*/*-N.json puzzle files, and
# tmp/data/source_clue_wrong/times-18.json (a ledger shard) matches that shape.
(tmp / "plan").mkdir()
index = tmp / "plan" / "index.json"
index.write_text(json.dumps({"puzzles": [
    {"id": pid, "series": "times", "date": "1990-01-02", "annotated": False, "hasSolutions": True},
    {"id": "times-18750", "series": "times", "date": "1990-01-03", "annotated": False, "hasSolutions": True}]}))
# Each row's puzzle file exists, older than the index: fresh_rows drops a row whose file is
# gone (renamed or unfiled) and re-reads one written after the index.
for rid in (pid, "times-18750"):
    f = tmp / "plan" / "times" / "1990" / f"{rid}.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("{}")
    os.utime(f, (1000, 1000))
P.INDEX = index
# print_backlog prunes the shape redo list (prune_shape_queue.auto rewrites shape_queue.PATH, and keeps
# its 30-minute stamp and pending-ids file under $TMPDIR): a temp copy of the list and a temp TMPDIR, so
# it never edits tools/data/shape_reannotate.json (it left CI's tree dirty) nor depends on a stamp in /tmp.
import shape_queue
# An empty list (a folder of shards, tools/shape_queue.py): the backlog under test is the re-read's, and
# a copy of the live list made the planner read every queued puzzle of the corpus, twice.
shape_queue.PATH = tmp / "shape_reannotate"
shape_queue.PATH.mkdir()
os.environ["TMPDIR"] = str(tmp)
def backlog():
    b = io.StringIO()
    with contextlib.redirect_stdout(b), contextlib.redirect_stderr(io.StringIO()):
        P.print_backlog("", "")
    return b.getvalue().split()
check("the burn skips a puzzle waiting on its re-read", ["times-18750"], backlog())

# The re-read lands and reads the same clues: the puzzle is the burn's again,
# and failing on them again asks for nothing.
ledger("2099-01-01T00:00:00+00:00")
check("the re-read closes the request", [], q.open_requests())
check("then the burn takes it again", ["times-18750", pid], backlog())
by_hand_file = q.BY_HAND
q.BY_HAND = tmp / "by_hand.json"
q.BY_HAND.write_text(json.dumps({pid: "clues being corrected"}))
check("the burn skips a puzzle whose clues are being corrected by hand", ["times-18750"], backlog())
q.BY_HAND = by_hand_file
check("and the same clues ask no second re-read", None, q.request_reread(puzzle, clues, ["printedClue"]))
other = [(e, t + " x") for e, t in clues]
check("a re-read that changed the clues may ask again", True, bool(q.request_reread(puzzle, other, ["printedClue"])))

# A hint due a redo waits for the re-read only when its own clue is in doubt: the redo writes no
# other (12-05: 16 redos pinned to go first were left out over another clue of their puzzle).
import clue_cutoff
AC.sharded_table.DATA = data
SHARD_PATH.write_text(json.dumps({f"{pid}/1-across": ["shown", "printed", "OCR misread: test"]}))
cut = clue_cutoff.suspects
clue_cutoff.suspects = lambda puzzle: {"2-down": "garbled"}
spliced = clue_cutoff.spliced_lights
clue_cutoff.spliced_lights = lambda puzzle: {"5-down": "a neighbour's words"}
check("the lights in doubt, not one a row corrects", {"2-down", "5-down"}, P.misread_lights({"id": pid}))
clue_cutoff.spliced_lights = spliced
splice, dead = {"*": clue_cutoff.SPLICE + "5-down"}, {"*": "2026-11-03 reread left it unmended"}
check("what a doubted clue holds: a splice all but a redo of another clue, a page past mending everything",
      [True, False, True, True, False, True],
      [P.cut_holds(splice, True, False), P.cut_holds(splice, True, True), P.cut_holds(dead, True, True),
       P.cut_holds({"1-across": "x"}, False, False), P.cut_holds({"1-across": "x"}, True, False), P.cut_holds(dead, True, False)])
clue_cutoff.suspects = cut
redo = tmp / "redo.json"
redo.write_text(json.dumps({"id": pid, "entries": [
    {"number": 1, "direction": "across"}, {"number": 3, "direction": "across", "group": ["3-across", "1-across"]},
    {"number": 4, "direction": "across"}]}))
shape_queue.puzzle_ids = lambda: {pid}
F.puzzle_paths.find_listed = lambda i: redo
def apart(*due, why="printedClue", hinted=False):
    AC.to_write = lambda p, before: list(due)
    return P.redo_apart([{"id": pid, "why": [why]}], [{"id": pid, "annotated": hinted}], lambda p: {"1-across"})
check("a redo of another clue does not wait", {pid}, apart("4-across"))
check("nor one of a fully hinted puzzle on the redo list", {pid}, apart("4-across", hinted=True))
check("a redo of the doubted clue waits", set(), apart("4-across", "1-across"))
check("so does one of a clue linked to it", set(), apart("3-across"))
check("a re-read asked for another reason holds the puzzle", set(), apart("4-across", why="pushConflict"))
# A partly hinted puzzle is no redo: its blank clues alone are due, so it too goes on while another clue is re-read.
shape_queue.puzzle_ids = lambda: set()
check("a partly hinted puzzle with another clue in doubt does not wait", {pid}, apart("4-across"))
check("a partly hinted puzzle whose blank clue is in doubt waits", set(), apart("1-across"))
# A fully hinted puzzle off the redo list cannot be queued, so its file is not read (12-23: ~25,000 of them were, and
# every re-plan ran out its limit).
opened = []
F.puzzle_paths.find_listed = lambda i: opened.append(i) or redo
check("a fully hinted puzzle off the redo list is not judged", set(), apart("4-across", hinted=True))
check("nor its file opened", [], opened)
apart("4-across")
check("a partly hinted one's is", [pid], opened)
# What the burn's queue holds already is not judged again: a re-plan only adds to it (12-23).
opened.clear()
queued = tmp / "queued"
queued.write_text(f"other-1\n{pid}\n")
os.environ["CT_PLAN_QUEUED"] = str(queued)
check("the ids queued already are read off their file", {"other-1", pid}, P.queued_already())
del os.environ["CT_PLAN_QUEUED"]
check("none at a burn's start", set(), P.queued_already())
P.redo_apart([{"id": pid, "why": ["printedClue"]}], [{"id": pid, "annotated": False}], known={pid})
check("and a queued puzzle's file is not opened again", [], opened)
AC.to_write = lambda p, before: None
check("a puzzle with no hint yet takes the whole run and waits", set(),
      P.redo_apart([{"id": pid, "why": ["printedClue"]}], [{"id": pid, "annotated": False}], lambda p: {"1-across"}))
if fails:
    print("test_scan_reread: failed")
    sys.exit(1)
print("test_scan_reread: all passed")
