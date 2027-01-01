# tools/edge_rows.py: acrosses lettered at the grid's edge, the clue and the look's mark of each put at its row.
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import edge_rows
import typed_forms
from _check import plain as check, fails

# a page of three rows lettered at the left edge, the downs numbered in the top row
ROWS, EDGES = ["...", "...", "..."], {"left": {"labels": ["a", "b", "c"]}}
NUMBERS = {(0, 0): 1, (0, 1): 2, (0, 2): 3}
IDS = {("a", "across"): "1-across", ("b", "across"): "4-across", ("c", "across"): "5-across"}

check("the lights named at the edge, by the page's numbers and ours after them", edge_rows.typed_ids(ROWS, EDGES, NUMBERS) == IDS)
check("no names at the edge", edge_rows.typed_ids(ROWS, None, NUMBERS) == {})
check("letters in the squares are no numbers", edge_rows.typed_ids(ROWS, EDGES, {**NUMBERS, (1, 0): "R"}) == {})
plain, found, _ = typed_forms.read_clues("A [b] A clue (3)\nD 1 Another (3)\n", ROWS, EDGES, beside=IDS)
check("a clue under the letter at its row", (["A 4 A clue (3)", "D 1 Another (3)"], "b") == (plain, found["name", "4-across"]))
with tempfile.TemporaryDirectory() as tmp:
    looks = {k: Path(tmp) / k for k in ("one", "two")}
    for d in looks.values():
        d.mkdir()
        (d / "x.marks").write_text("A [b]\n")
    check("the letter a look sees is the light's name and no mark", typed_forms.seen_marks(looks, "x", (), IDS) == ({}, None))
    check("a letter no edge prints", (None, "look one: no mark of a clue: 'A [b]'") == typed_forms.seen_marks(looks, "x"))
named = {("name", "4-across"): "b"}
check("a typed letter the looks leave out", typed_forms.as_seen([dict(named)], [""], {}, IDS) is None)
check("any other typed name they leave out", "the closer looks see None" in str(typed_forms.as_seen([{("name", "4-across"): "c"}], [""], {}, IDS)))
sys.exit(1 if fails else 0)
