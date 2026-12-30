#!/usr/bin/env python3
# A misread clue that no light holds (an `offGrid` line, "2-offgrid") is corrected as a light's is.
#
#     python3 tests/test_clue_line_corrected.py
#
# Listener 3298's lines are its only clues. A `printedClue` for one was refused as "not an entry", so its hint had to quote a
# misread word or be withheld.
import json
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import annotate_check as AC
import apply_annotations
import discard_clue_rows
import groups
import source_rows
import validate_committed as VC
from _check import got_want_below_repr as same, fails

SERVED, PRINTED = "Scot's rough sound to accept in speech", "Scot's rough sound to accent in speech"
WHY = "OCR misread: the feed reads 'accept' where the wordplay needs 'accent'"
PUZZLE = {"id": "listener-99999", "source": {"retrievedFrom": "newspaper"}, "looseClues": True, "openGrid": True,
          "entries": [{"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 4, "clue": {"lines": []}}],
          "offGrid": [{"clue": {"text": "Certainly"}}, {"clue": {"text": SERVED}}]}


def puzzle():
    return json.loads(json.dumps(PUZZLE))


same("every printed clue has its holder", [cid for cid, _ in groups.clue_holders(PUZZLE)], ["1-across", "1-offgrid", "2-offgrid"])

tmp = Path(tempfile.mkdtemp())
(tmp / "source_clue_wrong").mkdir()
path, pending = tmp / "listener-99999.json", tmp / "_ann_listener-99999.json"
path.write_text(json.dumps(PUZZLE), encoding="utf-8")


def file(**ann):
    pending.write_text(json.dumps({"2-offgrid": ann}), encoding="utf-8")
    return AC.file_rows(path, pending, tmp)


filed, why = file(wp="x", printedClue=[PRINTED, WHY])
try:
    same("a line's misread clue is filed", (filed, why), (["printedClue 2-offgrid"], None))
    same("its row opens with the clue as served", AC.sharded_table.of_puzzle("source_clue_wrong", "listener-99999", tmp),
         {"listener-99999/2-offgrid": [SERVED, PRINTED, WHY]})
    same("the check reads the line as corrected", AC.corrected_puzzle(path, {}, tmp)["offGrid"][1]["clue"]["text"], PRINTED)
    held, errors = puzzle(), []
    VC.check_clue_rows_held(held, errors)
    same("a file without the filed correction is refused", [e.split(":")[0] for e in errors], ["2-offgrid"])
    apply_annotations.mend_clues(held)
    same("the apply writes it into the line", [i["clue"]["text"] for i in held["offGrid"]], ["Certainly", PRINTED])
    errors = []
    VC.check_clue_rows_held(held, errors)
    held["offGrid"][1]["annotation"] = {"wordplayOnly": True}
    was, VC.committed_entries = VC.committed_entries, lambda _: dict(groups.clue_holders(PUZZLE))
    try:
        VC.check_clue_unchanged(held, path, errors)
        same("and its hint stands on the corrected words", errors, [])
        held["offGrid"][1]["clue"]["text"] = "Some other clue"
        VC.check_clue_unchanged(held, path, errors)
        same("a line reworded with no row is refused, as a light is", [e.split(":")[0] for e in errors], ["2-offgrid"])
    finally:
        VC.committed_entries = was
finally:
    source_rows.SOURCE_CLUE_WRONG.pop(("listener-99999", "2-offgrid"), None)

same("the other tables still take lights alone", "not an entry" in (file(setterError=["a", "b", WHY])[1] or ""), True)

real = discard_clue_rows.puzzle_io.read_puzzle_file, discard_clue_rows.fetcher.puzzle_paths.find
discard_clue_rows.puzzle_io.read_puzzle_file, discard_clue_rows.fetcher.puzzle_paths.find = (lambda _: held), (lambda _: path)
try:
    held["offGrid"][1]["clue"]["text"] = PRINTED
    same("a line's row stays while the file shows it", discard_clue_rows.drop_unshown("listener-99999", tmp), [])
    held["offGrid"][1]["clue"]["text"] = SERVED
    same("and goes when the file went back", discard_clue_rows.drop_unshown("listener-99999", tmp), ["2-offgrid"])
finally:
    discard_clue_rows.puzzle_io.read_puzzle_file, discard_clue_rows.fetcher.puzzle_paths.find = real

raise SystemExit(1 if fails else 0)
