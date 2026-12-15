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

# --- the narrower identity: the definitions a plan reaches, the reasons' files, fa's module-level statements
import code_reach
real = code_reach.TOOLS, code_reach.STORE
reach_tools = tmp / "reach_tools"
(reach_tools / "reasons").mkdir(parents=True)
code_reach.TOOLS, code_reach.STORE = reach_tools, tmp / "reach_store"
FA_TEXT = ("import helper\nimport fix_reasons\n\nLIMIT = 3\nUNUSED = 1\n\n"
           "def plan(paper):\n    return helper.rank(paper) + LIMIT + fix_reasons.due(paper)\n\n"
           "def read_page(x):\n    return x + 1\n\n"
           "def reason_helper(row):\n    return 1\n\n"
           "def reason_unused():\n    return 2\n\n"
           "if LIMIT:\n    LATE = 2\n")
REASON_TEXT = ("import file_archive_org_puzzles as fa\nfrom fix_reasons import Reason\n\n"
               "def due(row):\n    return fa.reason_helper(row)\n\nREASON = Reason('a', rank=1, due=due)\n")
def put(rel, text):
    (reach_tools / rel).write_text(text)
put("file_archive_org_puzzles.py", FA_TEXT)
put("helper.py", "def rank(p):\n    return 1\n\ndef other():\n    return 2\n")
put("fix_reasons.py", "def due(p):\n    return 0\n")
put("edition_queue.py", "import file_archive_org_puzzles\n")
put("reasons/20261201_0000_a.py", REASON_TEXT)
r0 = plan_saved.reach_identity(reach_tools)
check("the reach identity is stable and is not the files'", (True, True), (r0 == plan_saved.reach_identity(reach_tools), r0 != plan_saved.files_identity(reach_tools)))
check("code_identity is the reach identity for code_reach's own tree", r0, plan_saved.code_identity(reach_tools))
check("... and the files' for another tree (the fake one above)", plan_saved.files_identity(fake), plan_saved.code_identity(fake))
def moved(rel, old, new):
    """Whether replacing `old` by `new` in file `rel` (fa by default) moves the reach identity; the file is put back."""
    path = reach_tools / rel
    before = path.read_text()
    assert old in before, (rel, old)
    path.write_text(before.replace(old, new))
    try:
        return plan_saved.reach_identity(reach_tools) != r0
    finally:
        path.write_text(before)
FA = "file_archive_org_puzzles.py"
check("an edit of a reader function the plan does not reach moves nothing", False, moved(FA, "return x + 1", "return x + 2"))
check("... nor of a constant it does not name", False, moved(FA, "UNUSED = 1", "UNUSED = 2"))
check("... nor a comment or a docstring added to a function it does reach", False,
      moved(FA, "def plan(paper):\n", "def plan(paper):\n    '''doc'''\n    # a comment\n"))
check("... nor of a function of another module it does not call", False, moved("helper.py", "return 2", "return 3"))
check("... nor of a reason helper no reason names", False, moved(FA, "def reason_unused():\n    return 2", "def reason_unused():\n    return 3"))
check("an edit of a function the plan reaches moves it", True, moved(FA, "+ LIMIT +", "+ LIMIT + 1 +"))
check("... a constant it names", True, moved(FA, "LIMIT = 3", "LIMIT = 4"))
check("... a function of another module it calls", True, moved("helper.py", "return 1", "return 5"))
check("an edit of what a reason names moves it", True, moved(FA, "def reason_helper(row):\n    return 1", "def reason_helper(row):\n    return 9"))
check("a module-level statement of fa that runs at import moves it", True, moved(FA, "LATE = 2", "LATE = 3"))
check("a reason file's bytes move it", True, moved("reasons/20261201_0000_a.py", "rank=1", "rank=2"))
check("... a new reason file", True, (put("reasons/20261202_0000_b.py", REASON_TEXT.replace("'a'", "'b'")), plan_saved.reach_identity(reach_tools) != r0)[1])
(reach_tools / "reasons" / "20261202_0000_b.py").unlink()
check("... and the tree put back is the same identity", r0, plan_saved.reach_identity(reach_tools))
# --- a reader module a reason takes one name of: its other definitions move nothing (12-15: an edit of gale_jumbo_read or
# ocr_clues, whole files hashed for one name each, replanned every paper for 40 minutes; 5 of the 6 plans since 07:47 were so)
READER = ("TOP = 1\nif TOP:\n    LATE = 2\n\n"
          "def used(x):\n    return inner(x) + 1\n\ndef inner(x):\n    return x\n\n"
          "def unused(x):\n    return x + 5\n\nclass Odd:\n    def dull(self):\n        return 1\n")
def reason_using(stem, text):
    put(f"reasons/{stem}.py", REASON_TEXT.replace("'a'", repr(stem)).replace("return fa.reason_helper(row)", text))
put("reader.py", READER)
reason_using("20261204_0000_d", "return fa.reason_helper(row) + reader.used(row)")
(reach_tools / "reasons" / "20261204_0000_d.py").write_text(
    "import reader\n" + (reach_tools / "reasons" / "20261204_0000_d.py").read_text())
r1 = plan_saved.reach_identity(reach_tools)
check("a reason that calls one function of a reader module: the module's uses are that name", ("used",), plan_saved._module_uses(
    reach_tools, {p.stem for p in reach_tools.glob("*.py")}, {"reader", "fix_reasons"}).get("reader"))
def moved1(rel, old, new):
    path = reach_tools / rel
    before = path.read_text()
    assert old in before, (rel, old)
    path.write_text(before.replace(old, new))
    try:
        return plan_saved.reach_identity(reach_tools) != r1
    finally:
        path.write_text(before)
check("an edit of a function of that module no reason names moves nothing", False, moved1("reader.py", "return x + 5", "return x + 6"))
check("... nor of a class it does not use, nor a comment added to the one used", False,
      moved1("reader.py", "return 1\n", "return 2\n") or moved1("reader.py", "def used(x):\n", "def used(x):\n    # why\n"))
check("... nor a new function added to it", False, moved1("reader.py", "def unused(x):", "def fresh(x):\n    return 0\n\ndef unused(x):"))
check("an edit of the function the reason calls moves it", True, moved1("reader.py", "+ 1\n\ndef inner", "+ 2\n\ndef inner"))
check("... one that function calls", True, moved1("reader.py", "def inner(x):\n    return x", "def inner(x):\n    return x * 2"))
check("... a statement of the module that runs at import", True, moved1("reader.py", "LATE = 2", "LATE = 3"))
check("... a change of the name the reason calls", True, moved1("reasons/20261204_0000_d.py", "reader.used(row)", "reader.unused(row)"))
check("the registry module is hashed whole: a definition no reason names moves it", True,
      moved1("fix_reasons.py", "def due(p):\n    return 0\n", "def due(p):\n    return 0\n\ndef other():\n    return 1\n"))
# the other ways a reason can take a module are doubts: the whole file stands in
for what, text in (("from-import", ("from reader import used\n", "return used(row)")),
                   ("through fa", ("", "return fa.reader.used(row)")),
                   ("module passed on", ("import reader\n", "return len(dir(reader))")),
                   ("module assigned", ("import reader\n", "r = reader\n    return r.used(row)"))):
    (reach_tools / "reasons" / "20261204_0000_d.py").write_text(
        text[0] + REASON_TEXT.replace("'a'", "'d'").replace("return fa.reason_helper(row)", text[1]))
    r1 = plan_saved.reach_identity(reach_tools)
    whole = what in ("module passed on", "module assigned")
    check(f"a reason taking the module {what}: an edit of an unused function " + ("moves it (a doubt)" if whole else "moves nothing"),
          whole, moved1("reader.py", "return x + 5", "return x + 6"))
    check(f"... and an edit of the function used moves it ({what})", True, moved1("reader.py", "+ 1\n\ndef inner", "+ 2\n\ndef inner"))
# a saved plan stands through an edit of a function no reason names, and is made again through any edit a reason does name
reason_using("20261204_0000_d", "return fa.reason_helper(row) + reader.used(row)")
(reach_tools / "reasons" / "20261204_0000_d.py").write_text("import reader\n" + (reach_tools / "reasons" / "20261204_0000_d.py").read_text())
made_with = plan_saved.reach_identity(reach_tools)
check("saved under that identity", True, plan_saved.save("reader-paper", tmp, None, (), st0, ledger, scans, reads, dirs, code=made_with))
def now_with(old, new):
    path = reach_tools / "reader.py"
    before = path.read_text()
    path.write_text(before.replace(old, new))
    try:
        code = plan_saved.reach_identity(reach_tools)
        return plan_saved.reuse("reader-paper", tmp, None, (), st0, code=code), plan_saved.why_not()
    finally:
        path.write_text(before)
got, why = now_with("return x + 5", "return x + 6")
check("an edit of a function of the reader no reason names: the saved plan is taken whole", (scans, reads, dirs), got[:3] if got else (None, why))
got, why = now_with("+ 1\n\ndef inner", "+ 2\n\ndef inner")
check("an edit of the function a reason calls: planned again", (None, True), (got, why.startswith("made by other code")))
# a new reread reason landed with an edit of the reader's unrelated code: the planner's code with the older reasons is what the
# saved plan was made by (so added_reasons can take it, claims() then says whether the new reason selects a row of the paper)
before_ids = plan_saved.reach_identity(reach_tools), sorted(p.stem for p in (reach_tools / "reasons").glob("*.py"))
put("reasons/20261205_0000_e.py", REASON_TEXT.replace("'a'", "'e'").replace("return fa.reason_helper(row)", "return row.get('x') == 1"))
(reach_tools / "reader.py").write_text(READER.replace("return x + 5", "return x + 6"))
check("a new reason beside an edit of the reader's unused code: the old reasons' identity is the saved one", before_ids[0],
      plan_saved.reach_identity(reach_tools, only=set(before_ids[1])))
check("... and the full identity moved (the new reason is in it)", True, plan_saved.reach_identity(reach_tools) != before_ids[0])
(reach_tools / "reader.py").write_text(READER)
(reach_tools / "reasons" / "20261205_0000_e.py").unlink()
reason_using("20261204_0000_d", "return fa.reason_helper(row) + reader.used(row) + 1")
(reach_tools / "reasons" / "20261204_0000_d.py").write_text("import reader\n" + (reach_tools / "reasons" / "20261204_0000_d.py").read_text())
check("a reason file changed (a new reason text for the same pages): planned again", None,
      plan_saved.reuse("reader-paper", tmp, None, (), st0, code=plan_saved.reach_identity(reach_tools)))
(reach_tools / "reasons" / "20261204_0000_d.py").unlink()
(reach_tools / "reader.py").unlink()
check("... and the tree put back is the same identity again", r0, plan_saved.reach_identity(reach_tools))

put("reasons/20261203_0000_c.py", "from file_archive_org_puzzles import *\n")
check("a reason with a star import is a doubt: the files' identity stands in", plan_saved.files_identity(reach_tools), plan_saved.code_identity(reach_tools))
(reach_tools / "reasons" / "20261203_0000_c.py").unlink()
os.environ["CT_PLAN_IDENTITY"] = "files"
check("CT_PLAN_IDENTITY=files: the files' identity", plan_saved.files_identity(reach_tools), plan_saved.code_identity(reach_tools))
os.environ.pop("CT_PLAN_IDENTITY")

# --- a plan made before reasons were added: it stands while none of the new reasons claims a row of the paper
import types
import fix_reasons
put("reasons/20261202_0000_b.py", REASON_TEXT.replace("'a'", "'b'"))
only_a = plan_saved.reach_identity(reach_tools, only={"20261201_0000_a"})
check("only= : the identity the tree had with just the older reason is the one before the new file", r0, only_a)
check("... and not the one with both", True, plan_saved.reach_identity(reach_tools) != only_a)
check("reasons_state names each file's bytes", ["20261201_0000_a", "20261202_0000_b"], sorted(plan_saved.reasons_state(reach_tools)))
old_state, old_mode, old_reach, old_id = plan_saved.state, plan_saved.mode, plan_saved.reach_identity, plan_saved.identity
now_state = {"a": "1", "b": "2"}
plan_saved.state, plan_saved.mode = (lambda: now_state), (lambda: "reach")
plan_saved.identity = lambda: "full-now"
plan_saved.reach_identity = lambda tools=None, only=None: "full-now" if only is None else "saved-code"
rec = {"code": "saved-code", "reasons": {"a": "1"}}
check("a record made without reason b: b is the added one", ["b"], plan_saved.added_reasons(rec))
check("a record with every reason as now: nothing added", None, plan_saved.added_reasons({"code": "saved-code", "reasons": dict(now_state)}))
check("a reason changed since: not additive", None, plan_saved.added_reasons({"code": "saved-code", "reasons": {"a": "9"}}))
check("a reason removed since: not additive", None, plan_saved.added_reasons({"code": "saved-code", "reasons": {"a": "1", "z": "3"}}))
check("a record from before reasons were noted: not additive", None, plan_saved.added_reasons({"code": "saved-code"}))
check("other planner code than the record's (only= identity differs): not additive", None, plan_saved.added_reasons({"code": "other", "reasons": {"a": "1"}}))
plan_saved.reach_identity = lambda tools=None, only=None: "moved-on-disk" if only is None else "saved-code"
check("a tree that moved since this process started: not additive", None, plan_saved.added_reasons(rec))
plan_saved.reach_identity = lambda tools=None, only=None: "full-now" if only is None else "saved-code"
# reuse: the saved plan is taken when the added reasons claim no row, planned afresh when one does
plan_saved.save("addp", tmp, None, (), st2, ledger, scans, reads, dirs, code="saved-code")
rec_now = plan_saved.load("addp"); rec_now["reasons"] = {"a": "1"}; plan_saved._rewrite("addp", rec_now)
claimed = []
def reg(claim_rows):
    return {"b": fix_reasons.Reason("b text", rank=1, due=lambda r: bool(r) and r.get("edition") in claim_rows)}
real_registered = fix_reasons.registered
fix_reasons.registered = lambda: reg({"item/zzz"})
rows_now = lambda: [{}, {"edition": "item/a"}, {"edition": "item/b"}]
got = plan_saved.reuse("addp", tmp, None, (), st2, rows=rows_now)
check("a new reason that claims none of the rows: the saved plan is taken", (scans, reads), got[:2] if got else None)
check("... the note says so", True, bool(got) and "claim none of its rows" in got[3])
check("... and the record is now the new code's, with its reasons", ("full-now", now_state), (lambda r: (r["code"], r["reasons"]))(plan_saved.load("addp")))
plan_saved.save("addq", tmp, None, (), st2, ledger, scans, reads, dirs, code="saved-code")
rec_now = plan_saved.load("addq"); rec_now["reasons"] = {"a": "1"}; plan_saved._rewrite("addq", rec_now)
fix_reasons.registered = lambda: reg({"item/b"})
check("a new reason that claims a row: a miss that says why", (None, True),
      (plan_saved.reuse("addq", tmp, None, (), st2, rows=rows_now), "claim rows of this paper" in plan_saved.why_not()))
check("... and the record is left as it was", "saved-code", plan_saved.load("addq")["code"])
fix_reasons.registered = lambda: {"b": fix_reasons.Reason("b", rank=1, due=lambda r: not r)}
check("a reason that claims only the empty row {} (an edition with no ledger row) is a claim", True, plan_saved.claims(["b"], [{}]))
fix_reasons.registered = lambda: {"b": fix_reasons.Reason("b", rank=1, due=lambda r: 1 / 0)}
check("a due() that raises is a claim (cannot be told)", True, plan_saved.claims(["b"], [{"edition": "x"}]))
fix_reasons.registered = lambda: {"b": fix_reasons.Reason("b", rank=1, rescan=lambda r: r.get("edition") == "item/a")}
check("a rescan() that holds for a row is a claim", True, plan_saved.claims(["b"], [{"edition": "item/a"}]))
fix_reasons.registered = lambda: {}
check("a reason that is not loaded is a claim", True, plan_saved.claims(["b"], []))
fix_reasons.registered = real_registered
plan_saved.state, plan_saved.mode, plan_saved.reach_identity, plan_saved.identity = old_state, old_mode, old_reach, old_id
(reach_tools / "reasons" / "20261202_0000_b.py").unlink()
code_reach.TOOLS, code_reach.STORE = real

print("test_plan_saved: " + ("failed" if fails else "all passed"))
sys.exit(1 if fails else 0)
