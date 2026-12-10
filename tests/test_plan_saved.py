#!/usr/bin/env python3
# Does each paper's saved plan (tools/plan_saved.py) stand exactly while nothing it is made of moved: same code, same
# request, under MAX_AGE, the stamp the same or moved only by the queue's own ledger rows / sister ledgers / held folders
# (the rows appended since take their editions' units out); and is every failure to read or write a plain miss?
#
#     python3 tests/test_plan_saved.py
#
# A fake HOME and a fake tools tree under a temp dir; nothing outside it is touched.
import json
import os
import sys
import tempfile
import time
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
os.chdir(TOOLS)
import _path  # puts tools/ on sys.path
tmp = Path(tempfile.mkdtemp())
os.environ["HOME"] = str(tmp / "home")
os.environ.pop("CT_PLAN_SAVED", None)

import plan_saved

fails = 0
def check(what, want, got):
    global fails
    if want == got:
        print(f"ok   {what}")
    else:
        fails += 1
        print(f"FAIL {what}: expected {want!r}, got {got!r}")

# --- code identity: the planner's own files, not the rest of tools/
fake = tmp / "tools"
(fake / "reasons").mkdir(parents=True)
(fake / "file_archive_org_puzzles.py").write_text("import helper\nimport fetch_thing\nimport json\n\ndef plan(): pass\n")
(fake / "fix_reasons.py").write_text("X = 1\n")
(fake / "helper.py").write_text("from deep import y\n")
(fake / "deep.py").write_text("y = 1\n")
(fake / "fetch_thing.py").write_text("z = 1\n")
(fake / "edition_queue.py").write_text("import file_archive_org_puzzles\n")
(fake / "unrelated.py").write_text("u = 1\n")
(fake / "reasons" / "20261201_0000_a.py").write_text("A = 1\n")
base = plan_saved.code_identity(fake)
check("identity is stable", base, plan_saved.code_identity(fake))
names = [p.name for p in plan_saved.code_files(fake)]
check("the closure is fa, its top-level imports (not the fetchers), the registry and the reasons",
      ["deep.py", "file_archive_org_puzzles.py", "fix_reasons.py", "helper.py", "20261201_0000_a.py"], sorted(names, key=lambda n: (n[0].isdigit(), n)))
(fake / "unrelated.py").write_text("u = 2\n")
(fake / "edition_queue.py").write_text("import file_archive_org_puzzles\nq = 2\n")
(fake / "fetch_thing.py").write_text("z = 2\n")
check("an unrelated tool, the queue itself and a fetcher do not move it", base, plan_saved.code_identity(fake))
(fake / "reasons" / "20261202_0000_b.py").write_text("B = 1\n")
moved = plan_saved.code_identity(fake)
check("a new reason moves it", True, moved != base)
(fake / "deep.py").write_text("y = 2\n")
check("a transitive import moves it", True, plan_saved.code_identity(fake) != moved)

# --- save / reuse
ledger = tmp / "filed.jsonl"
def row(ed, n=0, read=None):
    return json.dumps({"edition": ed, "n": n, **({"readAt": read} if read else {})}) + "\n"
ledger.write_text(row("item/a") + row("item/b"))
def stamp_of(held=1, manifests=("m",), keys="k"):
    st = ledger.stat()
    return ((st.st_mtime_ns, st.st_size), ("sister",), manifests, held, (("folder", 1),), keys, "sol", "vlm", None, frozenset(), None)
scans = [{"kind": "scan", "rel": "item/a"}, {"kind": "scan", "rel": "item/c"}]
reads = [{"kind": "read", "rel": "item/a"}, {"kind": "read", "rel": "item/b"}, {"kind": "read", "rel": "item/c"}]
CODE = "code-1"
dirs = ["d1", "d2"]
st0 = stamp_of()
check("nothing saved: a miss", None, plan_saved.reuse("p", tmp, None, (), st0, code=CODE))
check("saved", True, plan_saved.save("p", tmp, None, (), st0, ledger, scans, reads, dirs, code=CODE))
check("no half-written file is left", [], [p.name for p in plan_saved.dir_().iterdir() if p.name.startswith(".plan.")])
got = plan_saved.reuse("p", tmp, None, (), st0, code=CODE)
check("the same stamp gives the plan back whole", (scans, reads, dirs), got[:3] if got else None)
check("the held listing version alone (per process) does not matter", True,
      plan_saved.reuse("p", tmp, None, (), stamp_of(held=7), code=CODE) is not None)
check("another code identity: a miss", None, plan_saved.reuse("p", tmp, None, (), st0, code="code-2"))
check("another paper: a miss", None, plan_saved.reuse("q", tmp, None, (), st0, code=CODE))
check("another request (reread): a miss", None, plan_saved.reuse("p", tmp, "2026-01-01", (), st0, code=CODE))
check("another request (asked): a miss", None, plan_saved.reuse("p", tmp, None, ("item/a",), st0, code=CODE))
check("another cache: a miss", None, plan_saved.reuse("p", tmp / "x", None, (), st0, code=CODE))
check("a moved manifest: a miss", None, plan_saved.reuse("p", tmp, None, (), stamp_of(manifests=("m2",)), code=CODE))
check("a moved scan key: a miss", None, plan_saved.reuse("p", tmp, None, (), stamp_of(keys="k2"), code=CODE))
check("no stamp now (off the media disk): a miss", None, plan_saved.reuse("p", tmp, None, (), None, code=CODE))
check("too old: a miss", None, plan_saved.reuse("p", tmp, None, (), st0, now=time.time() + plan_saved.MAX_AGE + 5, code=CODE))
check("a clock gone back: a miss", None, plan_saved.reuse("p", tmp, None, (), st0, now=time.time() - 3600, code=CODE))

# --- the ledger moved by the queue's own rows: their editions' units are left out
with open(ledger, "a") as f:
    f.write(row("item/b", 1, read="2999-01-01T00:00:00+00:00"))
    f.write(row("item/c", 1, read="2020-01-01T00:00:00+00:00"))  # scanned since, its last read older
    f.write(row("item/zzz", 1))
st1 = stamp_of()
got = plan_saved.reuse("p", tmp, None, (), st1, code=CODE)
check("rows appended since: the edition read is out, the one only scanned keeps its read and loses its scan",
      (["item/a"], ["item/a", "item/c"]), ([s["rel"] for s in got[0]], [r["rel"] for r in got[1]]) if got else None)
check("... and the note says so", True, bool(got) and "left out" in got[3])
check("... the saved scans are not changed in place", 2, len(scans))
check("a folder move with the ledger's: still taken", True,
      plan_saved.reuse("p", tmp, None, (), st1[:4] + ((("folder", 2),),) + st1[5:], code=CODE) is not None)
# a shorter / rewritten ledger is not the file the plan saw
ledger.write_text(row("item/a"))
check("a ledger shorter than the plan saw: a miss", None, plan_saved.reuse("p", tmp, None, (), stamp_of(), code=CODE))
ledger.write_text("x" * 5000 + row("item/b") + row("item/c") + "\n" * 3)
check("a ledger rewritten (its end is not the plan's): a miss", None, plan_saved.reuse("p", tmp, None, (), stamp_of(), code=CODE))

# --- every failure is a plain miss
(plan_saved.dir_() / "p.pickle").write_bytes(b"not a pickle")
check("a corrupt file: a miss", None, plan_saved.reuse("p", tmp, None, (), st0, code=CODE))
check("a corrupt file: load gives None", None, plan_saved.load("p"))
os.environ["CT_PLAN_SAVED"] = "0"
check("kill switch: nothing saved", False, plan_saved.save("k", tmp, None, (), st0, ledger, scans, reads, dirs, code=CODE))
plan_saved.dir_().joinpath("k.pickle").write_bytes(b"")
os.environ.pop("CT_PLAN_SAVED")
ledger.write_text(row("item/a") + row("item/b"))
st2 = stamp_of()
plan_saved.save("p", tmp, None, (), st2, ledger, scans, reads, dirs, code=CODE)
os.environ["CT_PLAN_SAVED"] = "0"
check("kill switch: nothing reused", None, plan_saved.reuse("p", tmp, None, (), st2, code=CODE))
os.environ.pop("CT_PLAN_SAVED")
check("no stamp: not saved", False, plan_saved.save("n", tmp, None, (), None, ledger, scans, reads, dirs, code=CODE))
(tmp / "home" / ".cache" / "corpus_queue" / "plan_paper").chmod(0o500)
if os.access(plan_saved.dir_(), os.W_OK):
    print("skip an unwritable dir (running as a user that can write anyway)")
else:
    check("an unwritable dir: save says no, nothing raised", False, plan_saved.save("w", tmp, None, (), st2, ledger, scans, reads, dirs, code=CODE))
(tmp / "home" / ".cache" / "corpus_queue" / "plan_paper").chmod(0o700)
check("an unpicklable plan: save says no", False, plan_saved.save("u", tmp, None, (), st2, ledger, [lambda: 1], reads, dirs, code=CODE))
check("... and left no file", False, (plan_saved.dir_() / "u.pickle").exists())

# --- the asked set moved by the queue's own reads: the same plan with those units out
def asked_stamp(asked):
    s = stamp_of()
    return s[:9] + (frozenset(asked),) + s[10:]
reads2 = [{"kind": "read", "rel": "item/a", "reason": "annotation asked"}, {"kind": "read", "rel": "item/b", "reason": "never read"},
          {"kind": "read", "rel": "item/c", "reason": "refused x before its fix"}]
def fresh(asked):
    ledger.write_text(row("item/a") + row("item/b") + row("item/c"))
    return plan_saved.save("ask", tmp, None, asked, asked_stamp(asked), ledger, scans, reads2, dirs, code=CODE)
check("asked: saved", True, fresh(("item/a",)))
got = plan_saved.reuse("ask", tmp, None, ("item/a",), asked_stamp(("item/a",)), code=CODE)
check("the same asked set: whole", 3, len(got[1]) if got else None)
check("... and nothing to explain", "", plan_saved.why_not())
check("an asked edition gone from the set with no read since: a miss", None,
      plan_saved.reuse("ask", tmp, None, (), asked_stamp(()), code=CODE))
check("... and the log can say why", True, "item/a" in plan_saved.why_not() and "no read since" in plan_saved.why_not())
with open(ledger, "a") as f:
    f.write(row("item/a", 1, read="2999-01-01T00:00:00+00:00"))
got = plan_saved.reuse("ask", tmp, None, (), asked_stamp(()), code=CODE)
check("an asked edition read since leaves the set: taken, its unit out", ["item/b", "item/c"], [r["rel"] for r in got[1]] if got else None)
check("... the note says so", True, bool(got) and "asked set moved" in got[3])
check("... a stamp whose asked part is not the set given: a miss", None,
      plan_saved.reuse("ask", tmp, None, (), asked_stamp(("item/a",)), code=CODE))
fresh(("item/a",))
got = plan_saved.reuse("ask", tmp, None, ("item/a", "item/b"), asked_stamp(("item/a", "item/b")), code=CODE)
check("a first read newly asked changes nothing: taken whole", 3, len(got[1]) if got else None)
check("a newly asked edition planned for another reason: a miss", None,
      plan_saved.reuse("ask", tmp, None, ("item/a", "item/c"), asked_stamp(("item/a", "item/c")), code=CODE))
check("... and the log says which", True, "item/c" in plan_saved.why_not())
check("a newly asked edition not planned at all: a miss", None,
      plan_saved.reuse("ask", tmp, None, ("item/a", "item/zz"), asked_stamp(("item/a", "item/zz")), code=CODE))
with open(ledger, "a") as f:
    f.write(row("item/b", 1, read="2999-01-01T00:00:00+00:00"))
check("a first read newly asked but read since: a miss", None,
      plan_saved.reuse("ask", tmp, None, ("item/a", "item/b"), asked_stamp(("item/a", "item/b")), code=CODE))
check("another stamp part moving with the asked set: a miss", None,
      plan_saved.reuse("ask", tmp, None, (), asked_stamp(())[:6] + ("k2",) + asked_stamp(())[7:], code=CODE))
check("a refusal for no saved file is told too", "none saved", (plan_saved.reuse("nothing", tmp, None, (), st0, code=CODE), plan_saved.why_not())[1])

print("test_plan_saved: " + ("failed" if fails else "all passed"))
sys.exit(1 if fails else 0)
