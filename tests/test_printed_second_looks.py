"""PRINTED_SECOND_LOOKS: a printed light leaves solutions.looked and .reopened at write time; its refused rows are due."""
import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa
import fix_reasons
import provenance

fails = 0


def check(name, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + name)
    fails += 0 if ok else 1


LOOK = {"answer": "ABD", "sure": 1, "flag": False}
puzzle = {"solutions": {"printed": {"1-across": "ABC"}, "looked": {"1-across": LOOK, "2-down": dict(LOOK)},
                        "reopened": {"1-across": "ABD"}}}
dropped = provenance.drop_second_looks(puzzle)
check("the printed light is dropped from looked and reopened", dropped == {"1-across"}
      and list(puzzle["solutions"]["looked"]) == ["2-down"] and "reopened" not in puzzle["solutions"])
check("a second call drops nothing", provenance.drop_second_looks(puzzle) == set())
check("no printed list drops nothing", provenance.drop_second_looks({"solutions": {"looked": {"1-across": LOOK}}}) == set())

reason = fix_reasons.registered()["20261231_2359_printed_second_looks"]
check("reason ranked", reason.text in fa.RANKS and reason.rank == 2)
msg = "refusing to write ftcryptic-9836: PROV solutions.looked second-solved 3-down, whose answer the paper printed"
row = {"edition": "GaleFT1998UKEnglish/1998-11-11", "readAt": "2026-12-10T21:50:00+00:00", "inputs": "x",
       "scan": {"date": "1998-11-11", "item": "GaleFT1998UKEnglish", "puzzles": [], "solutions": []},
       "verdicts": [{"number": 9836, "leaf": 0, "id": "ftcryptic-9836", "refusedWrite": msg}]}
check("a row refused for it is due", bool(reason.due(row)))
reopened = "refusing to write x: PROV solutions.reopened sends 1-across to be solved again, but the paper printed its answer"
check("...also the re-solve ticket", bool(reason.due(dict(row, verdicts=[{"refusedWrite": reopened}]))))
check("a row read after the push is not due", not reason.due(dict(row, readAt="2999-01-01T00:00:00+00:00")))
check("another refusal is not due", not reason.due(dict(row, verdicts=[{"refusedWrite": "refusing to write x: SHAPE y"}])))
raise SystemExit(1 if fails else 0)
