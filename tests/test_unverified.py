#!/usr/bin/env python3
# Is a model-solved puzzle told truthfully what is unverified about it? A prize puzzle awaiting its key
# says so; an old scan says we haven't found the printed solution; where some answers are printed the
# page says how many; one or two ours beside a printed rest is "a few"; a puzzle whose every answered
# light is printed is not unverified. Every puzzle here is invented.
#
#     python3 tests/test_unverified.py
import datetime
import os
import sys
from pathlib import Path

os.chdir(Path(__file__).resolve().parent.parent / "tools")
import _path  # puts tools/ on sys.path
import provenance
import build_seo_pages as seo

fails = 0


def same(what, have, want):
    global fails
    ok = have == want
    fails += not ok
    print(("ok   " if ok else "FAIL ") + what + ("" if ok else f": expected {want!r}, got {have!r}"))


def puzzle(date, n=10, printed=0, blank=(), detail=None, series_id="cryptic-30066"):
    entries = [{"number": i + 1, "direction": "across", "position": {"x": 0, "y": i}, "length": 5,
                "clue": {"text": f"c{i}", "enumeration": "5"},
                **({} if i in blank else {"solution": "ABCDE"})} for i in range(n)]
    sols = {"origin": "model", "model": "opus", "date": "2026-12-01", "check": "x",
            **({"printed": {f"{i + 1}-across": "ABCDE" for i in range(printed)}} if printed else {}),
            **(detail or {})}
    return {"id": series_id, "date": date, "entries": entries, "solutions": sols}


today = datetime.date.today()
recent = (today - datetime.timedelta(days=5)).isoformat()
old = "1954-03-02"

u = provenance.unverified(puzzle(recent))
same("a recent puzzle with no printed answer awaits its key", u and u["kind"], "prize")
same("...and the index says so", provenance.index_kind(puzzle(recent)), "prize")
same("an old scan is not awaiting anything", provenance.unverified(puzzle(old))["kind"], "scan")
same("...the index says plain True", provenance.index_kind(puzzle(old)), True)
same("a Penguin-style book keeps its own kind", provenance.unverified(puzzle(old, detail={"officialKey": "never"}))["kind"], "never")
u = provenance.unverified(puzzle(old, printed=4))
same("a scan with some printed counts them", (u["kind"], u["paper"], u["ours"]), ("scan", 4, 6))
u = provenance.unverified(puzzle(old, printed=9))
same("all but one printed is 'few'", (u["kind"], u["paper"], u["ours"]), ("few", 9, 1))
same("...the index says few", provenance.index_kind(puzzle(old, printed=8)), "few")
same("a blank light is not counted as ours", provenance.unverified(puzzle(old, printed=9, blank=(9,))), None)
same("a puzzle no model solved is not unverified",
     provenance.unverified({**puzzle(old), "solutions": {"origin": "published"}}), None)
same("(mirror) none of it is False in the index", provenance.index_kind({**puzzle(old), "solutions": {"origin": "published"}}), False)

def graded(printed=0, **origins):
    """A model's solve with `printed` lights of the paper's, then `origins` = {origin: how many} graded against
    a copy of that origin."""
    marks, i = {}, printed
    for origin, count in origins.items():
        for _ in range(count):
            marks[f"{i + 1}-across"] = origin.replace("__", "+").replace("_", "-")
            i += 1
    return puzzle(old, printed=printed, detail={"graded": marks})


same("the shim counts the paper's answers", provenance.shim_facts(puzzle(old, printed=4)), {"printedAnswers": 4})
same("...a write-up's apart, naming it", provenance.shim_facts(graded(fifteensquared=3)),
     {"writeupAnswers": 3, "writeupFrom": ["fifteensquared"]})
same("...each of a mixed puzzle's", provenance.shim_facts(graded(4, fifteensquared=2, bigdave44=1)),
     {"printedAnswers": 4, "writeupAnswers": 3, "writeupFrom": ["bigdave44", "fifteensquared"]})
same("a copy that is the paper's counts as the paper's, alone or beside a write-up",
     provenance.shim_facts(graded(archiveorg=1, guardian_page=1, canberra=1, fifteensquared__guardian_page=1)),
     {"printedAnswers": 4})
same("(mirror) a puzzle with none printed carries nothing", provenance.shim_facts(puzzle(old)), {})


# A graded light whose copy the crossings refuted is ours: neither the paper's nor the write-up's.
p = puzzle(old, detail={"graded": {"1-across": "fifteensquared", "2-across": "archiveorg",
                                   "3-across": "fifteensquared", "4-across": "canberra"},
                        "refuted": {"3-across": "fifteensquared", "4-across": "canberra"}})
same("a refuted light counts for nobody else", provenance.shim_facts(p),
     {"printedAnswers": 1, "writeupAnswers": 1, "writeupFrom": ["fifteensquared"]})
same("...and is one of ours", provenance.unverified(p)["ours"], 8)


def note(p):
    return seo.unverified_note("Times", provenance.unverified(p))


n = note(puzzle(recent))
same("prize wording for a recent puzzle only", "prize crossword" in n and "switches to them" in n, True)
n = note(puzzle(old))
same("an old scan says the printed solution is not found, with no prize talk",
     "haven't found the printed solution" in n and "prize" not in n and "switches" not in n, True)
n = note(puzzle(old, printed=4))
same("printed answers are counted", "The paper's own answers confirm 4 of 10 answers. The other 6 are our own solve" in n, True)
n = note(graded(timesforthetimes=9))
same("a write-up's answers are never the paper's; one left is singular",
     n.startswith("Timesforthetimes's write-up gives 9 of 10 answers. The other one is our own solve: it fits"), True)
same("...with no word of the paper's answers", "paper's own" in n, False)
n = note(graded(4, fifteensquared=3))
same("a mixed puzzle counts each source apart",
     n.startswith("The paper's own answers confirm 4 of 10 answers and fifteensquared")
     and "write-up gives 3 more. The other 3 are our own solve" in n, True)
n = note(graded(bigdave44=2, fifteensquared=3))
same("two write-ups are both named",
     n.startswith("The bigdave44 and fifteensquared write-ups give 5 of 10 answers."), True)

print("unverified: all checks passed" if not fails else f"unverified: {fails} FAILED")
sys.exit(1 if fails else 0)
