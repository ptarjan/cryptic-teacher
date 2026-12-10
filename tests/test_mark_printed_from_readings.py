#!/usr/bin/env python3
# tools/mark_printed_from_readings.py marks a model-solved file's light printed where the stored reading agrees,
# never a clue-solved light, and skips a reading it cannot tell from our own words. Pure functions on fixtures.
#
#     python3 tests/test_mark_printed_from_readings.py
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as archive
import mark_printed_from_readings as M
import provenance

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


def puzzle(sols, solutions=None):
    lights = [(1, "across", 0, 0, 3), (1, "down", 0, 0, 3), (2, "down", 2, 0, 3), (4, "across", 0, 2, 3)]
    return {"id": "times-1", "source": {"acquiredBy": archive.TOOL}, "dimensions": {"cols": 3, "rows": 3},
            **({"solutions": solutions} if solutions is not None else {}),
            "entries": [{"number": n, "direction": d, "position": {"x": x, "y": y}, "length": k,
                         "clue": {"text": "c", "enumeration": str(k)}, "solution": s}
                        for (n, d, x, y, k), s in zip(lights, sols)]}


def model(printed):
    return {"origin": "model", "model": "opus", "date": "2026-10-04", "printed": printed,
            "check": f"4 entries; agrees with the {len(printed)} answers the paper printed"}


held = puzzle(["BAT", "BAD", "TOE", "DOE"], model({"1-across": "BAT"}))
agreed, why = M.mark(held, puzzle(["BAT", "BAD", "TOE", "DOT"]))
check("a raw reading's agreeing lights of ours are marked printed, the one it reads otherwise is not",
      why is None and agreed == {"1-down": "BAD", "2-down": "TOE"}
      and held["solutions"]["printed"] == {"1-across": "BAT", "1-down": "BAD", "2-down": "TOE"}
      and held["entries"][3]["solution"] == "DOE")
check("the check's count follows", provenance.PRINTED_COUNT.search(held["solutions"]["check"])[1] == "3")
agreed, why = M.mark(held, puzzle(["BAT", "BAD", "TOE", "DOT"]))
check("marking again marks nothing (idempotent)", why is None and agreed == {})

held = puzzle(["BAT", "BAD", "TOE", "DOE"], model({"1-across": "BAT"}))
copy_of_held = puzzle(["BAT", "BAD", "TOE", "DOE"], model({"1-across": "BAT", "4-across": "DOE"}))
agreed, why = M.mark(held, copy_of_held)
check("a reading with model detail counts only the lights in its own printed", agreed == {"4-across": "DOE"})
agreed, why = M.mark(puzzle(["BAT", "BAD", "TOE", "DOE"], model({"1-across": "BAT"})),
                     puzzle(["BAT", "BAD", "TOE", "DOE"], {"origin": "model", "model": "opus"}))
check("a reading with model detail and no printed is skipped", agreed == {} and why is not None)
agreed, why = M.mark(puzzle(["BAT", "BAD", "TOE", "DOE"], {"origin": "published"}), puzzle(["BAT", "BAD", "TOE", "DOE"]))
check("a file no model solved is skipped", agreed == {} and why is not None)

print("FAILED" if fails else "ok")
raise SystemExit(1 if fails else 0)
