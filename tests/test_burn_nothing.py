#!/usr/bin/env python3
# Does the burn stop paying for what changes nothing, and say so when it does?
#
#     python3 tests/test_burn_nothing.py
#
# 12-10: 233 of 2,996 burn sessions were repeats of a puzzle another session had just annotated (the batch held
# the first run's files and the start reset dropped them), and one clue was asked for `features` at every burn
# start, five paid runs, the same "nothing to change" each time. tools/burn_nothing.py classes the sessions;
# tools/asked_nothing.py remembers an answered ask against its inputs.
import datetime
import json
import os
import pathlib
import sys
import tempfile

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _path  # puts tools/ on sys.path
from _check import label_last as check, fails


tmp = pathlib.Path(tempfile.mkdtemp())
os.environ["ASKED_NOTHING_FILE"] = str(tmp / "asked.json")
import burn_nothing as N
import asked_nothing as A
import puzzle_paths

# ---- the classes ---------------------------------------------------------------------------------------------
T0 = datetime.datetime(2026, 12, 10, 20, 0, tzinfo=datetime.timezone.utc)


def sess(minute, prompt, usd=0.30, wrote=True, ended=True, failed=False):
    return {"start": T0 + datetime.timedelta(minutes=minute), "end": T0 + datetime.timedelta(minutes=minute + 2),
            "usd": usd, "first_user": prompt, "wrote": wrote,
            "checked": True, "last_check_failed": failed, "ended": ended}


SOLO = "Annotate the crossword {} in this repo, whose clues and answers are in tools/_puzzle_{}.json."
sessions = [
    sess(0, SOLO.format("telegraph-15786", "telegraph-15786")),                 # first hints
    sess(30, SOLO.format("telegraph-15786", "telegraph-15786")),                # the same puzzle again: a repeat
    sess(31, SOLO.format("times-1", "times-1"), wrote=False),                   # answered "nothing to change"
    sess(32, SOLO.format("times-2", "times-2"), failed=True),                   # output the checker refused
    sess(33, SOLO.format("times-3", "times-3"), ended=False),                   # killed at a restart
    sess(34, "In this repo, add the missing `features` to every annotated clue in x.json"),   # a field backfill
    sess(35, "Some other prompt"),                                              # not the burn's work
]
got = [c for c, _ in N.classify(sessions, {})]
check(got, ["first_hints", "repeat", "no_change", "thrown_invalid", "cut_off", "redo_passing", "other"], "classes")
res = N.summarise(N.classify(sessions, {}))
check(res["calls"], 6, "sessions counted, others left out")
check(res["nothing_calls"], 4, "four of the six changed nothing")
check(res["nothing_share"], round(4 / 6, 4), "the share of spend that changed nothing")
check(N.item(res)["key"], "nothing", "a share over NOTHING_MAX is a waste item")
check(N.item(N.summarise([("first_hints", 10.0), ("repeat", 0.2)])), None, "a small share raises nothing")
# A repeat is only a repeat of a run that finished a good file: a first run thrown away does not make the second one a repeat.
again = [sess(0, SOLO.format("x-1", "x-1"), failed=True), sess(5, SOLO.format("x-1", "x-1"))]
check([c for c, _ in N.classify(again, {})], ["thrown_invalid", "first_hints"], "a retry of a refused run is first hints")

# ---- what landed decides whether a later run was waste --------------------------------------------------------


def commit(minute, subject, *ids):
    at = int((T0 + datetime.timedelta(minutes=minute)).timestamp())
    return "".join([f"\0{at}\t{subject}\n\n", *(f"puzzles/x/2000/{i}.json\n" for i in ids)])


def classes(minutes, *commits):
    runs = [sess(m, SOLO.format("y-1", "y-1")) for m in minutes]
    return [c for c, _ in N.classify(runs, N.parse_landings("".join(reversed(commits))))]


check(classes([0, 10], commit(4, "Reopen y-1 3-down", "y-1"), commit(20, "Annotate y-1", "y-1")),
      ["first_hints", "reopened"], "the solve a reopening asked for, landed")
check(classes([10], commit(-60, "Reopen y-1 3-down", "y-1"), commit(20, "Annotate y-1", "y-1")),
      ["reopened"], "a reopening from before the window")
check(classes([0, 10], commit(4, "Reopen y-1 3-down", "y-1")), ["first_hints", "repeat"],
      "a reopened solve that landed nothing")
check(classes([0, 10], commit(4, "Annotate y-1", "y-1"), commit(20, "Update y-1", "y-1")),
      ["first_hints", "repeat"], "nothing of the second run landed: another job's commit is not its work")
check(classes([0, 10], commit(80, "Annotate 2 puzzles", "y-1", "y-2"), commit(100, "Annotate 7 puzzles", "y-1")),
      ["first_hints", "second_run"], "both runs landed, in batches that name no id")
check(classes([0, 10], commit(14, "Annotate y-1", "y-1")), ["first_hints", "repeat"],
      "one commit for two runs: the first run's work was dropped")
check(classes([0, 200], commit(204, "Annotate y-1", "y-1")), ["first_hints", "repeat"],
      "the first run never landed, so the second is the cost of that, though it landed")
check(classes([0, 200, 400], commit(204, "Annotate y-1", "y-1"), commit(404, "Annotate y-1", "y-1")),
      ["first_hints", "repeat", "second_run"], "one dropped run is charged once")

# ---- one transcript ------------------------------------------------------------------------------------------
tr = tmp / "s.jsonl"
rows = [
    {"type": "user", "timestamp": "2026-12-10T20:00:00Z", "message": {"content": SOLO.format("a-1", "a-1")}},
    {"type": "assistant", "timestamp": "2026-12-10T20:00:05Z", "message": {"id": "m1", "model": "x", "usage": {}, "content": [
        {"type": "tool_use", "id": "t1", "name": "Write", "input": {"file_path": "/w/tools/_ann_a-1.json", "content": "{}"}},
        {"type": "tool_use", "id": "t2", "name": "Bash", "input": {"command": "python3 tools/annotate_check.py a-1"}}]}},
    {"type": "user", "timestamp": "2026-12-10T20:00:09Z", "message": {"content": [
        {"type": "tool_result", "tool_use_id": "t2", "content": "annotate_check a-1: 2 ERROR, 1 warn"}]}},
    {"type": "cost-state", "totalCostUSD": 0.5},
]
tr.write_text("".join(json.dumps(r) + "\n" for r in rows))
s = N.read(tr)
check((s["wrote"], s["checked"], s["last_check_failed"], s["ended"], s["usd"]), (True, True, True, True, 0.5),
      "a transcript's facts: wrote, last check failed, exited by itself, billed")
tr.write_text("".join(json.dumps(r) + "\n" for r in rows[:-1]))
check(N.read(tr)["ended"], False, "no cost-state: the run never exited by itself (killed)")
check(N.read(tr)["usd"], None, "...and a model with no price: its cost is unknown, not $0")
part = N.summarise([("first_hints", 10.0), ("repeat", None)])
check((part["usd"], part["calls"], part["unpriced"]), (10.0, 1, 1), "a session of unknown cost is counted apart from the shares")
# A check the run's hook ran on its Write is its check too.
hooked = [rows[0], {"type": "assistant", "timestamp": "2026-12-10T20:00:05Z", "message": {"id": "m1", "model": "x", "usage": {}, "content": [
    {"type": "tool_use", "id": "t1", "name": "Write", "input": {"file_path": "/w/tools/_ann_a-1.json", "content": "{}"}}]}},
    {"type": "attachment", "timestamp": "2026-12-10T20:00:09Z", "attachment": {
        "type": "hook_additional_context", "hookName": "PostToolUse:Write", "hookEvent": "PostToolUse", "toolUseID": "t1",
        "content": ["annotate_check.py a-1 ran on the file you just wrote; its report:\nannotate_check a-1: 2 ERROR, 1 warn"]}}]
tr.write_text("".join(json.dumps(r) + "\n" for r in hooked))
s = N.read(tr)
check((s["wrote"], s["checked"], s["last_check_failed"]), (True, True, True), "a hook's report counts as the run's last check")

# ---- a field's "nothing to change" is asked once -------------------------------------------------------------
puzzle_paths.PUZZLE_DIR = tmp / "puzzles"
pid = "independent-12429"
folder = puzzle_paths.PUZZLE_DIR / puzzle_paths.series_folder(pid) / "2020"
folder.mkdir(parents=True)
(folder / f"{pid}.json").write_text(json.dumps({"entries": [{"id": "1-across", "clue": "Clue (5)"}]}))
A.rules_version = lambda: "rules-1"
check(A.unheld("features", [pid]), [pid], "never asked: offered")
A.record("features", [pid])
check(A.unheld("features", [pid]), [], "asked and answered 'nothing to change': not offered again")
check(A.unheld("explanation.surface", [pid]), [pid], "held for that field only")
(folder / f"{pid}.json").write_text(json.dumps({"entries": [{"id": "1-across", "clue": "Clue changed (5)"}]}))
check(A.unheld("features", [pid]), [pid], "the puzzle changed: asked again")
A.record("features", [pid])
A.rules_version = lambda: "rules-2"
check(A.unheld("features", [pid]), [pid], "the rules changed: asked again")
check(A.record("features", ["independent-99999"]), 0, "a puzzle this tree does not hold is not recorded")

# ---- a features backfill's "nothing to flag" is the empty block, written in code --------------------------------
import empty_features
pz = {"entries": [
    {"number": 22, "direction": "across", "annotation": {"definitions": [{"text": "d", "at": 0}]}},            # no block
    {"number": 1, "direction": "down", "annotation": {"definitions": [], "features": {"aptDefinition": True}}},  # has one
    {"number": 2, "direction": "down", "annotation": {"withheld": "garbled"}},                                 # withheld
    {"number": 3, "direction": "down"},                                                                        # no hint
]}
check(empty_features.mend(pz), ["22-across"], "only a written hint with no features block is given one")
check(pz["entries"][0]["annotation"]["features"], {"aptDefinition": False}, "the block is the one no-flag clue stores")
check(pz["entries"][1]["annotation"]["features"], {"aptDefinition": True}, "a block that exists is left as it is")
check(empty_features.mend(pz), [], "written once")

# ---- rushing raises parallelism only -------------------------------------------------------------------------
from unittest import mock
import burn_pace
import prereset_plan
from test_planner_backlog import BACKLOG_CASES


class Tripped:
    """Stands in for each of the plan's names about rushing: any use of it raises."""
    def _use(self, *a, **k):
        raise AssertionError("the queue's selection asked about rushing")
    __call__ = __getattr__ = __fspath__ = __rtruediv__ = __eq__ = __bool__ = __str__ = __format__ = _use


rush_names = [n for n in vars(burn_pace) if "rush" in n.lower()]
rows, *held_out = BACKLOG_CASES[0][:4]
queued = [p["id"] for p in prereset_plan.backlog(rows, *held_out)]
with mock.patch.multiple(burn_pace, **{n: Tripped() for n in rush_names}):
    try:
        rushed = [p["id"] for p in prereset_plan.backlog(rows, *held_out)]
    except AssertionError as err:
        rushed = str(err)
check((bool(queued), "rush_active" in rush_names, [n for n in vars(prereset_plan) if "rush" in n.lower()], rushed),
      (True, True, [], queued),
      "the queue's selection (backlog) takes no rush input: rushing does not lower the bar for what is queued")

sys.exit(1 if fails else (print("BURN NOTHING PASSED") or 0))
