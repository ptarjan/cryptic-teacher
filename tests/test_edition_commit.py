#!/usr/bin/env python3
# Does a read unit the edition queue prepared (tools/edition_commit.py)
# write what the desktop decided and append the edition's row, loading no
# tree module past its MODULES as it commits; hand a title the desktop left
# undecided, a desktop gone LONG_GONE, or an edition read since it was
# prepared to the whole unit; retry a desktop lost mid-read and end deferred; and is ocr_remote's code hash kept only for the commit it
# was made from?
#
#     python3 tests/test_edition_commit.py
#
# No ssh, no OCR: temp dirs only.
import atexit
import os

# The desktop the code reaches is a fake one: the real addresses live in an untracked local config.
os.environ.update(CT_LOCAL_CONFIG="/nonexistent", CT_DESKTOP_USER="tester", CT_VLM_PORT="8000",
                  CT_DESKTOP_ADDRESSES="192.0.2.198 192.0.2.180 100.64.0.15", CT_DESKTOP_HOME="C:\\Users\\tester\\ocrw")
import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
os.chdir(REPO / "tools")
import _path  # puts tools/ on sys.path
tmp = Path(tempfile.mkdtemp())
atexit.register(shutil.rmtree, tmp, ignore_errors=True)
os.environ['DESKTOP_HOSTS_STATIC'] = '1'
os.environ['OCR_REMOTE'] = 'nohost'
import copy
import json
import edition_commit as ec
ec.load()
loaded = set(sys.modules)
import fetch_puzzle, ocr_remote, scan_queue, vlm_reader

fails = 0
def check(what, want, got):
    global fails
    if want == got:
        print(f"ok   {what}")
    else:
        fails += 1
        print(f"FAIL {what}: expected {want!r}, got {got!r}")

corpus = tmp / "corpus"
corpus.mkdir()
fetch_puzzle.puzzle_path = lambda series, n: corpus / f"times-{n}.json"
held = json.loads((Path("..") / "tests/fixtures/live-times-18184.json").read_text())  # a frozen copy of times-18184
ledger = tmp / "filed.jsonl"
ledger.write_text(json.dumps({"edition": "other/1"}) + "\n")
found = {"puzzles": [{"number": 18184, "leaf": 3}], "solutions": []}
ctx = {"rel": "Item/1990-01-06", "ledger": str(ledger), "ledgerSize": ledger.stat().st_size, "series": "times",
       "puzzles": None, "source": str(tmp / "src"), "crops": str(tmp / "crops"), "found": found,
       "filesHash": "fh", "solutionsSeen": [], "scanKey": "sk", "solutionKey": "solk", "vlmVersion": "v1", "reprints": ""}

class Desktop:
    def __init__(self, answer):
        self.answer, self.sent = answer, None
    def edition(self, head, tar):
        self.sent = head
        import io, tarfile
        buf = io.BytesIO()
        tarfile.open(fileobj=buf, mode="w").close()
        return self.answer, buf.getvalue()

real_session = ocr_remote.session
execs = []
class Became(Exception):
    pass
def whole_unit(spec, why, env=None):
    execs.append((why, sorted(env or {})))
    raise Became
ec.whole_unit = whole_unit
vlm_reader.reachable = lambda: True

def run(answer, size=None):
    path = tmp / "x.brief"
    ec.save_brief(path, {"edition": ctx["rel"]}, b"tar", {**ctx, "ledgerSize": size or ledger.stat().st_size})
    desk = Desktop(answer)
    ocr_remote.session = lambda final=True: desk
    execs.clear()
    try:
        rc = ec.main({"unit": {"kind": "read", "paper": "times", "rel": ctx["rel"]}, "brief": str(path)})
    except Became:
        rc = "whole"
    return rc, desk, path.exists()

decided = [[{"number": 18184, "id": "times-18184"}, [[None, held], [["held", 18184], held]]]]
rc, desk, left = run({"results": [], "vlm": True, "decided": decided})
row = json.loads(ledger.read_text().splitlines()[-1])
check("the desktop's writes are made and the brief removed", (0, True, True, False),
      (rc, (corpus / "times-18184.json").exists(), (tmp / "src" / "times-18184.json").exists(), left))
check("the row is the read's, with the VLM it was read with",
      {"edition": ctx["rel"], "inputs": "fh", "scan": found, "filesHash": "fh", "scanKey": "sk", "solutionKey": "solk",
       "solutionsSeen": [], "verdicts": [{"number": 18184, "id": "times-18184", "wrote": True, "newWhole": True}], "vlm": "v1"},
      {k: v for k, v in row.items() if k != "readAt"})
check("this process's VLM answer goes in the request", True, desk.sent["vlm"])
only = {"v": 1, "scanKey": "sk", "filesHash": "fh", "scan": {"solutions": [{"number": 25814}]}, "at": "2026-10-26"}
check("a host's reread keeps its solutions-only read (the headings only it found); a row with none gets none",
      (only, False), (ec.row("r", "h", found, "fh", "sk", [], [], "v1", "solk", only)["solOnly"],
                      "solOnly" in ec.row("r", "h", found, "fh", "sk", [], [], "v1", "solk")))
tools = Path(".").resolve()
late = sorted(m for m in set(sys.modules) - loaded
              if Path(getattr(sys.modules[m], "__file__", None) or "/").resolve().parent == tools)
check("a commit loads no tree module past MODULES (they load under the code lock)", [], late)
import ocr_clues
check("nor the clue LM, for clues with no word printed twice (~3s a unit)", None, ocr_clues._LM)
check("a doubled word still asks it", ([("composer", "a word doubled")], True),
      (ocr_clues.stray("Plan composer composer here (5)"),
       ocr_clues._LM is not None or "composer composer" in ocr_clues._PAIR_MEMO))  # the pair was asked, off the file or the table

rc, _, _ = run({"results": [[{"number": 18184}, held]], "vlm": False, "decided": None})
check("a title the desktop could not decide goes to the whole unit, the answer passed",
      ("whole", ["CT_EDITION_ANSWER"]), (rc, execs[0][1]))
answer = json.loads(Path(tmp / "x.brief.answer").read_text())
check("the answer passed is the desktop's readings", (ctx["rel"], [[{"number": 18184}, held]]),
      (answer["edition"], answer["results"]))
os.environ["CT_EDITION_ANSWER"] = str(tmp / "x.brief.answer")
ed = tmp / "Item" / "1990-01-06"
check("the whole unit takes that answer as read there, once", (([({"number": 18184}, held)], False, None), False),
      (ocr_remote.edition(ed, found, {}), (tmp / "x.brief.answer").exists()))

# A desktop lost mid-read (its session reset): opened again and the read
# made there, BACKOFF apart; its tries spent, the unit ends deferred, and
# reads here only once the desktop has answered no one for LONG_GONE.
import time
ocr_remote.session = real_session
ocr_remote.desktop_busy.busy = lambda hosts: None
ocr_remote.SEEN = tmp / "seen"
naps = []
ocr_remote.time.sleep = naps.append
class Dropping(Desktop):
    host = "nohost"
    tries = 0
    def __init__(self, answer, drops):
        super().__init__(answer)
        self.drops = drops
    def edition(self, head, tar):
        Dropping.tries += 1
        if Dropping.tries <= self.drops:
            raise ocr_remote.Unavailable("ssh exited (255): Connection to nohost closed by remote host.")
        return super().edition(head, tar)
    def close(self):
        pass

def lost_run(drops, defer, seen_ago, off=False):
    Dropping.tries = 0
    naps.clear()
    execs.clear()
    ocr_remote.connect = lambda: None if off else Dropping({"results": [], "vlm": True, "decided": []}, drops)
    ocr_remote._state().update(pid=os.getpid(), session=None, retry=0.0)
    ocr_remote.SEEN.touch()
    os.utime(ocr_remote.SEEN, (time.time() - seen_ago,) * 2)
    os.environ.pop(ocr_remote.DEFER, None)
    if defer:
        os.environ[ocr_remote.DEFER] = "1"
    path = tmp / "z.brief"
    ec.save_brief(path, {"edition": ctx["rel"]}, b"tar", {**ctx, "ledgerSize": ledger.stat().st_size})
    try:
        rc = ec.main({"unit": {"kind": "read", "paper": "times", "rel": ctx["rel"]}, "brief": str(path)})
    except Became:
        rc = "whole"
    except ocr_remote.DesktopLost:
        rc = "deferred"
    return rc, Dropping.tries, list(naps)

check("lost twice mid-read, then answering: the read is made there, no whole unit",
      (0, 3, [10, 30], []), (*lost_run(2, True, 0), execs))
check("lost on every try in a deferring unit: it ends deferred, BACKOFF apart, nothing read here",
      ("deferred", 4, [10, 30, 90], []), (*lost_run(99, True, 0), execs))
check("a desktop off, but answering within LONG_GONE: deferred after BACKOFF, nothing read here",
      ("deferred", 0, [10, 30, 90], []), (*lost_run(0, True, 60, off=True), execs))
check("a desktop off past LONG_GONE: the whole unit reads here",
      ("whole", [10, 30, 90], ("the desktop is not reading", ["OCR_REMOTE"])),
      (*lost_run(0, True, ocr_remote.LONG_GONE + 60, off=True)[::2], execs[-1]))
check("a session that opens is the desktop answering: lost on every read, it still defers",
      ("deferred", 4), lost_run(99, True, ocr_remote.LONG_GONE + 60)[:2])
check("lost on every try in a process that does not defer: read here, the desktop held off RETRY",
      ("whole", 4, True), (*lost_run(99, False, 0)[:2], ocr_remote._state()["retry"] > time.monotonic() + 500))
check("an answer from the desktop marks it seen", True,
      (lost_run(0, True, 3600)[0], time.time() - ocr_remote.SEEN.stat().st_mtime < 60)[1])
os.environ.pop(ocr_remote.DEFER, None)
check("the desktop's hosts become every address it may be at, LAN before tailnet (unprobed: the json's order), then the rest",
      ["tester@192.0.2.198", "tester@192.0.2.180", "tester@100.64.0.15", "box"],
      ocr_remote.by_path(["tester@100.64.0.15", "tester@192.0.2.180", "box"]))
check("other hosts alone: LAN before tailnet", ["box", "me@100.64.0.9"], ocr_remote.by_path(["me@100.64.0.9", "box"]))

size = ledger.stat().st_size
scan_queue.append(ledger, [{"edition": ctx["rel"], "inputs": "x"}])
rc, _, _ = run({"results": [], "vlm": True, "decided": []}, size=size)
check("an edition read since it was prepared goes to the whole unit",
      ("whole", "its ledger row moved since it was prepared"), (rc, execs[0][0]))
check("rows of other editions since do not", False, ec.read_since(ledger, ledger.stat().st_size, ctx["rel"]))
check("a ledger that shrank (compacted) does", True, ec.read_since(ledger, size + 10**6, ctx["rel"]))

# ocr_remote.kept: made once per key, kept nowhere without one, and not kept
# when the key moved while it was made (the tree moved mid-hash).
ocr_remote.KEPT = tmp / "kept"
calls = []
def compute():
    calls.append(1)
    return len(calls)
check("kept: made once for a key", (1, 1), (ocr_remote.kept("t", lambda: "k1", compute),
                                             ocr_remote.kept("t", lambda: "k1", compute)))
check("kept: made afresh without a key", (2, 3), (ocr_remote.kept("t", lambda: None, compute),
                                                  ocr_remote.kept("t", lambda: None, compute)))
keys = iter(["k2", "k3"])
ocr_remote.kept("t", lambda: next(keys), compute)
check("kept: nothing kept when the key moved meanwhile", False, (ocr_remote.KEPT / "t-k2.json").exists())
# full_row: an answers-only (or held-whole) last row is asked as of its last full read, carried by the row.
full = {"edition": "E/1", "readAt": "2026-11-11T09:48:26+00:00",
        "verdicts": [{"number": 7, "leaf": 0, "complete": False, "readings": ["ch", "en5"], "answered": {"1-down": "X" * 900}}]}
carry = ec.full_read_of(full)
check("full_read_of: a full row's readAt", "2026-11-11T09:48:26+00:00", carry["readAt"])
check("full_read_of: keeps scalar fields, drops big nested", (7, False, False),
      (carry["verdicts"][0]["number"], carry["verdicts"][0]["complete"], "answered" in carry["verdicts"][0]))
held = ec.row("E/1", "k", {}, "f", "s", [], [{"number": 7, "answersOnly": True}], None, None, None, carry)
check("row: an answers-only row carries fullRead", carry, held.get("fullRead"))
check("row: a full row carries none", False, "fullRead" in ec.row("E/1", "k", {}, "f", "s", [], [{"number": 7}], None, None, None, carry))
check("full_read_of: an answers-only prev passes its carry on", carry, ec.full_read_of(held))
check("full_row: readAt and verdicts of the full read", ("2026-11-11T09:48:26+00:00", False),
      (ec.full_row(held)["readAt"], ec.full_row(held)["verdicts"][0]["complete"]))
check("full_row: a full row is itself", full, ec.full_row(full))
whole = {**held, "verdicts": [{"number": 7, "heldWhole": True}]}
check("full_row: a held-whole row too", "2026-11-11T09:48:26+00:00", ec.full_row(whole)["readAt"])
bare = {"edition": "E/none", "readAt": "2026-12-02T20:55:45+00:00", "verdicts": [{"number": 7, "answersOnly": True}]}
check("full_row: no carry, no file entry: itself", bare, ec.full_row(bare))
ec._carried_file.cache_clear()
ec._carried_file = lambda: {"E/none": {"readAt": "2026-11-11T00:00:00+00:00", "rowAt": bare["readAt"],
                                                   "verdicts": [{"number": 7}]}}
check("full_row: the file's record stands for its own row", "2026-11-11T00:00:00+00:00", ec.full_row(bare)["readAt"])
check("full_row: not for a later row", "2026-12-05T00:00:00+00:00",
      ec.full_row({**bare, "readAt": "2026-12-05T00:00:00+00:00"})["readAt"])
sys.exit(1 if fails else 0)
