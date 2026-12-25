#!/usr/bin/env python3
# Pages the laptop warmed (tools/warm_first.py, tools/edition_queue.warmed_forward): is a page warmed once its done and pending
# files name it for the current readKey; does it leave when the readKey moves, or once a read of it starts; does the set cost only a
# stat while nothing changed; and does the order put the warmed fix rereads of other papers ahead of the other fix rereads and
# move nothing else (the never-read pages, the solution reads, the named papers' units keep their places)?
#
#     python3 tests/test_warm_first.py
#
# Temp dirs and stand-ins only: no OCR, no model, no laptop.
import atexit
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

os.environ.update(CT_LOCAL_CONFIG="/nonexistent", CT_DESKTOP_USER="tester", CT_VLM_PORT="8000",
                  CT_DESKTOP_ADDRESSES="192.0.2.198 100.64.0.15", CT_DESKTOP_HOME="C:\\Users\\tester\\ocrw")
os.environ["CT_NEWEST_FIRST"] = "times"
REPO = Path(__file__).resolve().parent.parent
os.chdir(REPO / "tools")
import _path  # puts tools/ on sys.path
tmp = Path(tempfile.mkdtemp(prefix="warm_first_test_"))
atexit.register(shutil.rmtree, tmp, ignore_errors=True)
os.environ["HOME"] = str(tmp)
os.environ["CT_LAPTOP_STATE"] = str(tmp / "state")
os.environ["CT_WARM_STARTED"] = str(tmp / "started.json")
import edition_queue as eq
import warm_first as wf

fails = 0


def check(what, want, got):
    global fails
    if want == got:
        print(f"ok   {what}")
    else:
        fails += 1
        print(f"FAIL {what}: expected {want!r}, got {got!r}")


KEY = ["aaaaaa1111111111"]
wf.READ_KEY[0] = lambda: KEY[0]
state = tmp / "state"
(state / "done").mkdir(parents=True)
(state / "pending").mkdir()


def warm(paper, rel, key, at=1000.0, outcome="warmed"):
    name = f"warm_{rel.replace('/', '_')}_{key[:6]}.json"
    (state / "pending" / name).write_text(json.dumps({"key": name[:-5], "kind": "warm", "paper": paper, "rel": rel, "expect": {"readKey": key}}))
    (state / "done" / name).write_text(json.dumps({"outcome": outcome, "at": at}))


def refresh():
    wf._KEY["at"] = -1e9
    wf.current_key(wait=True)
    return wf.warmed()


check("no state: nothing warmed", frozenset(), refresh())
warm("ft", "E/1", KEY[0])
warm("ft", "E/2", "bbbbbb2222222222")
warm("ft", "E/3", KEY[0], outcome="refused")
check("a warmed page of the current readKey is named; another readKey and another outcome are not", frozenset({("ft", "E/1")}), refresh())
v = wf.version()
refresh()
check("the same files: the answer and its version stand", v, wf.version())
KEY[0] = "cccccc3333333333"
check("the code moved: the page leaves", frozenset(), refresh())
KEY[0] = "aaaaaa1111111111"
check("... and is back with the code that warmed it", frozenset({("ft", "E/1")}), refresh())
check("note_started: a page not warmed touches no file", (False, False), (wf.note_started({"kind": "read", "paper": "ft", "rel": "E/9"}), (tmp / "started.json").exists()))
check("note_started: a warmed read is recorded", True, wf.note_started({"kind": "read", "paper": "ft", "rel": "E/1"}))
check("... and leaves the set", frozenset(), refresh())
KEY[0] = "dddddd4444444444"  # new code, the page warmed again (a new file: the key is in its name)
warm("ft", "E/1", KEY[0], at=wf.time.time() + 5)
check("... a later warm result (after its start) brings it back", frozenset({("ft", "E/1")}), refresh())

# The order: warmed fix rereads of other papers go to the place of the first other fix reread, in their order.
# R: the newest reason of the last tier; the list's newest may be a solution reread, which leads by its tier and is not moved.
R = next(r for r in reversed(eq.UNFILED_FIRST) if eq.urgency_tier({"kind": "read", "paper": "ft", "rel": "f1", "reason": r}) == 4)


def u(rel, paper="ft", reason=R, kind="read", rank=2):
    return {"kind": kind, "paper": paper, "rel": rel, "reason": reason, "rank": rank, "needs": [], "date": "1970-01-01"}


plan = [u("t1", "times"), u("n1", "telegraph", "never read", rank=1), u("f1"), u("f2", "galesundaytimes"), u("s1", "ft", "never read", kind="scan"),
        u("n2", "ft", "never read", rank=1), u("w1"), u("f3"), u("w2", "galesundaytimes"), u("tw", "times"), u("w3", "ft", "never read", rank=1)]
warmed = frozenset({("ft", "w1"), ("galesundaytimes", "w2"), ("times", "tw"), ("ft", "w3")})
got = eq.warmed_forward(plan, warmed)
rels = [x["rel"] for x in got]
check("warmed fix rereads lead the other fix rereads, in their order; the rest keep theirs",
      ["t1", "n1", "w1", "w2", "f1", "f2", "s1", "n2", "f3", "tw", "w3"], rels)
check("... a named paper's unit and a never-read page are not moved though warmed", (rels.index("tw"), rels.index("w3")), (9, 10))
check("no warmed page: the very list", True, eq.warmed_forward(plan, frozenset()) is plan)
check("the order stands when applied again", rels, [x["rel"] for x in eq.warmed_forward(got, warmed)])
check("a warmed page already first stays", [x["rel"] for x in got[:3]], [x["rel"] for x in eq.warmed_forward(got[:3], warmed)])

sys.exit(1 if fails else 0)
