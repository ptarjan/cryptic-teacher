#!/usr/bin/env python3
# Do the units of an edition that prints the solution of a filed puzzle lacking its answers lead the queue
# (tools/solution_serving.py, edition_queue.by_urgency), with no cap or share holding them back?
#
#     python3 tests/test_solution_serving.py
#
# Pure: dates and unit dicts, no files, no OCR, no network.
import datetime
import os
import shutil
import sys
import tempfile

import _path

assert _path.__file__

_home = tempfile.mkdtemp()
os.environ.update(HOME=_home, CT_LOCAL_CONFIG="/nonexistent", CT_DESKTOP_USER="tester", CT_VLM_PORT="8000",
                  CT_DESKTOP_ADDRESSES="192.0.2.198 192.0.2.180 100.64.0.15", CT_DESKTOP_HOME="C:\\Users\\tester\\ocrw",
                  DESKTOP_HOSTS_STATIC="1", CT_AUTO_RELOAD="0", CT_NEWEST_FIRST="gale")
import edition_queue as eq
import solution_serving as ss

failed = []


def check(name, got, want):
    if got != want:
        failed.append(name)
        print(f"FAIL {name}: got {got!r}, wanted {want!r}")


D = datetime.date
# A Monday-Friday puzzle's solution prints the next issue; a Saturday's later too; a Sunday's the next Sunday.
check("weekday", ss.host_dates("telegraph", D(1975, 1, 8)), {D(1975, 1, 9)})
check("ft saturday", sorted(ss.host_dates("ftcryptic", D(1975, 1, 11))), [D(1975, 1, 18), D(1975, 1, 25)])
check("ft monday", sorted(ss.host_dates("ftcryptic", D(1975, 1, 13))), [D(1975, 1, 14), D(1975, 1, 27)])
check("telegraph saturday", sorted(ss.host_dates("telegraph", D(1975, 1, 11))), [D(1975, 1, 13), D(1975, 1, 18), D(1975, 1, 20)])
check("sunday", ss.host_dates("sundaytel", D(1975, 1, 12)), {D(1975, 1, 19)})
check("counts", ss.serving_counts("telegraph", [D(1975, 1, 8), D(1975, 1, 8)]), {D(1975, 1, 9): 2})


def unit(kind, paper, rel, day, rank=1, reason="never read", **more):
    return {"kind": kind, "paper": paper, "rel": rel, "date": day, "rank": rank, "reason": reason, **more}


scans = [(1, 0, 0, unit("scan", "galetelegraph", "a/1975-01-09", "1975-01-09")),
         (1, 0, 1, unit("scan", "galetelegraph", "a/1975-01-20", "1975-01-20"))]
reads = [(2, 0, 0, unit("read", "galeft", "b/2003-05-26", "2003-05-26", rank=2, reason="annotation asked")),
         (2, 1, 0, unit("read", "galeft", "b/2003-05-27", "2003-05-27", rank=2))]
counts = {"telegraph": {D(1975, 1, 9): 3}, "ftcryptic": {D(2003, 5, 27): 1}}
t_scans, t_reads = ss.tag(scans, reads, counts)
check("tagged scan", [u.get("serves") for *_, u in t_scans], [3, None])
check("tagged read", [u.get("serves") for *_, u in t_reads], [None, 1])
check("original units untouched", [u.get("serves") for *_, u in scans + reads], [None] * 4)

# The queue's gates and order.
served = t_reads[1][3]
other = t_reads[0][3]
check("solution_unit", (eq.solution_unit(served), eq.solution_unit(other)), (True, False))
check("no non-Times cap", (eq.non_times_unit(served, {"gale"}), eq.non_times_unit(other, {"gale"})), (False, True))
check("newest_first", eq.newest_first({**served, "rank": 2}), True)
check("order", [u["rel"] for u in eq.by_urgency([(2, 0, 0, other), (2, 1, 0, served)])], ["b/2003-05-27", "b/2003-05-26"])

# The class is by reason too (12-06): a held-completion or refused-grid reread with no edition tag leads, a clue-only fix reread of a
# tagged edition does not, and a heading read the registry marks "solution" counts.
import fix_reasons
import file_archive_org_puzzles as fa
held = unit("read", "times", "c/1981-01-24", "1981-01-24", rank=2, reason="held puzzle's blank lights, solution grid read short, completed from the print and its clues since")
refused = unit("read", "gale", "d/1981-01-10", "1981-01-10", rank=2, reason="solution grid refused for its blocks, read again on the puzzle's own lattice found in a window round its heading")
clue = unit("read", "times", "e/1984-09-05", "1984-09-05", rank=2, reason=fix_reasons.registered()["20261203_2359_edge_cut_window"].text, serves=1)
annotated = unit("read", "galeft", "f/2003-05-27", "2003-05-27", rank=2, reason="annotation asked", serves=1)
# A registry "solution" reason that supplies missing answers: one of them (clash_stale) only corrects held ones.
supplies = next(r for r in fix_reasons.of("solution") if r not in eq.CORRECTS_HELD)
heading = unit("read", "galeft", "g/2003-05-26", "2003-05-26", rank=2, reason=supplies)
host = unit("scan", "times", "h/1982-01-19", "1982-01-19", rank=1, reason=fa.HOST_SCAN)
check("untagged solution rereads are solution units", [eq.solution_unit(u) for u in (held, refused, heading, host)], [True] * 4)
check("clue and annotation rereads of a host edition are not", [eq.solution_unit(u) for u in (clue, annotated)], [False, False])
check("registry reasons marked solution", len(fix_reasons.of("solution")) >= 7, True)
check("no non-Times cap or fix share for them", (eq.non_times_unit(heading, {"gale"}), eq.non_times_unit(annotated, {"gale"})), (False, True))
order = [u["rel"] for u in eq.by_urgency([(2, 0, 0, clue), (2, 1, 0, annotated), (2, 2, 0, held), (2, 3, 0, refused)])]
check("solution rereads lead the other rereads", sorted(order[:2]), ["c/1981-01-24", "d/1981-01-10"])

# 12-06 (owner): scan reading is for getting solutions, so a read that only CORRECTS answers a puzzle holds goes back with the other
# fixes, and one that can supply missing answers leads (the 12-06 log: ~480 solution-led starts in 47 min, nearly all corrections).
reg = fix_reasons.registered()
corrective = [reg[n].text for n in ("20261231_2359_other_grid", "20261231_2359_guessed_key", "20261229_2359_clash_stale",
                                    "20261231_2359_lone_answers", "20261230_2359_solution_far_lag")]
check("the corrective registry reasons are flagged", set(corrective) <= set(fix_reasons.of("corrects")), True)
check("a reason that completes a short or refused grid is not flagged",
      (reg["20261231_2359_held_completion"].corrects, reg["20261231_2359_reframed_grid"].corrects), (False, False))
check("CORRECTS_HELD: the flagged reasons and the renumbered one", eq.CORRECTS_HELD, frozenset((fa.RENUMBERED, *fix_reasons.of("corrects"))))
fixers = [unit("read", "times", f"i/1981-01-{20 + k}", f"1981-01-{20 + k}", rank=2, reason=r, serves=1) for k, r in enumerate(corrective)]
fixers.append(unit("read", "times", "i/1981-01-30", "1981-01-30", rank=2, reason=fa.RENUMBERED, serves=1))
check("a correction of held answers is no solution unit even where its edition serves an unanswered puzzle",
      [eq.solution_unit(u) for u in fixers], [False] * 6)
check("nor solution work of the named papers", [eq.times_solution_work(u) for u in fixers], [False] * 6)
check("nor a solution reason", [eq.solution_reason(r) for r in (*corrective, fa.RENUMBERED)], [False] * 6)
check("a short or refused grid, a missed heading and an unread fetched solution page still are",
      [eq.solution_unit(u) for u in (held, refused, heading, unit("read", "listener", eq.gale_jumbo_read.SOLUTION_PREFIX + "1", "1999-01-01", rank=0, reason=fa.JUMBO_SOLUTION))],
      [True] * 4)
check("a Listener reread of a fetched solution page read before its fix is not",
      eq.solution_unit(unit("read", "listener", eq.gale_jumbo_read.SOLUTION_PREFIX + "1", "1999-01-01", rank=2, reason="Times Jumbo solution page read before its fix")), False)
sup_likely = unit("read", "times", "j/1981-01-26", "1981-01-26", rank=2, reason="inputs changed", likely={fa.LIKELY[2]: 1})
clue_likely = unit("read", "times", "j/1981-01-27", "1981-01-27", rank=2, reason="inputs changed", likely={fa.LIKELY[3]: 1})
check("a read predicted to complete a puzzle left short leads; one predicted to mend blank clues does not",
      (eq.solution_unit(sup_likely), eq.solution_unit(clue_likely)), (True, False))
order = [u["rel"] for u in eq.by_urgency([(2, 0, 0, fixers[1]), (2, 1, 0, clue), (2, 2, 0, fixers[0]), (2, 3, 0, held), (2, 4, 0, heading)])]
check("supplying reads lead and the corrections stay behind with the other fixes", sorted(order[:2]), sorted([held["rel"], heading["rel"]]))
check("one slot is left to the never-read pages: held at the last slot while they wait and none runs",
      [eq.never_read_floor_held(*a) for a in ((1, 0, True), (0, 0, True), (2, 0, True), (1, 1, True), (1, 0, False))],
      [True, True, False, False, False])
check("three quarters of the slots, at least one", [eq.never_read_floor(n) for n in (13, 2, 1)], [9, 1, 1])
check("a wider floor holds solution reads until the never-read pages have it",
      [eq.never_read_floor_held(*a) for a in ((4, 0, True, 4), (5, 0, True, 4), (2, 2, True, 4), (3, 2, True, 4), (1, 4, True, 4), (1, 0, False, 4))],
      [True, False, True, False, False, False])
# 12-15 00:42-01:33: 89 fix and 40 never-read starts against 8 solution ones, no solution read running at any minute sampled: the
# never-read floor held solution reads while fix rereads (a share of their own) took the slots it left empty.
check("a fix reread waits while solution reads ready to start would take all the slots left; with room over, or none ready, it starts",
      [eq.fix_yields_to_solutions(*a) for a in ((1, 1), (3, 2), (2, 2), (1, 3), (0, 1), (0, 0), (5, 0))],
      [True, True, True, False, False, False, True])
check("rereads_room and fix_yields share one count of the solution reads ready",
      (hasattr(eq._Dispatch, "solutions_ready"), eq._Dispatch.solutions_ready_n), (True, None))
# 12-15: only_evidence dropped 1,763 of 1,766 "solution short ..." / "scan stale, answers missing" reads; 113 stood for a puzzle with a blank
# answer. Kept now when their edition is such a puzzle's page or prints its solution, with the scan they need; not for ever.
_days = {"ftcryptic": [D(1994, 4, 26)]}
_real_days, ss.unanswered_days = ss.unanswered_days, lambda series, now=None: _days.get(series, [])
ss._COUNTED.clear()
try:
    _own = {"rel": "GaleFT1994UKEnglish/1994-04-26", "reason": "scan stale, answers missing", "needs": ["GaleFT1994UKEnglish/1994-04-26"]}
    _host = {"rel": "GaleFT1994UKEnglish/1994-04-27", "reason": "solution short, read by other code", "needs": []}  # the next day: a host of the 04-26 puzzle
    _via = {"rel": "GaleFT1994UKEnglish/1994-06-01", "reason": "solution short, read by other code", "needs": ["GaleFT1994UKEnglish/1994-04-27"]}
    _no = {"rel": "GaleFT1994UKEnglish/1994-06-01", "reason": "solution short, read by other code", "needs": []}
    _other = {**_own, "reason": "inputs changed"}
    _undated = {"rel": "G/0", "reason": "scan stale, answers missing", "needs": ["G/1"]}
    _scan = {"rel": "GaleFT1994UKEnglish/1994-04-26", "reason": "scan stale", "kind": "scan"}
    _far = {"rel": "GaleFT1994UKEnglish/1994-07-01", "reason": "scan stale", "kind": "scan"}
    _sc, _rd = eq.only_evidence("ft", [_scan, _far], [_own, _host, _via, _no, _other, _undated])
    check("a solution read of a puzzle lacking answers, or of its host (own page or a needed one), is kept; the rest stay out",
          [u["rel"] + "|" + u["reason"][:12] for u in _rd], [_own["rel"] + "|scan stale, ", _host["rel"] + "|solution sho", _via["rel"] + "|solution sho"])
    check("the scan a kept read needs is kept, another stale scan is not", [u["rel"] for u in _sc], [_scan["rel"]])
    check("supplies counts its own puzzle and the ones it hosts", (ss.supplies("ft", _own), ss.supplies("ft", _host), ss.supplies("ft", _no), ss.supplies("nobody", _own)),
          (1, 1, 0, 0))
    _days["ftcryptic"] = []  # filled since: it is no longer kept (the plan drops it once read by the code in force, its row's key being current)
    ss._COUNTED.clear()
    check("a puzzle that got its answers no longer keeps its read", [u["rel"] for u in eq.only_evidence("ft", [], [_own, _host])[1]], [])
finally:
    ss.unanswered_days = _real_days
    ss._COUNTED.clear()
check("blanket solution reasons", eq.SOLUTION_BLANKET, ("solution short", "scan stale, answers missing"))
check("never_read_unit", [eq.never_read_unit(u) for u in (unit("read", "ft", "k/1", "2000-01-01"), held, unit("scan", "ft", "k/2", "2000-01-02"),
                                                         unit("read", "ft", "k/3", "2000-01-03", reason="never read (Gale fetch)"))],
      [True, False, False, True])

# gpu_fill picks the reads that can supply answers first, then goes on to the others (the GPU stays fed).
_none = lambda u: False
fills = [unit("read", "ft", "m/2003-05-24", "2003-05-24", rank=2, reason=corrective[0]),
         unit("read", "ft", "m/2003-05-31", "2003-05-31", rank=2, reason=supplies),
         unit("read", "ft", "m/2003-06-07", "2003-06-07", rank=1)]
cands = [(u, eq.key_of(u)) for u in fills]
check("the feed asks the VLM for each of them", [eq.fills_gpu(u) for u in fills], [True] * 3)
check("gpu_fill: in the queue's order without `prefer`", [u["rel"][2:] for u in eq.gpu_fill(cands, set(), set(), _none, _none, 0, False, 0, 2)],
      ["2003-05-24", "2003-05-31"])
supply = [(u, k) for u, k in cands if eq.solution_unit(u)]
check("gpu_fill: the reads that supply answers first, the rest after", [u["rel"][2:] for u in eq.gpu_fill(cands, set(), set(), _none, _none, 0, False, 0, 3, prefer=supply)],
      ["2003-05-31", "2003-05-24", "2003-06-07"])
check("gpu_fill: with none ready the others fill, so the GPU stays fed",
      [u["rel"][2:] for u in eq.gpu_fill(cands, set(), set(), _none, _none, 0, False, 0, 3, prefer=[x for x in supply if x[0]["rel"] == "m/none"])],
      ["2003-05-24", "2003-05-31", "2003-06-07"])

# A read whose heading is linked now for a puzzle with NO answers (answers linked) leads the other solution units, whatever its
# rank or date: 12-06, 23 Telegraph puzzles whose solution page had just been scanned stood at plan places 3,000+ behind ~1,960
# "blank lights" rereads of puzzles already mostly answered.
linked = unit("read", "telegraph", "n/1977-03-11", "1977-03-11", rank=1, reason="Gale Telegraph page printing the solution of an unanswered puzzle",
              serves=1, likely={fa.LIKELY[0]: 1})
linked_old = unit("read", "telegraph", "n/1959-01-02", "1959-01-02", rank=2, reason="inputs changed", likely={fa.LIKELY[0]: 1})
short_grid = unit("read", "times", "o/2012-05-04", "2012-05-04", rank=0, reason=held["reason"], serves=1)
short_likely = unit("read", "times", "o/2012-05-05", "2012-05-05", rank=0, reason="inputs changed", likely={fa.LIKELY[2]: 1})
mend_blank = unit("read", "times", "o/2012-05-06", "2012-05-06", rank=0, reason="inputs changed", likely={fa.LIKELY[3]: 1})
check("supplies_answerless: only a solution unit predicted by answers linked",
      [eq.supplies_answerless(u) for u in (linked, linked_old, short_grid, short_likely, mend_blank, unit("scan", "telegraph", "n/1977-03-12", "1977-03-12", serves=1))],
      [True, True, False, False, False, False])
order = [u["rel"] for u in eq.by_urgency([(0, 0, 0, short_grid), (0, 1, 0, short_likely), (1, 2, 0, mend_blank), (2, 3, 0, linked_old), (1, 4, 0, linked)])]
check("answers linked reads lead every other solution unit, then the order stands", sorted(order[:2]), sorted([linked["rel"], linked_old["rel"]]))
check("the other solution units follow, the one that mends blank clues last", (sorted(order[2:4]), order[4]),
      (sorted([short_grid["rel"], short_likely["rel"]]), mend_blank["rel"]))

# The check of a model's solve against its printed solution (reason flagged `checks`): the last tier, no solution unit, not even where its
# edition serves an unanswered puzzle; every other work stands ahead of it, and it takes no slot a solution read leads with.
mp = fix_reasons.registered()["20261231_2359_z_model_print"]
check("the model-print reason is flagged checks, answers-only, kept", (mp.checks, mp.solution_fix, mp.kept, mp.text in eq.CHECKS_MODEL), (True, True, True, True))
check("it is an answers-only reread (SOLUTION_FIXES) yet no solution reason", (mp.text in fa.SOLUTION_FIXES, eq.solution_reason(mp.text)), (True, False))
chk = unit("read", "times", "k/1981-01-24", "1981-01-24", rank=2, reason=mp.text, serves=1)
check("a model-print read is no solution unit, not even where its edition serves", (eq.solution_unit(chk), eq.reads_published_solution(chk)), (False, False))
check("nor a corrector", mp.text in eq.CORRECTS_HELD, False)
never = unit("read", "times", "k/1981-01-25", "1981-01-25", rank=1, reason="never read")
check("its tier is the last", (eq.urgency_tier(chk), eq.urgency_tier(chk, {("times", "k/1981-01-24")}), eq.urgency_tier(never)), (5, 5, 4))
order = [u["rel"] for u in eq.by_urgency([(2, 0, 0, chk), (2, 1, 0, never), (2, 2, 0, clue), (2, 3, 0, fixers[0]), (2, 4, 0, held), (2, 5, 0, heading)])]
check("it sorts after every other unit", order[-1], chk["rel"])
# due(): a model-solved puzzle's row whose verdict links its solution and records no check; once the read records one (answers-only,
# answersTried, printChecked) or the row's last read was answers-only, it is not due again.
due = mp.due
real_model, real_defer = fa.filed_model, fa.deferring_reason
fa.filed_model = lambda series, number: number == 1
fa.deferring_reason = lambda row: None
v1 = {"id": "times-1", "number": 1, "solutionFrom": "d leaf 0", "solution": {"lights": 4, "accepted": 4}}
row = {"edition": "x/1990-01-01", "verdicts": [v1]}
check("due for a model-solved puzzle with its solution page held", due(row), True)
check("not for a puzzle that is not model-solved", due({**row, "verdicts": [{**v1, "id": "times-2", "number": 2}]}), False)
check("not once the check is recorded or the page was not found",
      [due({**row, "verdicts": [{**v1, **mark}]}) for mark in ({"answersOnly": True}, {"answersTried": True}, {"printChecked": True},
                                                                {"solutionFrom": None}, {"refused": "x"}, {"wrongGrid": "other"})], [False] * 6)
check("not for a row whose last read was answers-only (full_row's copy)", due({**row, "answersOnlyAt": "2026-12-01T00:00:00+00:00"}), False)
fa.deferring_reason = lambda row: "inputs changed"
check("it yields to another reason due for the row", due(row), False)
fa.filed_model, fa.deferring_reason = real_model, real_defer

shutil.rmtree(_home, ignore_errors=True)
if failed:
    sys.exit(1)
print("ok")
