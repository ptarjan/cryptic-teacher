#!/usr/bin/env python3
# Is a reread reason that landed lately tried on a few of its pages at once (reason_trials), within a bound, spread over papers,
# counted by membership, kept through a re-plan, and let past the class caps only inside its share of the slots?
#
#     python3 tests/test_reason_trials.py
import json
import os
import sys
import tempfile
import types
from pathlib import Path

os.environ.update(CT_LOCAL_CONFIG="/nonexistent", CT_DESKTOP_USER="tester", CT_VLM_PORT="8000",
                  CT_DESKTOP_ADDRESSES="192.0.2.198 192.0.2.180 100.64.0.15", CT_DESKTOP_HOME="C:\\Users\\tester\\ocrw")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import edition_queue as eq
import reason_trials as RT

fails = []


def check(name, got, want):
    if got != want:
        fails.append(f"{name}: got {got!r}, want {want!r}")


NOW = 2_000_000_000.0
DAY = 86400.0
NEW, OLD, OLDER = "reason new", "reason old", "reason older"
STAMPS = {NEW: NOW - 6 * 3600, OLD: NOW - 2 * DAY, OLDER: NOW - 10 * DAY}


def unit(i, reason, paper="telegraph", date="1955-01-01", **more):
    return {"kind": "read", "paper": paper, "rel": f"{paper}/{i}", "reason": reason, "rank": 2, "date": date, "needs": [], **more}


# --- needs: the trial's reads still to run
check("a reason that landed 6 h ago with no read needs the whole trial", RT.needs(STAMPS, NOW, [], {}),
      {NEW: RT.TRIAL_PAGES, OLD: RT.TRIAL_PAGES})
check("older than TRIAL_DAYS: not on trial", OLDER in RT.needs(STAMPS, NOW, [], {}), False)
check("not landed yet (stamp after now): not on trial", RT.needs({"x": NOW + 600}, NOW, [], {}), {})
rows = [[NOW - 3600, "fix", NEW, 0, 90.0], [NOW - 3000, "again", NEW, 1, 80.0], [NOW - 2 * DAY, "fix", NEW, 0, 70.0],
        [NOW - 100, "new", NEW, 0, 60.0]]
check("class-yield rows of the reason since it landed count (fix and again, not a read before the stamp, not another class)",
      RT.needs(STAMPS, NOW, rows, {})[NEW], RT.TRIAL_PAGES - 2)
check("the tally's count stands when it is the larger (members read under an older reason)",
      RT.needs(STAMPS, NOW, rows, {NEW: {"reads": 4}})[NEW], RT.TRIAL_PAGES - 4)
check("a completed trial is off the list", NEW in RT.needs(STAMPS, NOW, [], {NEW: {"reads": RT.TRIAL_PAGES}}), False)

# --- pick: membership, spread, bounds
reads = ([unit(i, "never read") for i in range(30)]
         + [unit(100 + i, NEW, paper="telegraph", date=f"19{50 + i}-01-01") for i in range(10)]
         + [unit(200 + i, NEW, paper="ft", date=f"19{50 + 10 * (i % 3)}-01-01") for i in range(10)]
         + [unit(300 + i, OLD, also=[NEW], paper="guardian") for i in range(4)]
         + [unit(400 + i, OLD, paper="gale") for i in range(8)])
need = {NEW: 5, OLD: 5}
got = RT.pick(reads, need)
check("one pick per page, up to the pages wanted per reason", len(got), 10)
check("no page picked twice", len({n for n, _ in got}), len(got))
by_new = [reads[n] for n, r in got if r == NEW]
check("the reason's pages spread over every paper that has them (telegraph, ft, guardian by membership)",
      {u["paper"] for u in by_new}, {"telegraph", "ft", "guardian"})
check("a page due for an older reason too is a member of the new one", any(u["rel"].startswith("guardian") for u in by_new), True)
check("a paper's pages spread over its decades",
      len({u["date"][:3] for u in by_new if u["paper"] == "ft"}) >= 2, True)
check("the newest reason is served first", got[0][1], NEW)
check("never more than front_max in all", len(RT.pick(reads, need, front_max=7)), 7)
skipped = RT.pick(reads, {NEW: 50}, skip=lambda u: u["paper"] == "ft")
check("a skipped page (a solution read) is not picked", any(reads[n]["paper"] == "ft" for n, _ in skipped), False)
unready = lambda u: u["rel"] != "telegraph/100"
first = [reads[n]["rel"] for n, r in RT.pick(reads, {NEW: 1}, ready=unready)]
check("a page whose scan waits comes after one whose scans stand", first == ["telegraph/100"], False)

# --- forward: marks, order, nothing lost, nothing added twice
picks = RT.pick(reads, need)
fwd = RT.forward(reads, picks, 3)
check("no unit lost or added", sorted(u["rel"] for u in fwd), sorted(u["rel"] for u in reads))
check("the trial pages stand at the place asked, marked", [bool(u.get("trial")) for u in fwd[:3 + len(picks)]],
      [False] * 3 + [True] * len(picks))
check("every other unit keeps its order", [u["rel"] for u in fwd if not u.get("trial")],
      [u["rel"] for n, u in enumerate(reads) if n not in {n for n, _ in picks}])
again = RT.pick(fwd, need)
check("a plan made again from a marked one adds none (the marked pages count)", again, [])

# --- the plan step in the queue: solution reads stay ahead, the saved plan keeps the mark
eq._TRIAL_STAMPS[:] = [STAMPS]
eq.CLASS_YIELD = eq.ClassYield(path=None, clock=lambda: NOW)
eq.TRIALS = RT.Tally(path=lambda: "/nonexistent/none.json", clock=lambda: NOW)
sol = dict(unit(900, "never read"), kind="read", serves=True)  # an edition printing a missing solution
plan = [sol] + [unit(i, "never read") for i in range(5)] + [unit(100 + i, NEW) for i in range(12)] + [unit(300, OLD, also=[NEW])]
log = []
out = eq.trial_forward(plan, [], log, now=NOW)
check("a solution read stays the first read", out[0]["rel"], sol["rel"])
trial = [u for u in out if u.get("trial")]
check("each reason on trial brings its pages (NEW's and OLD's, 5 each at most)", {u["trial"] for u in trial} <= {NEW, OLD}, True)
check("the trial pages follow the solution reads at once", [bool(u.get("trial")) for u in out[1:1 + len(trial)]], [True] * len(trial))
check("one plain line says what moved", len(log) == 1 and log[0].startswith("reason trials:"), True)
saved = json.loads(json.dumps(out))  # the saved plan, loaded again after a re-exec
check("the mark survives the saved plan", [u.get("trial") for u in saved[:4]], [u.get("trial") for u in out[:4]])
check("the saved plan fed through the step again moves nothing", [u["rel"] for u in eq.trial_forward(saved, [], None, now=NOW)],
      [u["rel"] for u in saved])
with tempfile.TemporaryDirectory() as d:
    eq.TRIALS = RT.Tally(path=lambda: Path(d) / "t.json", clock=lambda: NOW)
    for _ in range(RT.TRIAL_PAGES):
        eq.TRIALS.note(unit(1, NEW), 1, 1, STAMPS)
    check("with the trial read, the plan step leaves the reason's pages where they were",
          NEW in {u.get("trial") for u in eq.trial_forward(plan, [], None, now=NOW)}, False)

# --- the tally: members credited, outcomes counted, one line at the end, old reasons forgotten
with tempfile.TemporaryDirectory() as d:
    T = RT.Tally(path=lambda: Path(d) / "t.json", clock=lambda: NOW)
    lines = []
    for k in range(RT.TRIAL_PAGES):
        lines += T.note(unit(k, OLD, also=[NEW]), 1 if k < 2 else 0, 1 if k < 3 else 0, STAMPS)
    got = T.get()
    check("a read credits every reason it is a member of", (got[NEW]["reads"], got[OLD]["reads"]), (RT.TRIAL_PAGES, RT.TRIAL_PAGES))
    check("pages that became whole and that filed are counted", (got[NEW]["whole"], got[NEW]["filed"]), (2, 3))
    check("one line per trial completed, naming reads, whole and filed", sorted(l.split(": ", 2)[2] for l in lines),
          ["5 pages read, 2 became whole, 3 filed"] * 2)
    check("no second line for a read past the trial", T.note(unit(9, NEW), 0, 0, STAMPS), [])
    check("a reason older than the trial window is not kept", T.note(unit(1, OLDER), 1, 1, STAMPS) == [] and OLDER not in T.get(), True)
    check("a scan is no read", T.note(dict(unit(1, NEW), kind="scan"), 1, 1, STAMPS), [])

# --- the queue's gate: a trial read passes the class caps inside its quarter of the slots, the floor and the solution reads kept


def poller(**more):
    base = dict(trial_live=__import__("collections").Counter(), trial_cap=2, trial_seen={}, trial_tally={}, ceiling_left=6,
                never_live=4, waited_live=0, never_read_waits=lambda: True, never_floor=4, solutions_ready_for={}, free={"read": 6})
    base.update(more)
    return types.SimpleNamespace(**base)


def passes(p, v):
    return eq._SlotBalancer.trial_pass(p, v)


eq.CLASS_YIELD = eq.ClassYield(path=None, clock=lambda: NOW)
eq._TRIAL_STAMPS[:] = [{NEW: time_now} for time_now in [__import__("time").time() - 3600]]
tu = unit(1, NEW, trial=NEW)
check("a trial read passes", passes(poller(), tu), True)
check("an unmarked read is not a trial read", passes(poller(), unit(1, NEW)), False)
check("not past the trial share of the ceiling", passes(poller(trial_live=__import__("collections").Counter({NEW: 2})), tu), False)
check("not once its reason's reads since landing and running complete the trial",
      passes(poller(trial_tally={NEW: {"reads": RT.TRIAL_PAGES - 1}}, trial_live=__import__("collections").Counter({NEW: 1}), trial_cap=3), tu), False)
check("solution reads waiting do not hold a trial inside its quarter", passes(poller(solutions_ready_for={NEW: 3}, free={"read": 2}, ceiling_left=2), tu), True)
check("not when it would take the slots the never-read pages' floor keeps", passes(poller(never_live=1, ceiling_left=3, never_floor=4), tu), False)
check("the share is a quarter of the ceiling, at least one", (RT.trial_cap(12), RT.trial_cap(8), RT.trial_cap(2)), (3, 2, 1))

print("reason trials:", "all checks passed" if not fails else f"FAILED {fails}")
raise SystemExit(1 if fails else 0)
