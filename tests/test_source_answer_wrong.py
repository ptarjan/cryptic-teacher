#!/usr/bin/env python3
# Does the corpus still hold the letters SOURCE_ANSWER_WRONG says it holds, and
# does the table still do anything?
#
#     python3 tests/test_source_answer_wrong.py
#
# source_rows.SOURCE_ANSWER_WRONG names answers the PAPER got wrong: cell (4,8)
# of cryptic 23,053, where the Guardian's own key holds T in both lights that
# cross there and its clues give R. Nothing else in this repo can notice that —
# the two lights agree with each other, so CROSS is silent, and both hold the
# letters their enumerations count, so LENGTH is silent — which is why the
# correction is a table and not a file edit: carry_recovered_clues carries clue
# text across a re-fetch and nothing carries a solution, so without the table one
# deliberate re-fetch would restore the paper's letter and no check would go red.
#
# Liveness — is the source STILL serving the wrong answer, or has the paper
# fixed it and left a stale key behind? — cannot be asked here. Nothing in this
# repo's tests touches the network (see .github/workflows/tests.yml), so it is
# asked at fetch time instead: correct_source_answers rewrites only an answer
# that arrives as the table's `served` value and prints a STALE warning for
# anything else, including the corrected value itself. That warning is the
# liveness check, and the fourth property below is the test of it. Last confirmed
# live by hand on 2026-09-18: /crosswords/prize/23053 serves GETSTEADY and
# XETOPHILY.
#
# What IS provable offline, and is proved here: every key names a real entry of
# a real puzzle whose stored answer is the corrected one; the table corrects
# something (served != corrected, same length, bare letters both); the
# correction actually happens on a page serving the wrong value; a page serving
# anything else is left alone and named; and — the reason the table exists —
# putting the paper's letters back into the stored puzzle leaves every corpus
# check silent.
import copy
import io
import os
import re
import sys
import zlib
from contextlib import redirect_stderr
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
os.chdir(REPO)
import _path  # puts tools/ on sys.path
from _source_rows import cut_pointer, edit_distance, linked_pointer, _whole_distance

import source_rows
import provenance
import puzzle_integrity as pi
import validate_annotations as V
import validate_committed
from check_source_answer_table import row_problems
from groups import entry_id, is_pointer
from _check import got_want_below as same, fails


# That every row names a real entry which holds what the row says is asked where every puzzle is read, in
# tests/test_puzzle_invariants.py (_source_rows.Rows).
print("a row is in the letters its puzzle is answered in")


def bare_faults(served, corrected, **keys):
    puzzle = {**keys, "entries": [{"number": 1, "direction": "across", "length": len(corrected), "solution": corrected}]}
    row = (served, corrected, "a note long enough to be taken for the evidence a row needs")
    return sum("is not bare letters" in p for p in row_problems("x-1", "1-across", row, puzzle))


same("Greek capitals in a Greek puzzle", bare_faults("ΙΣΕΡΙΥ", "ΙΣΕΡΙΑ", alphabet="greek"), 0)
same("none in a puzzle that names no alphabet", bare_faults("ΙΣΕΡΙΥ", "ΙΣΕΡΙΑ"), 1)
same("and none of ours in a Greek one", (bare_faults("ISERIU", "ΙΣΕΡΙΑ", alphabet="greek"), bare_faults("ISERIU", "ISERIA", alphabet="greek")), (1, 1))
same("small or accented letters are not the grid's", bare_faults("ισεριυ", "ΙΣΕΡΙΑ", alphabet="greek"), 1)
same("A-Z as ever", (bare_faults("ISERIU", "ISERIA"), bare_faults("ISE-IU", "ISERIA")), (0, 1))


print("a row of a grid that takes several letters a square is given cut, a part a square")


def cut_faults(served, corrected, split="AN//CO"):
    puzzle = {"entries": [{"number": 1, "direction": "across", "length": 3, "solution": split.replace("/", ""), "split": split}]}
    return len(row_problems("x-1", "1-across", (served, corrected, "a note long enough to be taken for the evidence a row needs"), puzzle))


same("the same squares, one letter put right", cut_faults("AN//CC", "AN//CO"), 0)
same("not the squares the entry holds", cut_faults("AN//CC", "AN//CU") > 0, True)
same("nor another cut of the same letters", cut_faults("A/NC/C", "A/NC/O") > 0, True)


print("the correction happens, and only where the table says")


def entry(eid, solution):
    num, _, d = eid.partition("-")
    return {"number": int(num), "direction": d,
            "position": {"x": 0, "y": 0}, "length": len(solution or "") or 9,
            "clue": {"text": "As the page sends it", "enumeration": "9"}, "solution": solution}


# The page as the Guardian serves it today, plus two lights the table says
# nothing about: one in another puzzle under a name the table DOES hold, one
# in this puzzle under a name it does not.
served = [entry("18-across", "GETSTEADY"), entry("15-down", "XETOPHILY"),
          entry("1-across", "GETSTEADY")]
quiet = io.StringIO()
with redirect_stderr(quiet):
    source_rows.correct_source_answers("cryptic-23053", served)
    by = {entry_id(e): e["solution"] for e in served}

    other = [entry("18-across", "GETSTEADY")]
    source_rows.correct_source_answers("cryptic-30000", other)

    # A prize puzzle published without its key: nothing to correct and nothing to
    # complain about either.
    unsolved = [entry("18-across", None), entry("15-down", None)]
    source_rows.correct_source_answers("cryptic-23053", unsolved)
same("the wrong across answer is corrected", by["18-across"], "GETSREADY")
same("the wrong down answer is corrected", by["15-down"], "XEROPHILY")
same("a light the table does not name keeps the paper's answer", by["1-across"], "GETSTEADY")
same("another puzzle's same-named light is untouched", other[0]["solution"], "GETSTEADY")
same("an unpublished key is neither corrected nor complained about",
     f"{unsolved[0]['solution']} {unsolved[1]['solution']}", "None None")
same("and correcting a page the table describes says nothing on stderr",
     len(quiet.getvalue().splitlines()), 0)

print("staleness: a source that no longer serves the wrong answer is named, not overwritten")
stale_err = io.StringIO()
with redirect_stderr(stale_err):
    # The day the Guardian fixes its own key, the table has stopped describing the
    # source and must stop acting on it: overriding an answer nobody disputes is how
    # a correction outlives the error it was written for.
    fixed = [{"number": 18, "direction": "across", "length": 9, "solution": "GETSREADY"},
             {"number": 15, "direction": "down", "length": 9, "solution": "XEROPHILY"}]
    source_rows.correct_source_answers("cryptic-23053", fixed)

    # Or the page changes under the table some other way.
    changed = [{"number": 18, "direction": "across", "length": 9, "solution": "SOMETHING"},
               {"number": 15, "direction": "down", "length": 9, "solution": "SOMEOTHER"}]
    source_rows.correct_source_answers("cryptic-23053", changed)

    # Or the light the key names stops being in the puzzle at all.
    source_rows.correct_source_answers("cryptic-23053", [])
stale = stale_err.getvalue().splitlines()
same("the paper's own fix is kept as published", f"{fixed[0]['solution']} {fixed[1]['solution']}",
     "GETSREADY XEROPHILY")
same("an answer that changed some other way is kept too", changed[0]["solution"], "SOMETHING")
same("every stale case warns", sum("SOURCE_ANSWER_WRONG" in x for x in stale), 6)
same("and says which key to delete",
     sum(("delete the key" in x or "delete it" in x) for x in stale), 6)
same("a vanished entry is named too", sum("no such entry" in x for x in stale), 2)

print("why the table exists: the paper's letters break no corpus check at all")
today = datetime.now(timezone.utc).date()
puzzle = copy.deepcopy(pi.read_puzzle_file(pi.puzzle_paths.find("cryptic-23053")))
by_id = {entry_id(e): e for e in puzzle["entries"]}
for (pid, eid), (srv, corrected, _) in source_rows.SOURCE_ANSWER_WRONG.items():
    if pid == puzzle["id"]:
        assert by_id[eid]["solution"] == corrected, "fixture assumption broken"
        by_id[eid]["solution"] = srv

flags = []
checkable = pi.check_shape(puzzle, today, flags)
pi.check_length(puzzle, checkable, flags)
pi.check_grid(puzzle, flags)
pi.check_cross(puzzle, checkable, flags)
same("reverting to the served answers leaves every check silent", len(flags), 0)
# The two wrong lights cross at one cell and agree about it, which is exactly
# why no check can speak: it is the paper that is wrong, not the data.
same("because the two wrong lights agree about the cell they share",
     f"{by_id['18-across']['solution'][4]} {by_id['15-down']['solution'][2]}", "T T")

print("SOURCE_LIGHT_WRONG: the corpus holds every corrected light, and the served one is refused")
slw_err = io.StringIO()
table = source_rows.SOURCE_LIGHT_WRONG
bad, refused = [], 0
for pid in sorted({pid for pid, _ in table}):
    held = pi.read_puzzle_file(pi.puzzle_paths.find(pid))
    by_id = {entry_id(e): e for e in held["entries"]}
    srv = copy.deepcopy(held)
    served_by = {entry_id(e): e for e in srv["entries"]}
    for (tpid, eid), (was, now, why) in table.items():
        if tpid != pid:
            continue
        if eid not in by_id:
            bad.append(f"{pid} {eid}: no such entry")
            continue
        if {f: source_rows._light_field(by_id[eid], f) for f in now} != now:
            bad.append(f"{pid} {eid}: the file does not hold {now}")
        if set(was) != set(now) or was == now or len(why) < 40:
            bad.append(f"{pid} {eid}: corrects nothing, or says no why")
        for field, value in was.items():
            if field == "enumeration":
                served_by[eid]["clue"]["enumeration"] = value
            else:
                served_by[eid][field] = value
    # The page as served, corrected again, is the file on disk.
    again = copy.deepcopy(srv)
    with redirect_stderr(slw_err):
        source_rows.correct_source_lights(pid, again["entries"])
    if again["entries"] != held["entries"]:
        bad.append(f"{pid}: correcting the served page does not give the file")
    try:
        pi.refuse_bad_write(srv)
    except pi.RefusedWrite:
        refused += 1

# A page since fixed is named, not rewritten.
fixed = [{"number": 11, "direction": "across", "position": {"x": 0, "y": 3},
          "length": 7, "clue": {}, "solution": "HANDLED"}]
with redirect_stderr(slw_err):
    source_rows.correct_source_lights("cryptic-21730", fixed)
same("every key holds on disk and corrects something", "; ".join(bad) or "none", "none")
same("the page as served is refused by the writer, every puzzle",
     refused == len({pid for pid, _ in table}), True)
same("a page that fixed itself is kept as published", fixed[0]["position"]["y"], 3)
same("and named as stale",
     sum("SOURCE_LIGHT_WRONG cryptic-21730 11-across is STALE" in x
         for x in slw_err.getvalue().splitlines()), 1)

# A row read off the page, by eye (Scan reads: ) or by the page's line readers (Page readings: , what
# tools/mend_garbled_clues.py writes for words a column cut dropped), may change more than a misread;
# a bare OCR misread row, or evidence that only resembles the prefix, may not.
PAIRS = [("", ""), ("", "abc"), ("abc", ""), ("aaaa", "aa"), ("abab", "ab"), ("abcab", "ab"), ("kitten", "sitting"),
         ("a clue as it was red", "a clue as it was read"), ("xabcx", "xx"), ("ab", "ba"), ("aXb", "aYYb")]
same("the distance of what two readings do not share is their whole distance",
     [edit_distance(a, b) for a, b in PAIRS], [_whole_distance(a, b) for a, b in PAIRS])
same("a scan read is a page read", V.page_read(V.SCAN_READ + "the page prints it whole"), True)
same("a page-readings row is a page read", V.page_read(V.PAGE_READINGS + "the cached line readings ch, en5 hold it"), True)
same("a page-text row is a page read", V.page_read(V.PAGE_TEXT + "archive.org's own text of the issue prints it"), True)
same("words run on after a pointer are cut, not reworded", cut_pointer("See 19 words required. Copies", "See 19"), True)
same("another pointer is a rewording", cut_pointer("See 191 words required", "See 19"), False)
same("a clue cut short is a rewording", cut_pointer("See where you might get beat up", "See where"), False)
_linked = [{"number": 5, "direction": "down", "group": ["5-down", "26-down"]}, {"number": 26, "direction": "down"}]
same("a linked light's pointer at its own leader rewords nothing", linked_pointer("See 5 down", "26-down", _linked), True)
same("a pointer at another light, or on a light in no group, is a rewording",
     [linked_pointer("See 6", "26-down", _linked), linked_pointer("See 5", "27-down", _linked)], [False, False])
same("a supplied row is no page read, and may give a light a bare pointer alone",
     [V.page_read(validate_committed.SUPPLIED + "no line"), validate_committed.supplied_pointer("See 18A.", validate_committed.SUPPLIED + "no line"),
      validate_committed.supplied_pointer("Seeing eighteen", validate_committed.SUPPLIED + "no line")], [False, True, False])
same("an OCR misread row is no page read", V.page_read("OCR misread: the feed has 'x' where the clue needs 'y'"), False)
same("the old mend evidence, unprefixed, is no page read", V.page_read("The page's cached readings ch, en5 hold it"), False)
same("a multi-word reword is over the misread limit",
     V.ocr_misread_edits("It takes us ages when absorb oxygen in its natural", "It takes us ages when working to absorb oxygen in its natural state") > V.OCR_MISREAD_EDITS, True)

print("a clue row the file does not show is refused, and dropped before the burn commits it")
# telegraph-19919 13-across (11-21): the file holds 'O deliver reformed sinner'
# (EVILDOER = anagram of O DELIVER); the run filed 'Deliver reformedsinner'.
disk = "O deliver reformed sinner"
bad_row = ["Odeliver reformedsinner", "Deliver reformedsinner",
           "OCR misread: the text has 'Odeliver' where the wordplay needs 'deliver'"]
same("the stray row names a clue the file does not hold",
     len(V.clue_row_disk_problems(disk, *bad_row)), 1)
same("a row whose printed clue is the file's, and changes it, is fine",
     V.clue_row_disk_problems("A little sweet", "A littlesweet", "A little sweet",
                              "OCR misread: the space between little and sweet was lost"), [])
same("a row that corrects nothing is refused",
     len(V.clue_row_disk_problems(disk, disk, disk, "OCR misread: nothing changes here at all")), 1)
import tempfile
import discard_clue_rows
import sharded_table
with tempfile.TemporaryDirectory() as tmp:
    key = "telegraph-19919/13-across"
    sharded_table.save("source_clue_wrong", {key: bad_row}, Path(tmp))
    real = discard_clue_rows.shown_texts
    discard_clue_rows.shown_texts = lambda pid: {"13-across": disk}
    try:
        gone = discard_clue_rows.drop_unshown("telegraph-19919", Path(tmp))
    finally:
        discard_clue_rows.shown_texts = real
    same("drop_unshown drops it", gone, ["13-across"])
    same("and the table no longer holds it", sharded_table.load("source_clue_wrong", Path(tmp)), {})

# of_puzzle() is load() cut to the puzzle's shard, whichever part that is.
with tempfile.TemporaryDirectory() as tmp:
    rows = {k: bad_row for k in ("times-18001/1-across", "times-18749/3-down", "times-18740/9-down", "azed-82/32-across")}
    for table in ("source_clue_wrong", "setter_error"):
        sharded_table.save(table, rows, Path(tmp))
        for pid in ("times-18001", "times-18749", "azed-82", "times-19001", "nosuch"):
            mine = lambda t: {k: v for k, v in t.items() if k.startswith(pid + "/")}
            same(f"of_puzzle({table}, {pid}) holds that puzzle's rows",
                 mine(sharded_table.of_puzzle(table, pid, Path(tmp))), mine(rows))
    same("and reads its shard alone",
         set(sharded_table.of_puzzle("source_clue_wrong", "times-18749", Path(tmp))),
         {"times-18749/3-down", "times-18740/9-down"})

# Every committed shard holds only the rows its name picks. A shard cut into more
# parts (sharded_table.PART) without its rows being moved leaves a stale copy
# that load() lets override the real one and save() deletes, so a worker's
# discard shows a file gone from the tree.
misfiled = {}
for table in sharded_table.SHARDED:
    for path in sharded_table.files(table):
        wrong = [k for k in sharded_table._read(path) if sharded_table.shard_of(k) != path.stem]
        if wrong:
            misfiled[f"{table}/{path.name}"] = wrong[:2]
same("every shard of the ledgers holds only its own rows", misfiled, {})

print("source_answer_wrong: all checks passed" if not fails
      else f"source_answer_wrong: {len(fails)} FAILED")
sys.exit(1 if fails else 0)
