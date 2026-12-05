"""HEAD_OVER: a list heading centred over two columns is kept in the first (columns(), head_over), the alternates that read it, the reason's due()."""
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa

fa.specific_fix_reason = lambda r: None
spec = importlib.util.spec_from_file_location("head_over", Path(__file__).resolve().parent.parent / "tools/reasons/20261231_2359_head_over.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

assert fa.head_over((2241, 3283, 2310, 3300, "ACROSS"))
assert fa.head_over((2632, 3286, 2690, 3303, "DOWN"))
assert fa.head_over((2632, 3286, 2690, 3303, "ACRUSS"))
assert not fa.head_over((2101, 3304, 2260, 3322, "1 One fish that"))
assert not fa.head_over((2101, 3304, 2260, 3322, "Sailor"))

# The 1932-10-17 Telegraph's geometry: four columns under a grid 2110-2830, gutters 2275, 2474, 2660, ACROSS and DOWN each centred over two columns.
grid = (2110, 2539, 2830, 3269)
split = (2275, 2474, 2660, 2845)


def line(x0, y0, text, width=150):
    return [(x0, y0, x0 + width, y0 + 18, text)]


rows = [line(2241, 3283, "ACROSS", 69), line(2632, 3286, "DOWN", 58)]
for x, first, more in ((2101, 1, ("One fish that", "similar", "Insect")), (2282, 24, ("What one is", "entitled to", "correct here")),
                       (2486, 2, ("A feature of", "desert climate", "sobriety")), (2667, 19, ("Kind of", "language", "dwelling"))):
    rows.append(line(x, 3305, f"{first} {more[0]}"))
    rows += [line(x + 20, 3323 + 18 * i, t) for i, t in enumerate(more[1:])]
    rows.append(line(x, 3359, f"{first + 1} Another clue"))
    rows.append(line(x + 20, 3377, "which runs on"))


def heads(cols):
    return [[ln[4] for ln in col if fa.clue_text.heading_of(ln[4])] for col in cols]


fa.HEAD_OVER.set(False)
off = fa.columns(rows, grid, None, 15, None, None, split, None, None, None)
assert heads(off) == [[], [], [], []], heads(off)
fa.HEAD_OVER.set(True)
on = fa.columns(rows, grid, None, 15, None, None, split, None, None, None)
assert heads(on) == [["ACROSS"], [], ["DOWN"], []], heads(on)
assert on[0][0][4] == "ACROSS" and on[2][0][4] == "DOWN", on
assert [ln[4] for ln in off[0]] == [ln[4] for ln in on[0][1:]], (off[0], on[0])
fa.HEAD_OVER.set(False)

# The reason: an unfiled page with a blank no reading laid and a reader that found no lists, any paper; nothing else.
blank = {"24-across": "no reading laid a clue on it"}
row = {"edition": "GaleTelegraph1932UKEnglish/1932-10-17", "inputs": "x", "readAt": "2020-01-01T00:00:00+00:00",
       "verdicts": [{"unfiled": 20, "blank": blank, "unparsed": {"en5": "no ACROSS and DOWN lists under the grid"}}]}
assert mod.due(row)
assert mod.due(dict(row, edition="GaleTimes1938UKEnglish/1938-01-04"))
assert mod.due(dict(row, verdicts=[dict(row["verdicts"][0], unparsed={"ch": "across clues do not parse: cannot find a clue number at: '7)'"})]))
assert not mod.due(dict(row, verdicts=[dict(row["verdicts"][0], unparsed=None)]))
assert not mod.due(dict(row, verdicts=[dict(row["verdicts"][0], unparsed={"en5": "no ACROSS and DOWN lists under the grid"}, unfiled=0)]))
assert not mod.due(dict(row, verdicts=[dict(row["verdicts"][0], blank={"6-down": "no count read"})]))
assert not mod.due(dict(row, readAt="2999-01-01T00:00:00+00:00"))
print("ok")
