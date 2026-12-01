"""TIDIED_WORDS: margin marks left of a column's number edge dropped, a numbered clue's box across the gutter cut there; the reason's due()."""
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa

fa.specific_fix_reason = lambda r: None
spec = importlib.util.spec_from_file_location("tidied_words", Path(__file__).resolve().parent.parent / "tools/reasons/20261217_2359_tidied_words.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

wins = [(466, 775, 775, 0), (775, 1250, 1250, 0)]
rows = [[(501, 100, 600, 127, "15 She has ships")], [(501, 200, 600, 227, "16 Fool with a")], [(502, 300, 600, 327, "17 How do the")],
        [(465, 150, 480, 175, "f")], [(464, 400, 537, 427, "e : 20"), (538, 400, 697, 427, "Traditional.")],
        [(509, 500, 1021, 527, "6 We are in contact . : accoutrements (5).")], [(786, 600, 1196, 627, "22 Lo, a donkey")]]
out = fa.tidied_lines(rows, wins)
flat = [w for ws in out for w in ws]
assert not any(w[4] == "f" for w in flat), flat
assert any(w[4] == "20" for w in flat), flat
left = [w for w in flat if w[4].startswith("6 We")]
assert left and left[0][2] == 775, flat
assert any(w[0] == 775 and w[4].endswith("(5).") for w in flat), flat
# Nothing to tidy: the very list.
still = rows[:3]
assert fa.tidied_lines(still, wins) is still

blank = {"7-down": "no reading laid a clue on it", "8-down": "no reading laid a clue on it"}
row = {"edition": "GaleTimes1959UKEnglish/1959-04-17", "inputs": "x", "readAt": "2020-01-01T00:00:00+00:00",
       "verdicts": [{"unfiled": 1, "blank": blank}]}
assert mod.due(row)
assert not mod.due(dict(row, verdicts=[{"unfiled": 1, "blank": {"6-down": "no count read"}}]))
assert not mod.due(dict(row, readAt="2999-01-01T00:00:00+00:00"))
print("ok")
