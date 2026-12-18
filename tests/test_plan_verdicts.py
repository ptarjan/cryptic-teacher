#!/usr/bin/env python3
# Does a plan that takes the per-edition verdicts of the last fresh plan (tools/plan_verdicts.py) give exactly the answers a plan
# that works every edition out afresh gives, and does everything the answers are made of that moves leave its editions to be
# worked out again: the row (a ledger row appended), the held puzzles of its numbers, a reason that claims it (added, edited
# or edited by a data file it names), a reason whose text was its answer (edited, removed), the code the verdicts reach, the
# request, the age, a ledger that is not the saved file grown?
#
#     python3 tests/test_plan_verdicts.py
#
# A fake HOME, a fake fa (the functions plan_verdicts takes of it) and a fake tools tree under a temp dir; nothing outside it is
# touched, and no plan is made: the "plan" below is the memo lookup fa._edition_reason does and the fix_reason fa asks twice.
import json
import os
import sys
import tempfile
import types
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
os.chdir(TOOLS)
import _path  # puts tools/ on sys.path
tmp = Path(tempfile.mkdtemp())
os.environ["HOME"] = str(tmp / "home")
os.environ.pop("CT_PLAN_SAVED", None)
os.environ.pop("CT_PLAN_VERDICTS", None)

import plan_saved
import plan_verdicts

fails = 0
def check(what, want, got):
    global fails
    if want == got:
        print(f"ok   {what}")
    else:
        fails += 1
        print(f"FAIL {what}: expected {want!r}, got {got!r}")

# --- the fakes: a tools tree with a data dir, a cache with a ledger, a registry of reasons, fa's functions
TT = tmp / "tools"
(TT / "data").mkdir(parents=True)
IDS = TT / "data" / "ids.json"
IDS.write_text("[]")
CACHE = tmp / "cache"
CACHE.mkdir()
LEDGER = CACHE / "filed.jsonl"
PAPER = types.SimpleNamespace(key="p")
PUZZLES = tmp / "puzzles"
PUZZLES.mkdir()
(PUZZLES / "7.json").write_text("{}")
PATHS = {("ser", 7): PUZZLES / "7.json"}
HELD = {7: "2026-01-01"}


class Reason:
    def __init__(self, text, due=None, rescan=None):
        self.text, self.due, self.rescan = text, due, rescan


class Reg:
    """What plan_verdicts takes of fix_reasons and edition_commit."""
    def __init__(self, reasons):
        self.reasons = reasons
    def registered(self):
        return self.reasons
    def cutoffs(self):
        return {}
    def read_since(self, row, cut):
        return False
    def full_row(self, row):
        return row


def flagged(flag):
    return lambda row: row.get("flag") == flag

def listed(row):
    return row["edition"] in json.loads(IDS.read_text())

A = lambda: Reason("A text", due=flagged("a"))
B = lambda: Reason("B text", due=flagged("b"))
C = lambda: Reason("C text", due=flagged("c"))
D = lambda: Reason("D text", due=listed)
BASE = {"20260101_a": A(), "20260102_b": B()}


def row_line(rel, flag=None, n=0, number=None):
    row = {"edition": rel, "fh": "h", "n": n, "readAt": "2026-01-01T00:00:00+00:00"}
    if flag:
        row["flag"] = flag
    if number:
        row["scan"] = {"puzzles": [{"number": number}]}
    return json.dumps(row) + "\n"

def write_ledger(*lines):
    LEDGER.write_text("".join(lines))

def append(*lines):
    with open(LEDGER, "a") as f:
        f.write("".join(lines))

def known_of():
    """The planner's fold of the ledger as a fresh process makes it: the last row of each edition, each a new object."""
    out = {}
    for line in LEDGER.read_text().splitlines():
        row = json.loads(line)
        out[row["edition"]] = row
    return out

def stamp():
    st = LEDGER.stat()
    return ((st.st_mtime_ns, st.st_size), "other parts")

def code_of(reasons, core="core-1", keys=None, data=None):
    """plan_verdicts.identity()'s answer for `reasons` ({stem: Reason}); `keys` {stem: key}, `data` {stem: [names]}."""
    keys, data = keys or {}, data or {}
    code = {"core": core, "core_data": [],
            "reasons": {s: {"key": keys.get(s, "key-" + s), "data": data.get(s, [])} for s in reasons},
            "texts": {s: r.text for s, r in reasons.items()}}
    code["data0"] = plan_verdicts.data_now(plan_verdicts._names(code), TT)
    return code


def make_fa(known, reasons):
    """The functions of fa plan_verdicts takes, over `known` and the registry `reasons`; calls["due"] counts the due() of
    the registry asked by fix_reason."""
    calls = {"due": 0, "fix": 0}
    def fix_reason(row):
        calls["fix"] += 1
        for stem in sorted(reasons):
            r = reasons[stem]
            if r.due is not None:
                calls["due"] += 1
                if r.due(row):
                    return r.text
        return None
    ns = types.SimpleNamespace(
        calls=calls, _PAPER_PLANS={}, _HELD_PATH=dict(PATHS),
        filing_series=lambda paper: "ser", held_dates=lambda series: dict(HELD), _planned_known=lambda ledger: known,
        fix_reason=fix_reason,
        fix_reasons=types.SimpleNamespace(rescans=lambda row: any(r.rescan is not None and r.rescan(row) for r in reasons.values())))
    def paper_plan(cache, paper, ledger, reread, dirs):
        return ns._PAPER_PLANS.setdefault((str(cache), paper.key, str(ledger)), types.SimpleNamespace(reasons={}))
    ns.paper_plan = paper_plan
    return ns


def plan_of(fa, known):
    """What fa's plan asks of each edition: _edition_reason's memo (taken while the row is the same object and the key is),
    then fix_reason again (unit_skip) and rescans (scan_current)."""
    st = fa.paper_plan(CACHE, PAPER, LEDGER, None, None)
    out = {}
    for rel in sorted(known):
        row = known[rel]
        key = (row["fh"],)
        hit = st.reasons.get(rel)
        if hit is not None and hit[0] is row and hit[1] == key:
            why = hit[2]
        else:
            why = fa.fix_reason(row)
            st.reasons[rel] = (row, key, why)
        out[rel] = (why, fa.fix_reason(row), fa.fix_reasons.rescans(row))
    return out


def process(reasons, code, now=1000.0, reread=None, seeded=True):
    """One plan in a fresh process: (what it planned, the calls, the Session or None, the notes)."""
    known = known_of()
    fa = make_fa(known, reasons)
    notes = []
    sess = None
    if seeded:
        sess = plan_verdicts.begin(fa, PAPER, CACHE, reread, LEDGER, stamp(), notes, now=now, reg=Reg(reasons), code=code, tools=TT)
    got = plan_of(fa, known)
    if sess is not None:
        sess.finish(notes, now=now)
    return got, fa.calls, sess, notes

def same_as_fresh(what, reasons, code, **kw):
    """Run a seeded plan and a fresh one over the same ledger and compare; the seeded one's calls and Session come back."""
    got, calls, sess, notes = process(reasons, code, **kw)
    # the fresh plan is made after, so it must not be given the saved record the seeded one has just rewritten
    fresh, fresh_calls, _, _ = process(reasons, code, seeded=False, **kw)
    check(what + ": the same plan as a fresh one", fresh, got)
    return got, calls, fresh_calls, sess, notes


# --- the first plan: nothing saved, everything worked out, the answers kept
write_ledger(row_line("item/a", "a", number=7), row_line("item/b", "b"), row_line("item/c"), row_line("item/d", "c"), row_line("item/e"))
code1 = code_of(BASE)
known0 = known_of()
fa0 = make_fa(known0, BASE)
orig_fix, orig_rescans = fa0.fix_reason, fa0.fix_reasons.rescans
sess0 = plan_verdicts.begin(fa0, PAPER, CACHE, None, LEDGER, stamp(), [], now=1000.0, reg=Reg(BASE), code=code1, tools=TT)
check("nothing saved: a session all the same (the memos are in), and it says why", ("none saved", True),
      (plan_verdicts.why_not(), sess0 is not None and sess0.seeded == 0))
check("... fix_reason and rescans are the memos in the plan", (False, False),
      (fa0.fix_reason is orig_fix, fa0.fix_reasons.rescans is orig_rescans))
first = plan_of(fa0, known0)
check("... fix_reason asked twice of each of five rows is worked out five times, the registry asked 1+2+2+2+2 times",
      (5, 9), (fa0.calls["fix"], fa0.calls["due"]))
check("finish writes the record", True, sess0.finish([], now=1000.0))
check("... and fix_reason and rescans are the functions of fa again", (True, True),
      (fa0.fix_reason is orig_fix, fa0.fix_reasons.rescans is orig_rescans))
rec = plan_verdicts.load("p")
check("... it holds every edition's answer, with the key it was made under", ({"item/a", "item/b", "item/c", "item/d", "item/e"}, ("h",)),
      (set(rec["memo"]), rec["memo"]["item/a"][0]))
check("... and the answers", ("A text", "B text", None, None, None), tuple(rec["memo"][r][1] for r in sorted(rec["memo"])))
check("... fix_reason's answers and rescans'", (5, 5), (len(rec["fixes"]), len(rec["rescans"])))
check("... no half-written file is left", [], [p.name for p in plan_saved.dir_().iterdir() if p.name.startswith(".plan.")])

# --- the same ledger, code and reasons: every answer is taken, none worked out
got, calls, fresh_calls, sess, notes = same_as_fresh("nothing moved", BASE, code1, now=2000.0)
check("... all five editions' answers taken, no reason asked", (5, 0), (sess.seeded, calls["due"]))
check("... a fresh plan asks them", True, fresh_calls["due"] > 0)
check("... the note says so", True, any("5 of 5" in n for n in notes))
check("... every edition keeps the date its answers were first worked out", rec["births"], plan_verdicts.load("p")["births"])
check("... the record keeps the day each edition's answer was first worked out", rec["births"], plan_verdicts.load("p")["births"])

# --- a ledger row appended: that edition alone is worked out again
append(row_line("item/c", "a", n=1))
got, calls, fresh_calls, sess, notes = same_as_fresh("a row appended for item/c", BASE, code1, now=2000.0)
check("... its answer is the new row's", "A text", got["item/c"][0])
check("... the other four taken", 4, sess.seeded)

# --- the held puzzle of a number the edition's scan titles moved
(PUZZLES / "7.json").write_text('{"entries": []}')
got, calls, fresh_calls, sess, notes = same_as_fresh("item/a's held puzzle moved", BASE, code1, now=2000.0)
check("... item/a is worked out again, the rest taken", 4, sess.seeded)
got, calls, fresh_calls, sess, notes = same_as_fresh("the held puzzle as the last plan saw it", BASE, code1, now=2000.0)
check("... all taken again", 5, sess.seeded)

# --- a reason added that claims one edition (item/d's flag): that edition alone is worked out
REG2 = {**BASE, "20260103_c": C()}
code2 = code_of(REG2)
got, calls, fresh_calls, sess, notes = same_as_fresh("a reason added that claims item/d", REG2, code2, now=3000.0)
check("... item/d is C's now", "C text", got["item/d"][0])
check("... the other four taken, one reason changed", (4, True), (sess.seeded, any("1 reasons changed" in n for n in notes)))
# a reason added that claims nothing
REG3 = {**REG2, "20260104_z": Reason("Z text", due=flagged("zz"))}
code3 = code_of(REG3)
got, calls, fresh_calls, sess, notes = same_as_fresh("a reason added that claims none", REG3, code3, now=3500.0)
check("... every answer taken, no reason asked", (5, 0), (sess.seeded, calls["due"]))
# a reason whose rescan holds for a row
REG3b = {**REG3, "20260105_r": Reason("R text", rescan=lambda row: row["edition"] == "item/e")}
got, calls, fresh_calls, sess, notes = same_as_fresh("a reason added whose rescan holds for item/e", REG3b, code_of(REG3b), now=3600.0)
check("... item/e is worked out again (its rescans answer is new)", ((None, None, True), 4), (got["item/e"], sess.seeded))

# --- a reason edited: its text was the answer of some editions
REG4 = {**REG3, "20260101_a": Reason("A text", due=flagged("never"))}
code4 = code_of(REG4, keys={"20260101_a": "key-a-2"})
got, calls, fresh_calls, sess, notes = same_as_fresh("reason A edited so it no longer claims item/a and item/c", REG4, code4, now=4000.0)
check("... item/a and item/c, whose answer was A's text, are no longer due", (None, None), (got["item/a"][0], got["item/c"][0]))
check("... item/b, item/d, item/e taken", 3, sess.seeded)
# a reason removed whose text was an answer
REG5 = {s: r for s, r in REG4.items() if s != "20260102_b"}
got, calls, fresh_calls, sess, notes = same_as_fresh("reason B removed", REG5, code_of(REG5, keys={"20260101_a": "key-a-2"}), now=4100.0)
check("... item/b is worked out again and is due for nothing", None, got["item/b"][0])

# --- a data file a reason names: its id list changed
REG6 = {**BASE, "20260106_d": D()}
code6a = code_of(REG6, data={"20260106_d": ["ids.json"]})
process(BASE, code1, now=4900.0)  # the record is the base registry's again (A as it was)
got, calls, sess_notes, sess, notes = same_as_fresh("a reason D that names ids.json added", REG6, code6a, now=5000.0)
check("... it is new, claims nothing", (5, None), (sess.seeded, got["item/e"][0]))
IDS.write_text('["item/e"]')
code6b = code_of(REG6, data={"20260106_d": ["ids.json"]})
got, calls, fresh_calls, sess, notes = same_as_fresh("the id list D reads gained item/e", REG6, code6b, now=5100.0)
check("... item/e is due for D, the other four taken", ("D text", 4), (got["item/e"][0], sess.seeded))
IDS.write_text("[ ]")
code6c = code_of(REG6, data={"20260106_d": ["ids.json"]})
got, calls, fresh_calls, sess, notes = same_as_fresh("the id list back as it was", REG6, code6c, now=5200.0)
check("... item/e leaves D (its answer was D's text) and every other answer is taken", (None, 4), (got["item/e"][0], sess.seeded))

# --- what no answer stands past: the code, the data at the process's start, the request, the age, the ledger
got, calls, fresh_calls, sess, notes = same_as_fresh("the core code moved", REG6, code_of(REG6, core="core-2", data={"20260106_d": ["ids.json"]}), now=6000.0)
check("... nothing taken, and the log says why", (0, True), (sess.seeded, "moved" in plan_verdicts.why_not()))
code_stale = code_of(REG6, data={"20260106_d": ["ids.json"]})
IDS.write_text('["item/e"]')
check("a data file moved since the process started: no session at all", (None, True),
      (plan_verdicts.begin(make_fa(known_of(), REG6), PAPER, CACHE, None, LEDGER, stamp(), [], now=6100.0, reg=Reg(REG6),
                           code=code_stale, tools=TT), "data file" in plan_verdicts.why_not()))
IDS.write_text("[  ]")
code6 = code_of(REG6, data={"20260106_d": ["ids.json"]})
process(REG6, code6, now=6200.0)
got, calls, fresh_calls, sess, notes = same_as_fresh("another request (--reread)", REG6, code6, now=6300.0, reread="2026-01-01")
check("... nothing taken", (0, "another request"), (sess.seeded, plan_verdicts.why_not()))
process(REG6, code6, now=6400.0)  # the record is the --reread=None one again
rec = plan_verdicts.load("p")
old = rec["born"]
got, calls, fresh_calls, sess, notes = same_as_fresh("answers older than MAX_AGE", REG6, code6, now=old + plan_verdicts.MAX_AGE + 1)
check("... nothing taken", (0, True), (sess.seeded, "h ago" in plan_verdicts.why_not()))
rec = plan_verdicts.load("p")
check("... and the new record is dated now", old + plan_verdicts.MAX_AGE + 1, rec["born"])
many = {f"2026{i:04d}_x": Reason(f"X{i}", due=flagged("x")) for i in range(plan_verdicts.MAX_CHANGED + 1)}
REG7 = {**REG6, **many}
got, calls, fresh_calls, sess, notes = same_as_fresh("more reasons changed than MAX_CHANGED", REG7, code_of(REG7, data={"20260106_d": ["ids.json"]}),
                                                      now=old + plan_verdicts.MAX_AGE + 2)
check("... nothing taken", (0, True), (sess.seeded, "reasons changed" in plan_verdicts.why_not()))
process(REG6, code6, now=old + plan_verdicts.MAX_AGE + 3)
write_ledger(row_line("item/a", "a", number=7), row_line("item/b", "b"))
got, calls, fresh_calls, sess, notes = same_as_fresh("a ledger shorter than the saved plan saw", REG6, code6, now=old + plan_verdicts.MAX_AGE + 4)
check("... nothing taken, and the log says why", (0, "ledger is not the saved file grown"), (sess.seeded, plan_verdicts.why_not()))

# --- every failure is a plain miss
(plan_saved.dir_() / "p.verdicts.pickle").write_bytes(b"not a pickle")
check("a corrupt file loads as nothing", None, plan_verdicts.load("p"))
os.environ["CT_PLAN_VERDICTS"] = "0"
check("the kill switch: no session", (None, "CT_PLAN_VERDICTS=0"),
      (plan_verdicts.begin(make_fa(known_of(), REG6), PAPER, CACHE, None, LEDGER, stamp(), [], code=code6, tools=TT), plan_verdicts.why_not()))
os.environ.pop("CT_PLAN_VERDICTS")
check("no stamp (off the media disk): no session", None, plan_verdicts.begin(make_fa(known_of(), REG6), PAPER, CACHE, None, LEDGER, None, [], code=code6, tools=TT))

# --- a claim that cannot be told is a claim; a reason read after its cutoff is not asked
boom = Reason("boom", due=lambda row: 1 / 0)
check("a due() that raises is a claim", True, plan_verdicts.claimed([boom], {}, {"edition": "x"}, Reg({})))
check("a rescan() that holds is a claim", True, plan_verdicts.claimed([Reason("r", rescan=lambda row: True)], {}, {"edition": "x"}, Reg({})))
class Late(Reg):
    def read_since(self, row, cut):
        return True
check("a due() of a reason whose cutoff the row was read after is not asked", False, plan_verdicts.claimed([boom], {"boom": 1}, {"edition": "x"}, Late({})))
check("... the due() of the row's last full read is asked too", True,
      plan_verdicts.claimed([Reason("f", due=lambda row: row.get("full"))], {}, {"edition": "x"},
                            types.SimpleNamespace(full_row=lambda row: {**row, "full": True}, read_since=lambda r, c: False)))

# --- held_fp: the numbers a scan titles and its verdicts filed, the day held and the file's stat
fp = plan_verdicts.held_fp("ser", {"scan": {"puzzles": [{"number": 7}]}, "verdicts": [{"number": 8, "read_as": 9}, {"refused": True}]},
                           {7: "d7", 9: "d9"}, PATHS)
check("held_fp names each number once, sorted, with its day and its file's stat (none for a number with no file)",
      ([7, 8, 9], ["d7", None, "d9"], [True, False, False]), ([e[0] for e in fp], [e[1] for e in fp], [e[2] is not None for e in fp]))
check("a row with no scan and no verdict has no held puzzles", (), plan_verdicts.held_fp("ser", {"edition": "x"}, {}, PATHS))

# --- the memo by the very row object
calls = []
m = plan_verdicts._Memo(lambda row: calls.append(1) or len(row))
r1 = {"a": 1}
check("a row's answer is kept by the object (asked twice, worked out once); an equal row of its own is worked out", (1, 1, 1, 2),
      (m(r1), m(r1), m({"a": 1}), len(calls)))
calls.clear()
check("an empty row is never kept", 2, (m({}), m({}), len(calls))[2])

# --- data names and files
check("a data file's name in a syntax tree or a text, not a path's directories", ["ids.json", "x.tsv"],
      sorted(plan_verdicts._DATA.findall("Constant(value='ids.json') tools/data/x.tsv and no.py")))
(TT / "data" / "x.tsv").write_text("1")
now = plan_verdicts.data_now(["ids.json", "x.tsv", "missing.json"], TT)
check("data_now: a sha1 each, None for a file that is not there", (True, True, None), (bool(now["ids.json"]), bool(now["x.tsv"]), now["missing.json"]))
(TT / "data" / "x.tsv").write_text("22")
check("... and the sha1 moves with the bytes", True, plan_verdicts.data_now(["x.tsv"], TT)["x.tsv"] != now["x.tsv"])

# --- the keys over code: a reason's own, the core
import code_reach
real = code_reach.TOOLS, code_reach.STORE
vt = tmp / "vtools"
(vt / "reasons").mkdir(parents=True)
(vt / "data").mkdir()
(vt / "data" / "a.json").write_text("[]")
code_reach.TOOLS, code_reach.STORE = vt, tmp / "vstore"
FA_TEXT = ("import fix_reasons\n\nLIMIT = 3\n\n"
           "def _planned_known(ledger):\n    return 1\n\n"
           "def scan_of(row):\n    return 2\n\n"
           "def fix_reason(row):\n    return fix_reasons.due(row) or LIMIT\n\n"
           "def _edition_reason(row):\n    return fix_reason(row)\n\n"
           "def helper_a(row):\n    return 'a.json'\n\n"
           "def helper_b(row):\n    return 5\n\n"
           "def read_page(x):\n    return x + 1\n")
REASON = ("import file_archive_org_puzzles as fa\nfrom fix_reasons import Reason\n\n"
          "def due(row):\n    return fa.{helper}(row)\n\nREASON = Reason('{helper}', rank=1, due=due)\n")
def put(rel, text):
    (vt / rel).write_text(text)
put("file_archive_org_puzzles.py", FA_TEXT)
put("fix_reasons.py", "def due(p):\n    return 0\n")
put("reasons/20260101_a.py", REASON.format(helper="helper_a"))
put("reasons/20260102_b.py", REASON.format(helper="helper_b"))
def keys():
    memo = {}
    return (plan_verdicts._core(vt, memo), plan_verdicts._reason(vt, "20260101_a", memo), plan_verdicts._reason(vt, "20260102_b", memo))
k0 = keys()
check("the keys are stable", k0, keys())
check("a reason that names a data file that is there: its key lists it; the core's list is empty", (["a.json"], [], []),
      (k0[1]["data"], k0[0]["data"], k0[2]["data"]))
def edited(old, new):
    path = vt / "file_archive_org_puzzles.py"
    text = path.read_text()
    path.write_text(text.replace(old, new))
    try:
        return keys()
    finally:
        path.write_text(text)
k1 = edited("return 5", "return 6")
check("an edit of a helper only reason b reaches moves b's key and nothing else", (True, True, False), (k1[0] == k0[0], k1[1] == k0[1], k1[2] == k0[2]))
k2 = edited("return x + 1", "return x + 2")
check("an edit of the reader (reached by none) moves no key", k0, k2)
k3 = edited("or LIMIT", "or LIMIT + 1")
check("an edit of fix_reason, which every verdict is made of, moves the core and no reason's own", (False, True, True), (k3[0] == k0[0], k3[1] == k0[1], k3[2] == k0[2]))
k4 = edited("LIMIT = 3", "LIMIT = 4")
check("an edit of a constant fix_reason reaches moves the core", False, k4[0] == k0[0])
put("reasons/20260102_b.py", REASON.format(helper="helper_b") + "# edited\n")
k5 = keys()
check("a reason's own bytes move its key alone", (True, True, False), (k5[0] == k0[0], k5[1] == k0[1], k5[2] == k0[2]))
code_reach.TOOLS, code_reach.STORE = real

print("test_plan_verdicts: " + ("failed" if fails else "all passed"))
sys.exit(1 if fails else 0)
