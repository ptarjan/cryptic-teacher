#!/usr/bin/env python3
# annotate_check files a run's source corrections from the _ann file itself.
#
#     python3 tests/test_annotate_filed_rows.py
#
# An entry's `printedClue` becomes its tools/data/source_clue_wrong/ row and
# `setterError` its tools/data/setter_error.json row, each in key order, one row
# per line, and both leave the entry. `answerTypo` files a
# tools/data/source_answer_wrong/ row and puts its letters in the grid,
# refused when it is the wrong length, rewrites more than a slip, changes a cell
# a crossing answer contradicts, or names a model's fill. A malformed one stops the check with the
# shape to write. The run's view of an OCR'd, model-solved puzzle carries
# `source.retrievedFrom` and the grid, so neither is read off the puzzle file.
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["PYTHONPATH"] = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools")

import copy, json, shutil, sys, tempfile
from pathlib import Path
import apply_annotations as A
import annotate_check as AC
import fetch_puzzle as F
import puzzle_write
import source_rows
import puzzle_io
import validate_annotations as V
from groups import entry_id
from _check import indented as check, fails
from _draft import step

tmp = Path(tempfile.mkdtemp())
A.TOOLS = tmp
data = tmp / "data"
data.mkdir()
try:
    for name in ("source_clue_wrong", "setter_error", "source_answer_wrong", "blog_disagree"):
        if AC.sharded_table.sharded(name):
            shutil.copytree(AC.DATA / name, data / name)
        else:
            shutil.copy(AC.DATA / f"{name}.json", data / f"{name}.json")
    src = F.puzzle_paths.find("times-18749")
    path = tmp / src.name
    shutil.copy(src, path)
    puzzle = puzzle_io.read_puzzle_file(path)
    a, b = (entry_id(e) for e in puzzle["entries"][:2])
    shown = puzzle["entries"][0]["clue"]["text"]
    # An OCR'd clue's row mends a misread: a letter or two, never a reword.
    mended, again = "Q" + shown, "QQ" + shown
    pending = A.default_input(path)
    pending.write_text(json.dumps({
        a: {"answer": "X", "printedClue": [mended, "OCR misread: the OCR read test words"]},
        b: {"answer": "Y", "blocks": [{"clueFragment": "Father", "gives": "FR"},
                                      {"clueFragment": "like Uriah", "gives": "UMBLE"}],
            "setterError": ["FR UMBLE", "FUMBLER", "test"]}}))
    filed, err = AC.file_rows(path, pending, data)
    check("both fields are filed", err is None and sorted(filed) == sorted(
        [f"printedClue {a}", f"setterError {b}"]))
    clue_rows = AC.sharded_table.load("source_clue_wrong", data)
    check("printedClue's row opens with the clue as shown",
          clue_rows[f"times-18749/{a}"] == [shown, mended, "OCR misread: the OCR read test words"])
    check("setterError's row is as given",
          json.loads((data / "setter_error.json").read_text())[f"times-18749/{b}"]
          == ["FR UMBLE", "FUMBLER", "test"])
    text = (data / "source_clue_wrong" / f"{AC.sharded_table.shard_of('times-18749')}.json").read_text()
    keys = [l.split('"')[1] for l in text.splitlines()[1:-1]]
    check("the shard stays one sorted row per line", keys == sorted(keys) and keys
          and all(AC.sharded_table.shard_of(k) == AC.sharded_table.shard_of('times-18749') for k in keys))
    ann = json.loads(pending.read_text())
    check("the fields leave the entries", "printedClue" not in ann[a] and "setterError" not in ann[b])
    check("this process sees the rows", source_rows.corrected_clue("times-18749", a) == mended
          and V.SETTER_ERROR[("times-18749", b)][1] == "FUMBLER")

    # Siblings filing at the same moment, in this shard and another, keep their rows
    # (12-10: times-20993's, filed within a second of times-20927's, were gone by its next check).
    siblings = {"times-18001/1-across": ["s", "p", "why"], "times-22317/99-down": ["s", "p", "why"]}

    class Sibling(dict):
        def __setitem__(self, key, row):   # file_rows sets it once its tables are read, before they are written
            super().__setitem__(key, row)
            AC.sharded_table.update("source_clue_wrong", siblings, data)
    real, source_rows.SOURCE_CLUE_WRONG = source_rows.SOURCE_CLUE_WRONG, Sibling(source_rows.SOURCE_CLUE_WRONG)
    try:
        pending.write_text(json.dumps({**ann, a: {**ann[a], "printedClue": [mended, "OCR misread: the OCR read test words"]}}))
        filed, err = AC.file_rows(path, pending, data)
    finally:
        source_rows.SOURCE_CLUE_WRONG = real
    now = AC.sharded_table.load("source_clue_wrong", data)
    check("a sibling's rows filed meanwhile stay", err is None and len(filed) == 1
          and f"times-18749/{a}" in now and all(now.get(k) == v for k, v in siblings.items()))

    # A re-run keeps what the source served, not the mended text.
    ann[a]["printedClue"] = ["Printed words, a reword", "OCR misread: the OCR read test words"]
    pending.write_text(json.dumps(ann))
    filed, err = AC.file_rows(path, pending, data)
    check("an OCR clue reworded is refused at filing, as the corpus check refuses it",
          not filed and err and "not a reword" in err)
    pending.write_text(json.dumps({**ann, b: {"printedClue": ["Other words, a reword", "OCR misread: the OCR read test words"]}}))
    filed, err = AC.file_rows(path, pending, data)
    check("two reworded clues are refused in one go, both named, and nothing is filed",
          not filed and err and err.count("not a reword") == 2 and f"{a}: " in err and f"{b}: " in err)
    ann[a]["printedClue"] = [again, "OCR misread: the OCR read test words"]
    pending.write_text(json.dumps(ann))
    AC.file_rows(path, pending, data)
    check("a re-filed row keeps the clue as shown",
          AC.sharded_table.load("source_clue_wrong", data)[f"times-18749/{a}"][0] == shown)

    ann = json.loads(pending.read_text())
    ann[a]["printedClue"] = "Printed words"
    pending.write_text(json.dumps(ann))
    filed, err = AC.file_rows(path, pending, data)
    check("a bare string stops with the shape to write",
          not filed and err and "printedClue must be" in err and "<evidence>" in err)

    ann = json.loads(pending.read_text())
    ann[a].pop("printedClue", None)
    ann[b]["setterError"] = ["taunt", "UNANT", "test"]
    pending.write_text(json.dumps(ann))
    before = (data / "setter_error.json").read_text()
    filed, err = AC.file_rows(path, pending, data)
    check("a setterError no shape fits stops with what to write, and files nothing",
          not filed and err and "neither words the clue" in err and "FUMBLER" in err
          and (data / "setter_error.json").read_text() == before)
    del ann[b]["setterError"]
    pending.write_text(json.dumps(ann))

    view = json.loads(AC.write_view(path).read_text())
    check("the view says where the clues came from",
          view.get("source") == {"retrievedFrom": puzzle["source"]["retrievedFrom"]})
    grid = AC.grid_rows(puzzle)
    across = next(e for e in puzzle["entries"] if e["direction"] == "across")
    x, y = across["position"]["x"], across["position"]["y"]
    check("the grid holds the answers where they sit",
          grid[y][x:x + across["length"]] == across["solution"].replace(" ", "").replace("-", "").upper()
          and len(grid) == puzzle["dimensions"]["rows"])

    # The key's misprint: cryptic-22049 15D printed MINISCULE for MINUSCULE,
    # its fourth cell unchecked. Unfiled here, so the file is as the paper served it.
    rows = AC.sharded_table.load("source_answer_wrong", data)
    rows.pop("cryptic-22049/15-down", None)
    AC.sharded_table.save("source_answer_wrong", rows, data)
    source_rows.SOURCE_ANSWER_WRONG.pop(("cryptic-22049", "15-down"), None)
    src = F.puzzle_paths.find("cryptic-22049")
    path = tmp / src.name
    puzzle = puzzle_io.read_puzzle_file(src)
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    by_id["15-down"]["solution"] = "MINISCULE"
    puzzle_write.write_puzzle_file(path, puzzle)
    pending = A.default_input(path)
    crossing = by_id["14-across"]["solution"]
    EVIDENCE = "the wordplay MIN(US)CULE spells MINUSCULE, not MINISCULE"  # over the 40-character floor
    def typo(letters):
        pending.write_text(json.dumps({"15-down": {"answer": "MINUSCULE",
                                                   "answerTypo": [letters, EVIDENCE]}}))
        before = AC.sharded_table.load("source_answer_wrong", data)
        filed, err = AC.file_rows(path, pending, data)
        return filed, err, AC.sharded_table.load("source_answer_wrong", data) == before
    filed, err, same = typo("MINUSCULES")
    check("an answerTypo of another length is refused", not filed and same and "letters" in err)
    filed, err, same = typo("MANASCALE")
    check("an answerTypo rewriting more than a slip is refused",
          not filed and same and "at most 2" in err)
    wrong = "AINISCULE" if crossing[0] != "A" else "BINISCULE"
    filed, err, same = typo(wrong)
    check("an answerTypo a crossing contradicts is refused",
          not filed and same and "crossing 14-across" in err)
    filed, err, same = typo("minuscule")
    check("an answerTypo is filed", err is None and filed == ["answerTypo 15-down"])
    check("its row is [printed, corrected, evidence]",
          AC.sharded_table.load("source_answer_wrong", data)["cryptic-22049/15-down"]
          == ["MINISCULE", "MINUSCULE", EVIDENCE]
          and source_rows.SOURCE_ANSWER_WRONG[("cryptic-22049", "15-down")][:2] == ("MINISCULE", "MINUSCULE"))
    check("the grid carries the corrected letters, and the field leaves the entry",
          {entry_id(e): e for e in puzzle_io.read_puzzle_file(path)["entries"]}["15-down"]["solution"]
          == "MINUSCULE" and "answerTypo" not in json.loads(pending.read_text())["15-down"])
    filed, err, _ = typo("MINUSCULE")
    check("a re-filed answerTypo keeps what the paper printed", err is None and
        AC.sharded_table.load("source_answer_wrong", data)["cryptic-22049/15-down"][0] == "MINISCULE")

    # A misprint crossing a wrong model answer (telegraph-14885: the key's FRAMES over the model's
    # AENEAS, really FRAMED and BEHEAD): each correction alone is refused, both together are filed.
    rows = AC.sharded_table.load("source_answer_wrong", data)
    rows.pop("telegraph-14885/22-down", None)
    AC.sharded_table.save("source_answer_wrong", rows, data)
    source_rows.SOURCE_ANSWER_WRONG.pop(("telegraph-14885", "22-down"), None)
    src = F.puzzle_paths.find("telegraph-14885")
    path = tmp / src.name
    puzzle = puzzle_io.read_puzzle_file(src)
    for e in puzzle["entries"]:
        e["solution"] = {"22-down": "FRAMES", "30-across": "AENEAS"}.get(entry_id(e), e["solution"])
    puzzle_write.write_puzzle_file(path, puzzle)
    pending = A.default_input(path)
    framed = {"answerTypo": ["FRAMED", "both halves of the clue define FRAMED, and neither gives FRAMES"]}
    pending.write_text(json.dumps({"22-down": framed}))
    filed, err = AC.file_rows(path, pending, data)
    check("a misprint over a wrong model answer is refused alone",
          not filed and err and "crossing 30-across" in err)
    pending.write_text(json.dumps({"22-down": framed, "30-across": {"answer": "BEHEAD"}}))
    filed, err = AC.file_rows(path, pending, data)
    now = puzzle_io.read_puzzle_file(path)
    grid = {entry_id(e): e["solution"] for e in now["entries"]}
    check("and filed beside that answer's own correction", err is None and filed == ["answerTypo 22-down"]
          and grid["22-down"] == "FRAMED" and grid["30-across"] == "BEHEAD")
    check("which solutions.corrected logs",
          any(c["entry"] == "30-across" and c["was"] == "AENEAS" and c["now"] == "BEHEAD"
              for c in now["solutions"].get("corrected") or []))

    # A grid a model solved: no answer in it is the paper's. Said here, not read off the
    # corpus: times-18749's own printed solution was found on 12-18.
    path = tmp / "times-18749.json"
    path.write_text(json.dumps({**json.loads(path.read_text()), "solutions": {"origin": "model", "model": "opus"}}))
    pending = A.default_input(path)

    # blogDisagree: ours checked against the blog and kept, filed and taken off.
    pending.write_text(json.dumps({"1-down": {"blogDisagree": ["meaning", "x"]}}))
    filed, err = AC.file_rows(path, pending, data)
    check("a blogDisagree naming no field is refused", not filed and "definition" in err)
    pending.write_text(json.dumps({"1-down": {"blogDisagree": ["definition, type", "the blog underlines wordplay"]}}))
    filed, err = AC.file_rows(path, pending, data)
    check("a blogDisagree is filed", err is None and filed == ["blogDisagree 1-down"]
          and AC.sharded_table.load("blog_disagree", data)["times-18749/1-down"][0] == "definition,type"
          and "blogDisagree" not in json.loads(pending.read_text())["1-down"])
    check("and the blog checks skip it", V.blog_kept({"id": "times-18749"}, {"number": 1, "direction": "down"}, "type"))

    pending.write_text(json.dumps({"1-down": {"answerTypo": ["FUMBLES", "test"]}}))
    filed, err = AC.file_rows(path, pending, data)
    check("an answerTypo on a model's fill is refused", not filed and "never printed" in err)

    # A filed row its OCR'd file does not hold fails validation, so a write
    # that never mended the clue (hints that did not land) cannot commit.
    # The correction keeps every definition of the entry (set_clue_text refuses one
    # that drops a definition), so it only adds a word outside them.
    reprinted = shown + " (sic)"
    source_rows.SOURCE_CLUE_WRONG[("times-18749", a)] = (shown, reprinted, "test")
    held = puzzle_io.read_puzzle_file(F.puzzle_paths.find("times-18749"))
    held_a = next(e for e in held["entries"] if entry_id(e) == a)
    kept = [d["text"] for d in held_a["annotation"]["definitions"]]
    check("the corrected text still holds every definition", bool(kept) and all(t in reprinted for t in kept))
    errs = []
    V.check_clue_rows_held(held, errs)
    check("a row the file does not hold is an error", len(errs) == 1 and errs[0].startswith(f"{a}:"))
    A.mend_clues(held)
    errs = []
    V.check_clue_rows_held(held, errs)
    check("and holding it is clean", errs == [])

    # A row whose text drops a definition is refused, naming the puzzle and clue.
    lossy = shown.replace(kept[0], "", 1).strip() or "?"
    source_rows.SOURCE_CLUE_WRONG[("times-18749", a)] = (shown, lossy, "test")
    try:
        A.mend_clues(puzzle_io.read_puzzle_file(F.puzzle_paths.find("times-18749")))
        err = ""
    except ValueError as e:
        err = str(e)
    finally:
        del source_rows.SOURCE_CLUE_WRONG[("times-18749", a)]
    check("a row that drops a definition is refused, naming the clue",
          err.startswith("times-18749 " + a) and "breaks its annotation" in err)

    # The same row on a clue this run writes a new hint for (book-27016 9-across, second look:
    # the worker re-applied the run's hints onto HEAD's file, whose old hint quotes the misread
    # word): the old hint gives way, and is handed back for a refusal to restore.
    source_rows.SOURCE_CLUE_WRONG[("times-18749", a)] = (shown, lossy, "test")
    try:
        held_again = puzzle_io.read_puzzle_file(F.puzzle_paths.find("times-18749"))
        entry_a = next(e for e in held_again["entries"] if entry_id(e) == a)
        was_clue, was_ann = copy.deepcopy((entry_a["clue"], entry_a["annotation"]))
        try:
            A.mend_clues(held_again, {"some-other-clue"})
            other = ""
        except ValueError as e:
            other = str(e)
        displaced = A.mend_clues(held_again, {a})
    finally:
        del source_rows.SOURCE_CLUE_WRONG[("times-18749", a)]
    check("a clue this run does not rewrite still refuses the correction", "breaks its annotation" in other)
    check("a clue it rewrites takes the correction with its old hint set aside",
          entry_a["clue"]["text"] == lossy and "annotation" not in entry_a
          and displaced == {a: (was_clue, was_ann)})

    # A row that gives a blank OCR'd clue its words takes its missing mark off.
    blank = {"id": "times-18749", "entries": [
        {"number": 1, "direction": "down", "clue": {"text": "", "missing": True, "missingNote": "n"}}]}
    source_rows.SOURCE_CLUE_WRONG[("times-18749", "1-down")] = ("", "Restored words", "test")
    A.mend_clues(blank)
    check("a restored blank clue is no longer missing",
          blank["entries"][0]["clue"] == {"text": "Restored words"})

    # A correction filed again in other words reaches a file that holds the first one
    # (times-15948 4-down: "nothern", then "northern"; refused whatever the run filed).
    served, first, second = ("Pearl's dn from nothern port?", "Pearl's 1 dn from nothern port?",
                             "Pearl's 1 dn from northern port?")
    source_rows.SOURCE_CLUE_WRONG[("times-18749", "4-down")] = (served, second, "test")
    was_entries, was_row = A.committed_entries, A.committed_clue_row

    def mended_from(text, head, head_row, **extra):
        A.committed_entries = lambda p: {"4-down": {"clue": {"text": head}}}
        A.committed_clue_row = lambda p, e: head_row
        puzzle = {"id": "times-18749", "entries": [
            {"number": 4, "direction": "down", "clue": {"text": text}, **extra}]}
        try:
            A.mend_clues(puzzle, path=path)
        finally:
            A.committed_entries, A.committed_clue_row = was_entries, was_row
        return puzzle["entries"][0]["clue"]["text"]
    check("a run's second correction replaces its first in the file", mended_from(first, served, None) == second)
    check("and so does a correction of a committed one",
          mended_from(first, first, [served, first, "test"]) == second)
    check("a clue HEAD and no earlier row account for is left alone",
          mended_from("Other words", "Other words", None) == "Other words")
    check("a hint this run does not rewrite keeps the correction it quotes",
          mended_from("Pearl's mother in port?", served, None, annotation={
              "definitions": [{"text": "mother", "at": 8}]}) == "Pearl's mother in port?")
    del source_rows.SOURCE_CLUE_WRONG[("times-18749", "4-down")]

    # printedClue given with the light's own count: the file keeps that apart (times-4649).
    path = tmp / "times-18749.json"
    pending = A.default_input(path)
    eid, count = next((entry_id(x), x["clue"]["enumeration"]) for x in puzzle_io.read_puzzle_file(path)["entries"]
                      if x["clue"].get("enumeration"))
    pending.write_text(json.dumps({eid: {"printedClue": [f"Printed words ({count})", "why"]}}))
    check("a printedClue's own count is cut off it", step("cut_printed_counts", path, pending) == [eid]
          and json.loads(pending.read_text())[eid]["printedClue"] == ["Printed words", "why"])
    pending.write_text(json.dumps({eid: {"printedClue": ["Printed words (99)", "why"]}}))
    check("another figure in brackets is the clue's own", step("cut_printed_counts", path, pending) == [])

    # A correction supersedes the asPrinted tokens of the text it replaces:
    # the misprints it mended are gone, the ones it kept stay.
    stale = {"id": "times-18749", "entries": [
        {"number": 2, "direction": "down",
         "clue": {"text": "Defensive ior players", "asPrinted": ["ior", "Defensive", "gone"]}},
        {"number": 3, "direction": "down",
         "clue": {"text": "Brownish-yellowsiltcontainslead", "asPrinted": ["Brownish-yellowsiltcontainslead"]}}]}
    source_rows.SOURCE_CLUE_WRONG[("times-18749", "2-down")] = ("Defensive ior players", "Defensive players", "test")
    source_rows.SOURCE_CLUE_WRONG[("times-18749", "3-down")] = (
        "Brownish-yellowsiltcontainslead", "Brownish-yellow silt contains lead", "test")
    A.mend_clues(stale)
    check("a corrected clue keeps only the asPrinted tokens it still holds",
          stale["entries"][0]["clue"] == {"text": "Defensive players", "asPrinted": ["Defensive"]})
    check("and drops the key when none is left",
          stale["entries"][1]["clue"] == {"text": "Brownish-yellow silt contains lead"})
finally:
    shutil.rmtree(tmp, ignore_errors=True)
sys.exit(1 if fails else 0)
