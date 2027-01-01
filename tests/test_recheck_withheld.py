#!/usr/bin/env python3
# A withheld clue can be marked `recheck`: due again with new evidence (the page scan is now
# shown to the annotator), bought once.
#
#     python3 tests/test_recheck_withheld.py
#
# The mark lives in the clue's annotationWithheld record. withheld_stands is False while it is
# there, so the burn lists the clue; the annotator's view says to open the scan first; a run that
# withholds the clue again writes a fresh record without the mark (the same record as before), so
# the clue is not bought twice; a printedClue read off the page ("Scan reads: ") lands and hints it.
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import copy
import json
import shutil
import tempfile
from pathlib import Path
import apply_annotations as A
import annotate_check as AC
import fetch_puzzle as F
import puzzle_write
import source_rows
import puzzle_io
import groups
import json_merge as J
import prereset_plan
import puzzle_schema
import recheck_withheld as R
import shape_queue
import validate_annotations as V
from _check import indented as check, fails


def light(n, d="across", clue="Some words here (4)", sol="ABCD", **kw):
    return {"number": n, "direction": d, "clue": {"text": clue}, "solution": sol, **kw}


def by_id(p):
    return {groups.entry_id(e): e for e in p["entries"]}


WHY = "the clue is cut short: no source gives the rest"
REASON = "the page scan is now shown"

# --- the predicates
e = light(1)
e[puzzle_io.WITHHELD] = puzzle_io.withheld_note(WHY, e)
check("a note stands", puzzle_io.withheld_stands(e) and puzzle_io.withheld_recorded(e))
e[puzzle_io.WITHHELD][puzzle_io.RECHECK] = REASON
check("a marked note no longer stands", not puzzle_io.withheld_stands(e))
check("but is still on record", puzzle_io.withheld_recorded(e))
e["clue"]["text"] += " more"
check("a mended clue is not recorded either", not puzzle_io.withheld_recorded(e) and not puzzle_io.withheld_stands(e))

puzzle = {"id": "x-1", "entries": [light(1), light(2, "down", sol="WXYZ")]}
by_id(puzzle)["1-across"][puzzle_io.WITHHELD] = puzzle_io.withheld_note(WHY, by_id(puzzle)["1-across"])
by_id(puzzle)["2-down"][puzzle_io.WITHHELD] = puzzle_io.withheld_note(WHY, by_id(puzzle)["2-down"])
check("both withheld: nothing is due", {c for c, _ in puzzle_io.unannotated(puzzle)} == set())
by_id(puzzle)["1-across"][puzzle_io.WITHHELD][puzzle_io.RECHECK] = REASON
check("a marked clue is due", {c for c, _ in puzzle_io.unannotated(puzzle)} == {"1-across"}
      and not puzzle_io.puzzle_is_annotated(puzzle))
check("and the burn's list has it", AC.unhinted(puzzle) == {"1-across"})
check("the validator's list still holds both reasons", puzzle_io.withheld_clues(puzzle) == {"1-across": WHY, "2-down": WHY})

# --- the annotator's view says what to do
view = AC.recheck_view(puzzle, ["1-across"])
text = view.get("1-across", "")
check("the view names the clue only", set(view) == {"1-across"} and set(AC.recheck_view(puzzle, ["2-down"])) == set())
check("it gives the earlier reason and why again", WHY in text and REASON in text)
check("open the scan first", "Open the scan first" in text and "scan_crop.py x-1" in text)
check("a differing print goes in printedClue with Scan reads",
      "`printedClue`" in text and "'Scan reads: '" in text)
check("a matching print and no honest hint is withheld again", "withhold it again" in text)

# --- a blank light's recheck is no cause to solve it
blank = {"solutions": {"origin": "model", "model": "opus", "partial": ["22-down"]},
         "entries": [light(1), {"number": 22, "direction": "down", "clue": {"text": "To purchase chickory new prices"}}]}
blank["entries"][1][puzzle_io.WITHHELD] = {"why": "mid-clue", "clue": "To purchase chickory new prices"}
check("a blank light withheld is not solved again", prereset_plan.blank_lights_asked_again(blank) is False)
check("the tool marks a blank light the planner hints round", R.refusal(blank["entries"][1], blank) is None)
keyed = {**blank, "solutions": {"origin": "published"}}
check("the tool refuses a blank light a solve would be asked for", "no answer" in (R.refusal(blank["entries"][1], keyed) or ""))
blank["entries"][1][puzzle_io.WITHHELD][puzzle_io.RECHECK] = REASON
check("a marked blank light is not solved again either", prereset_plan.blank_lights_asked_again(blank) is False)

# --- the tool
check("ids: both spellings, comments and a tab column", R.parse_ids(["x-1#5a\twhy", "# note", "", "x-2#6-down"])
      == [("x-1", "5-across"), ("x-2", "6-down")])
plain = {"id": "x-3", "entries": [light(1), light(2, "down"), light(3, annotation={"definitions": []}), light(4, "down"),
                                  light(5)]}
for n in (1, 3, 4):
    d = "across" if n in (1, 3) else "down"
    en = by_id(plain)[f"{n}-{d}"]
    en[puzzle_io.WITHHELD] = puzzle_io.withheld_note(WHY, en)
by_id(plain)["4-down"][puzzle_io.WITHHELD][puzzle_io.RECHECK] = "earlier"
by_id(plain)["5-across"][puzzle_io.WITHHELD] = {"why": WHY, "clue": "Another text"}
res = R.mark(plain, ["1-across", "2-down", "3-across", "4-down", "5-across", "9-down", "x"], REASON)
check("a standing note is marked", res["1-across"] is None
      and by_id(plain)["1-across"][puzzle_io.WITHHELD] == {"why": WHY, "clue": "Some words here (4)", "answer": "ABCD", puzzle_io.RECHECK: REASON})
check("no note is refused", res["2-down"] == "no withheld note")
check("a hinted clue is refused", res["3-across"] == "it has a hint")
check("an already marked clue is refused and keeps its reason", "already marked" in res["4-down"]
      and by_id(plain)["4-down"][puzzle_io.WITHHELD][puzzle_io.RECHECK] == "earlier")
check("a lapsed note is refused", "no longer stands" in res["5-across"])
lines = {"id": "x-2", "entries": [light(1)], "offGrid": [{"clue": {"text": t}, "solution": "SNAILS"} for t in ("Molluscs", "More")]}
lines["offGrid"][1][puzzle_io.WITHHELD] = puzzle_io.withheld_note(WHY, lines["offGrid"][1])
off = R.mark(lines, ["1-offgrid", "2-offgrid", "3-offgrid"], REASON)
check("a withheld off-grid clue is marked in the file's own list, and is due (listener-1124)",
      off["2-offgrid"] is None and lines["offGrid"][1][puzzle_io.WITHHELD][puzzle_io.RECHECK] == REASON
      and "2-offgrid" in {c for c, _ in puzzle_io.unannotated(lines)} and "2-offgrid" in AC.recheck_view(lines, None))
check("one with no note, and one the list has not, are refused", off["1-offgrid"] == "no withheld note" and off["3-offgrid"])
check("a missing light and a bad id are refused", res["9-down"] == "no such light" and "not a light" in res["x"])

# --- a preamble filed or changed marks the withheld clues, once per change
def noted(preamble=None):
    p = {"id": "x-4", "entries": [light(1), light(2, "down"), light(3, annotation={"definitions": []})]}
    by_id(p)["1-across"][puzzle_io.WITHHELD] = puzzle_io.withheld_note(WHY, by_id(p)["1-across"])
    if preamble:
        p["preamble"] = preamble
    return p

def marks(old, new):
    puzzle_write.recheck_for_preamble(old, new)
    return {groups.entry_id(e) for e in new["entries"] if e.get(puzzle_io.WITHHELD, {}).get(puzzle_io.RECHECK) == puzzle_io.RECHECK_PREAMBLE}

check("a preamble filed marks the withheld clue only", marks(noted(), noted("Ignore one word.")) == {"1-across"})
check("a changed preamble marks it", marks(noted("Ignore one word."), noted("Ignore two words.")) == {"1-across"})
check("the same preamble does not", marks(noted("Ignore one word."), noted("Ignore  one word")) == set())
check("nor a new file, nor a preamble gone", marks(None, noted("Ignore one word.")) == set()
      and marks(noted("Ignore one word."), noted()) == set())
filed = noted("Ignore one word.")
marks(noted(), filed)
check("the annotator is sent to the preamble", "Read `preamble`" in AC.recheck_view(filed, ["1-across"])["1-across"])

# --- merging: the mark and a fresh record are each one value
def pz(**kw):
    en = {"number": 1, "direction": "down", "solution": "AB", "clue": {"text": "Clue"}}
    en.update(kw)
    return {"id": "x-9", "entries": [en, {"number": 2, "direction": "down", "solution": "CD", "clue": {"text": "Two"}}]}

plain_rec = {"why": "w", "clue": "Clue", "answer": "AB"}
marked_rec = {**plain_rec, puzzle_io.RECHECK: REASON}
W = lambda rec: {puzzle_io.WITHHELD: rec}
held = lambda p: p["entries"][0].get(puzzle_io.WITHHELD)
o = pz(**W(marked_rec))
check("a run's fresh record replaces the mark over an unchanged origin", held(J.merge_puzzle(o, pz(**W(marked_rec)), pz(**W(plain_rec)))) == plain_rec)
r, _ = J.reapply(o, pz(**W(marked_rec)), pz(**W(plain_rec)))
check("and when replayed", held(r) == plain_rec)
check("the replay reads it as a new withheld record", list(J.new_withheld(o, pz(**W(plain_rec)))) != [])
r, _ = J.reapply(o, pz(**W(marked_rec)), pz(annotation={"by": "r"}))
check("a hint written for it drops the record", puzzle_io.WITHHELD not in r["entries"][0] and "annotation" in r["entries"][0])
check("the merge keeps a mark whose clue is unchanged", J.annotated_for_clue(pz(**W(marked_rec))["entries"][0], None, None).get(puzzle_io.WITHHELD) == marked_rec)

# --- end to end on a copy of a real fully annotated puzzle
tmp = Path(tempfile.mkdtemp())
A.TOOLS = tmp
shape_queue.PATH = tmp / "none.json"
saved_disk, saved_rows = AC.downloads.disk_missing, dict(source_rows.SOURCE_CLUE_WRONG)
try:
    for src in F.puzzle_files():
        puzzle = puzzle_io.read_puzzle_file(src)
        cont = groups.leader_of(puzzle["entries"])
        clues = [x for x in puzzle["entries"] if groups.entry_id(x) not in cont]
        if (len(clues) >= 6 and puzzle_io.puzzle_is_annotated(puzzle) and all(x.get("annotation") for x in clues)
                and not groups.also_clues(puzzle["entries"]) and not groups.off_grid(puzzle)
                and len(clues[0]["clue"].get("text", "")) >= 30):
            break
    import annotation
    annotation.drop_retired_flags(puzzle)
    puzzle["source"] = {**(puzzle.get("source") or {}), "retrievedFrom": "newspaper"}   # an OCR'd puzzle: a reword needs the scan
    check("newspaper is an OCR channel", "newspaper" in AC.provenance.OCR_CHANNELS)
    full = {groups.entry_id(x): x["annotation"] for x in clues}
    a = groups.entry_id(clues[0])
    printed = clues[0]["clue"]["text"]
    cut = printed[: len(printed) // 2].rsplit(" ", 1)[0]
    path = tmp / src.name
    path.write_text(json.dumps(puzzle, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    # the clue withheld as cut short, the record written against the cut text
    p = puzzle_io.read_puzzle_file(path)
    ea = by_id(p)[a]
    ea.pop("annotation")
    ea["clue"]["text"] = cut
    ea[puzzle_io.WITHHELD] = puzzle_io.withheld_note(WHY, ea)
    base_record = copy.deepcopy(ea[puzzle_io.WITHHELD])
    J.save_puzzle(path, p)
    check("withheld: nothing is due", puzzle_io.puzzle_is_annotated(puzzle_io.read_puzzle_file(path)))
    puzzle_write.write_puzzle_file(path, {**puzzle_io.read_puzzle_file(path), "preamble": "Each across answer is entered as usual."})
    check("a write that files a preamble makes it due",
          by_id(puzzle_io.read_puzzle_file(path))[a][puzzle_io.WITHHELD] == {**base_record, puzzle_io.RECHECK: puzzle_io.RECHECK_PREAMBLE})
    J.save_puzzle(path, p)

    # the tool marks it, the file fits the schema, the clue is due, the scan is named in the view
    p = puzzle_io.read_puzzle_file(path)
    check("the tool marks it", R.mark(p, [a], REASON)[a] is None)
    J.save_puzzle(path, p)
    p = puzzle_io.read_puzzle_file(path)
    check("the record holds the mark", by_id(p)[a][puzzle_io.WITHHELD] == {**base_record, puzzle_io.RECHECK: REASON})
    check("the file fits the schema", not puzzle_schema.validate(p))
    check("the clue is due and the puzzle is not annotated", [c for c, _ in puzzle_io.unannotated(p)] == [a]
          and not puzzle_io.puzzle_is_annotated(p) and AC.to_write(p, None) == [a])
    _, errs, warns = V.validate_puzzle(copy.deepcopy(p))
    tag = f"{by_id(p)[a]['number']}{'A' if by_id(p)[a]['direction'] == 'across' else 'D'}"
    check("the validator still takes the withheld clue", not any(x.startswith(f"{tag}: no annotation") for x in errs))

    # a bare null keeps the record, mark and all (not done yet)
    A.apply(path, {**copy.deepcopy(full), a: None}, by="human")
    p = puzzle_io.read_puzzle_file(path)
    check("a bare null keeps the marked record", by_id(p)[a].get(puzzle_io.WITHHELD) == {**base_record, puzzle_io.RECHECK: REASON})

    # withheld again with the same reason: the record is the earlier one, without the mark, and settles
    A.apply(path, {**copy.deepcopy(full), a: {"withheld": WHY}}, by="human")
    p = puzzle_io.read_puzzle_file(path)
    check("withheld again, the mark is gone and the record is the old one", by_id(p)[a][puzzle_io.WITHHELD] == base_record)
    check("it stands, so the puzzle is annotated and nothing is due", puzzle_io.withheld_stands(by_id(p)[a])
          and puzzle_io.puzzle_is_annotated(p) and AC.unhinted(p) == set() and AC.nothing_due(p))
    check("the file fits the schema", not puzzle_schema.validate(p))

    # marked again, then the page differs from our text: printedClue "Scan reads: " files and hints it
    p = puzzle_io.read_puzzle_file(path)
    R.mark(p, [a], REASON)
    J.save_puzzle(path, p)
    data = tmp / "data"
    data.mkdir()
    for name in ("source_clue_wrong",):
        if AC.sharded_table.sharded(name):
            shutil.copytree(AC.DATA / name, data / name)
        else:
            shutil.copy(AC.DATA / f"{name}.json", data / f"{name}.json")
    pid = puzzle_io.read_puzzle_file(path)["id"]
    import scan_crop
    real_crop = scan_crop.crop
    scan_crop.crop = lambda pid_, *args, **kw: tmp / "page.png"       # a Gale page PDF cut, as the annotator sees it
    AC.downloads.disk_missing = lambda: False
    pending = AC.default_input(path)
    try:
        # the print differs from the cut text by more than a misread: refused without "Scan reads: "
        pending.write_text(json.dumps({**copy.deepcopy(full), a: {**copy.deepcopy(full[a]),
            "printedClue": [printed, "OCR misread: the OCR text stops half way through the clue"]}}))
        _, wrong = AC.file_rows(path, pending, data)
        check("a reword with OCR evidence is refused and names the scan", wrong and "Scan reads" in wrong)
        pending.write_text(json.dumps({**copy.deepcopy(full), a: {**copy.deepcopy(full[a]),
            "printedClue": [printed, "Scan reads: the page prints the whole clue, ours stops half way"]}}))
        filed, wrong = AC.file_rows(path, pending, data)
        check("a reword with Scan reads is filed", wrong is None and filed == [f"printedClue {a}"])
        A.apply(path, json.loads(pending.read_text(encoding="utf-8")), by="human")
    finally:
        scan_crop.crop = real_crop
        AC.downloads.disk_missing = saved_disk
    p = puzzle_io.read_puzzle_file(path)
    ea = by_id(p)[a]
    check("the corrected clue and its hint land, the record goes", ea["clue"]["text"] == printed
          and ea.get("annotation") == full[a] and puzzle_io.WITHHELD not in ea)
    check("the puzzle is annotated", puzzle_io.puzzle_is_annotated(p) and not puzzle_schema.validate(p))
    check("the row is the one the validator reads as read off the scan",
          V.page_read(source_rows.SOURCE_CLUE_WRONG[(pid, a)][2]))
finally:
    source_rows.SOURCE_CLUE_WRONG.clear()
    source_rows.SOURCE_CLUE_WRONG.update(saved_rows)
    shutil.rmtree(tmp, ignore_errors=True)


# --- a light that prints no clue of its own is not a clue the OCR lost
bare = {"id": "x-9", "entries": [light(1), light(2, "down")]}
by_id(bare)["1-across"]["clue"] = {"lines": []}
by_id(bare)["2-down"]["clue"] = {"text": ""}
real_ocr, AC.from_ocr = AC.from_ocr, lambda p: True
check("only the lost clue is the run's", AC.unhinted(bare) == {"2-down"})
by_id(bare)["2-down"]["clue"] = {"missing": True}
check("a wordless light nobody looked at is still the run's", AC.unhinted(bare) == {"2-down"})
by_id(bare)["2-down"]["clue"] = {"missing": True, "unprinted": True}
check("one seen printed without a clue is not", AC.unhinted(bare) == set())
AC.from_ocr = real_ocr

sys.exit(1 if fails else 0)
