#!/usr/bin/env python3
# A hinted puzzle whose model solve left a light blank is solved once more, and once only on the same inputs.
#
#     python3 tests/test_second_solve.py
import contextlib
import copy
import io
import json
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import _path  # puts tools/ on sys.path
tmp = Path(tempfile.mkdtemp())
os.environ.update(FAILED_INPUTS_FILE=str(tmp / "ledger.json"), FAILED_INPUTS_PUZZLES=str(tmp / "puzzles"),
                  FAILED_INPUTS_CACHE=str(tmp / "cache.json"))
from _check import indented as check, fails
from _planner import _row
import annotate_check
import apply_solution
import failed_inputs as fi
import prereset_plan as pp
import provenance
import puzzle_io
import solutions_wanted

solutions_wanted.COLD_HOLD = tmp / "hold.tsv"
solutions_wanted.COLD_HOLD.write_text("", encoding="utf-8")
PID = "times-1"
FILE = tmp / "puzzles" / "times" / "1999" / f"{PID}.json"
FILE.parent.mkdir(parents=True)


def entry(n, direction, x, y, clue, answer):
    return {"number": n, "direction": direction, "position": {"x": x, "y": y}, "length": 3,
            "clue": {"text": clue, "enumeration": "3"}, **({"solution": answer} if answer else {}),
            "annotation": {"definitions": [{"text": clue.split()[0], "at": 0}]}}


def puzzle(**solutions):
    """CAT across the top, COT and TEN down from its ends, and the blank light (TIN) across the foot."""
    return {"id": PID, "series": "times", "number": 1, "name": "Times 1", "date": "1999-01-01",
            "dimensions": {"cols": 3, "rows": 3},
            "solutions": {"origin": "model", "model": "opus", "date": "2026-12-05", "check": "c",
                          "partial": ["3-across"], **solutions},
            "entries": [entry(1, "across", 0, 0, "Pet animal", "CAT"), entry(1, "down", 0, 0, "Bed for child", "COT"),
                        entry(2, "down", 2, 0, "Number of fingers", "TEN"), entry(3, "across", 0, 2, "Metal can", None)]}


def write(p):
    FILE.write_text(json.dumps(p), encoding="utf-8")


def row(p, **extra):
    missing = len(puzzle_io.unannotated_clues(p))
    return {"id": p["id"], "series": "times", "date": p["date"], "annotated": not missing,
            **({"unannotated": missing} if missing else {}), "hasSolutions": False, "partial": 1, "modelPartial": True,
            **extra}


def queue(rows=None):
    """The burn's queue off the file and the ledger as they stand."""
    data = fi.load()
    p = json.loads(FILE.read_text(encoding="utf-8"))
    return [r["id"] for r in pp.backlog(rows or [row(p)], fi.skipped(data, "annotate"), fi.skipped(data, "solve"),
                                        read=lambda pid: p if pid == PID else None)]


def record(kind="solve", withdrawn=False):
    with contextlib.redirect_stdout(io.StringIO()):
        fi.cmd_record(SimpleNamespace(kind=kind, id=PID, reason="3-across: its definition is mid-clue", judged=True,
                                      hold=False, withdrawn=withdrawn))


write(puzzle())
check("a hinted puzzle with a blank light is queued", queue() == [PID])
check("its run solves it first, and the launch finds it something to do",
      fi.retry_owed(puzzle()) and not annotate_check.nothing_due(puzzle()))
record()
check("a second try that came out partial is not bought again on the same inputs", queue() == [])
check("nor started from a stale queue", annotate_check.nothing_due(puzzle()))
moved = puzzle()
moved["entries"][2]["solution"] = "TON"
write(moved)
check("a crossing answer that changed queues it again", queue() == [PID] and not annotate_check.nothing_due(moved))
record()
check("and that try is on record too", queue() == [])

write(puzzle())
fi.save({"annotate": {}, "solve": {}})
record("annotate")
check("one whose hints were refused is held by the annotate ledger", queue() == [])

# Holds.
fi.save({"annotate": {}, "solve": {}})
solutions_wanted.COLD_HOLD.write_text(f"{PID}\t9999-01-01\twhy\tall\n", encoding="utf-8")
check("a puzzle held from everything is never queued", queue() == [])
solutions_wanted.COLD_HOLD.write_text(f"{PID}\t9999-01-01\twhy\n", encoding="utf-8")
cold = pp.cold_hold([row(puzzle())])
check("one whose solution is being looked for is kept out by the cold hold, as print_backlog passes it",
      cold == {PID} and pp.backlog([row(puzzle())], cold, read=lambda _: puzzle()) == [])
solutions_wanted.COLD_HOLD.write_text("", encoding="utf-8")

# A light no solve is asked for.
withheld = puzzle()
del withheld["entries"][3]["annotation"]
withheld["entries"][3]["annotationWithheld"] = {"why": "mid-clue", "clue": "Metal can"}
write(withheld)
check("a blank light withheld from hints is not asked again", queue() == [])
aside = puzzle(setAside={"3-across": "TAN"})
write(aside)
check("nor one set aside for a misread scan answer, which no fill can write",
      queue() == [] and annotate_check.nothing_due(aside))
# Whoever left the light blank: a blog's partial key, or a solve with an answer taken off since.
for said, solutions in (("a blog's key", {"origin": "blog", "blog": "x", "partial": ["3-across"]}),
                        ("a reopened light", {"origin": "model", "model": "opus", "reopened": ["3-across"]})):
    other = {**puzzle(), "solutions": solutions}
    write(other)
    fi.save({"annotate": {}, "solve": {}})
    bare = {k: v for k, v in row(other).items() if k not in ("modelPartial", "partial")}
    check(f"a hinted puzzle with a light left blank by {said} is queued, and has that to do",
          queue([bare]) == [PID] and not annotate_check.nothing_due(other)
          and [r["id"] for r in pp.queueable([bare])] == [PID])
    record()
    check("... once on the same inputs", queue([bare]) == [] and annotate_check.nothing_due(other))
check("not one whose blank light no solve may fill",
      queue([{**bare, "unsourced": 1}]) == [] and queue([{**bare, "writeupKeyed": True}]) == [])
fi.save({"annotate": {}, "solve": {}})
write(puzzle())

# Order: behind every puzzle with no hints.
rows = [row(puzzle(), date="1949-12-01"),
        {**row(puzzle(), date="1949-12-02"), "id": "times-2", "annotated": False, "unannotated": 1},
        _row("times-3", "1940-01-01", solved=False), _row("times-4", "1940-01-02")]
want = ["times-4", "times-3", "times-2", PID]
check("second solves are queued after every puzzle with no hints", queue(rows) == want)
order, pins, _ = pp.head_of_queue([r["id"] for r in rows], [], rows, mostly=(PID,))
check("and stay there once the head is chosen", [*pins, *(p for p in order if p not in pins)] == want)
order, pins, _ = pp.head_of_queue([PID, "times-3"], [], rows, asked=(PID,))
check("but for a hand request", pins[0] == PID)

# The fill of a second solve: what was filed stays as it was, and the filled light alone is due a hint.
before, wrote = puzzle(), []
write(before)
fill = tmp / "fill.json"
fill.write_text(json.dumps({"1-across": {"answer": "CAT", "definition": "Pet animal"},
                            "1-down": {"answer": "COT", "definition": "Bed"},
                            "2-down": {"answer": "TEN", "definition": "Number"},
                            "3-across": {"answer": "TIN", "definition": "Metal"}}), encoding="utf-8")
apply_solution.write_puzzle_file = lambda path, p, **_: wrote.append(copy.deepcopy(p)) or path
apply_solution.check_sources = lambda *_, **__: []
sys.argv = ["apply_solution.py", PID, "--fill", str(fill), "--model", "opus", "--no-reindex"]
with contextlib.redirect_stdout(io.StringIO()) as said:
    try:
        apply_solution.main()
    except SystemExit as end:
        print(end)
check("the second solve's fill is written" + ("" if wrote else ": " + said.getvalue()), len(wrote) == 1)
after = wrote[0] if wrote else before
check("every hint and answer on file is unchanged", after["entries"][:3] == before["entries"][:3])
check("the blank light is filled, and it alone is owed a hint",
      after["entries"][3].get("solution") == "TIN" and annotate_check.to_write(after, None) == ["3-across"])
check("no light is listed as left blank", provenance.model_partial(after) == [])

sys.exit(1 if fails else 0)
