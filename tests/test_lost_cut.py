"""LOST_CUT: a box that holds a blank light's clue number inside its text (two print columns' lines read as one) is cut there; the reason's due()."""
import importlib.util
import os
import sys
import tempfile
from pathlib import Path

os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa

fa.specific_fix_reason = lambda r: None
spec = importlib.util.spec_from_file_location("lost_cut", Path(__file__).resolve().parent.parent / "tools/reasons/20261231_2359_lost_cut.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def box(x0, y0, text, w=300):
    return (x0, y0, x0 + w, y0 + 18, text)


# 1933-10-06 No 2498: the number 19 read "al9" and 5 glued to "hunt", 21 read "2l", each inside a box that opens another column's line.
rows = [[box(2100, 100, "1 A handy weapon 18 The watery end of")],
        [box(2100, 140, "Skilled work on al9 Without attention")],
        [box(2100, 180, "3A well-knownhunt5 Rich")],
        [box(2100, 220, "Stands for 7 Down and 2lThisbitof")],
        [box(2100, 260, "2 Bill Smith")]]
rows.append([box(2100, 300, "Pay 23 Fine")])
rows.append([box(2100, 340, "Cost 23 Fair")])
out = fa.lost_cut(rows, {1, 2, 3, 5, 18, 19, 21, 7, 23})
assert out is not rows
flat = [w for ws in out for w in ws]
texts = [w[4] for w in flat]
assert "18 The watery end of" in texts and "1 A handy weapon" in texts, texts
assert "5 Rich" in texts and "3A well-knownhunt" in texts, texts
assert "21 Thisbitof" in texts, texts
assert "19 Without attention" in texts, texts
# A number named twice (23: two boxes) is no one's line: left; one before Down is a reference.
assert not any(t.startswith("23 ") for t in texts), texts
assert not any(t.startswith("7 ") for t in texts), texts
cut = [w for w in flat if w[4] == "18 The watery end of"][0]
src = rows[0][0]
assert src[0] < cut[0] < src[2] and cut[2] == src[2], cut
# Strokes alone glued to a letter are the word's own: "Bill" is no 11.
assert fa.lost_cut([[box(100, 100, "2 Bill Smith")]], {11}) == [[box(100, 100, "2 Bill Smith")]]
# Nothing lost: the very list. A number a box already opens a line on is not lost.
still = [[box(100, 100, "17 He makes the door 22 He was")]]
assert fa.lost_cut(still, {17}) is still
assert fa.lost_cut(still, set()) is still
# tidied_lines carries the lights.
assert fa.tidied_lines(still, [], {17}) is still
assert fa.tidied_lines(still, [], {22}) is not still

blank = {"18-down": "no reading laid a clue on it"}
row = {"edition": "GaleTelegraph1933UKEnglish/1933-10-06", "inputs": "x", "readAt": "2020-01-01T00:00:00+00:00",
       "verdicts": [{"number": 2498, "unfiled": 1, "blank": blank}]}
assert not mod.due(dict(row, readAt="2999-01-01T00:00:00+00:00"))
assert not mod.due(dict(row, verdicts=[{"unfiled": 1, "blank": {"18-down": "no count read"}}]))
assert not fa.lost_cut_due(row)  # no cached words in the fake HOME
print("ok")
