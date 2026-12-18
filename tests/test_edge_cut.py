"""EDGE_CUT: a box across a print column's number edge is cut there (number_edges, edge_cut, tidied_lines); the reason's due()."""
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa
from PIL import Image

fa.specific_fix_reason = lambda r: None
spec = importlib.util.spec_from_file_location("edge_cut", Path(__file__).resolve().parent.parent / "tools/reasons/20261229_2359_edge_cut.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

wins = [(3476, 4040, 4040, 0), (4040, 4565, 4565, 0)]
rows = [[(3861, 4719 + 22 * i, 4218, 4741 + 22 * i, t)] for i, t in enumerate(["20 This islet down by 19", "21 Having a rest", "22 Be a sap"])]
rows += [[(4226, 4719 + 22 * i, 4560, 4741 + 22 * i, t)] for i, t in enumerate(["19 He may finish by", "23 Having a rest", "24 Be a sap now"])]
rows.append([(3861, 4674, 4544, 4702, "18 Behind to the last two| at in the embassy (7)")])
rows.append([(3700, 5000, 4500, 5024, "Prize Crossword competition solution will appear tomorrow")])
rows.append([(3861, 5100, 4500, 5124, "Yesterday's solution 2. Archaic; 3. Door; 4. Retinue; 5. Meat pie")])
assert fa.number_edges(rows, 24) == [3861, 4226], fa.number_edges(rows, 24)
out = fa.tidied_lines(rows, wins)
flat = [w for ws in out for w in ws]
head = [w for w in flat if w[4] == "18 Behind to the last two"]
tail = [w for w in flat if w[4] == "at in the embassy (7)"]
assert head and tail and head[0][2] < tail[0][0] <= 4226, flat
assert any(w[4].startswith("Prize Crossword") and w[2] == 4500 for w in flat), flat
assert any(w[4].startswith("Yesterday's solution") and w[2] == 4500 for w in flat), flat

glued = [[(3843, 5300 + 22 * i, 4000, 5322 + 22 * i, t)] for i, t in enumerate(["30 Solitarily", "31 Imbibed", "34 Plastic mix"])]
glued += [[(4226, 5300 + 22 * i, 4500, 5322 + 22 * i, t)] for i, t in enumerate(["19 Lying in wait", "20 Error", "21 Save it"])]
glued.append([(3737, 5400, 3957, 5424, "accepted33 Choose")])
flat = [w for ws in fa.tidied_lines(glued, wins) for w in ws]
assert any(w[4] == "accepted" for w in flat) and any(w[4] == "33 Choose" for w in flat), flat

# One print column only, nothing across an edge (rows[:3] end past the window's right edge at 4040, which tidied_lines cuts): the very list.
one = [[(3861, 4719 + 22 * i, 4000, 4741 + 22 * i, t)] for i, t in enumerate(["20 This islet down", "21 Having a rest", "22 Be a sap"])]
assert fa.tidied_lines(one, wins) is one

# RULE_RESIDUE: the column rule read as a letter glued to the half's last word.
assert fa.rule_residue("18 Behind to the last twoL") == "18 Behind to the last two"
assert fa.rule_residue("2 Not the kind of peoplei") == "2 Not the kind of people"
assert fa.rule_residue("18 Behind to the last two|") == "18 Behind to the last two"
assert fa.rule_residue("5 Take a will") == "5 Take a will"  # a word with its l is the word

# RING_LOOSE: four columns of numbered lines, the last right of the grid, the DOWN heading in the third column: still a ring.
gbox = (300, 600, 1000, 1300)
words = [(300, 100, 380, 130, "ACROSS"), (830, 400, 900, 430, "DOWN")]
for x in (300, 560, 820, 1080):
    words += [(x, 150 + 70 * k, x + 230, 175 + 70 * k, f"{k + 1} Foo bar baz") for k in range(4)]
real_rapid = fa.rapid_lines
fa.rapid_lines = lambda *a, **k: [[w] for w in words]


BLANK = Image.new("L", (3000, 3000), 255)  # a page with no print at the window's edge: tele_left_edge leaves it


class Paper:
    margin = 15


ring = fa.ringed_columns(BLANK, gbox, (300, 100, 900, 140), "x_1", Paper())
fa.rapid_lines = real_rapid
# On this blank page ring_gutter's ink-free run is its whole search band, so each edge is the next column's left number (tests/test_ring_gutter.py has a page with print).
assert ring is not None and tuple(ring.edges) == (285, 560, 820, 1080, 1340), ring and ring.edges

blank = {"18-across": "no reading laid a clue on it"}
row = {"edition": "GaleTelegraph1943UKEnglish/1943-06-28", "inputs": "x", "readAt": "2020-01-01T00:00:00+00:00",
       "verdicts": [{"unfiled": 1, "blank": blank}]}
assert mod.due(row)
assert not mod.due(dict(row, edition="GaleTelegraph1943UKEnglish/1943-06-27"))
assert not mod.due(dict(row, verdicts=[{"unfiled": 1, "blank": {"6-down": "no count read"}}]))
assert not mod.due(dict(row, readAt="2999-01-01T00:00:00+00:00"))
print("ok")
