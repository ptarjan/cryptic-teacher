"""RUN_ON_MISFIT: a clue whose own number names a free light its count does not fill, whose count fills a light no clue is
numbered for (independent-2207: "3 Appropriate Eastern garment" lost its count and 4's number), is laid on no light; and
interleaved_clues calls a clue that opens on the whole of another light's clue glue (clue_repair.edge_run_in)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import file_archive_org_puzzles as fa

text = """ACROSS
1 Youngster clinging to woman,
chubby-faced one (6)
DOWN
2 Make hut do ie for this? (7)
3 Appropriate Eastern garment
Bung rudely loosened, spilling
the Spanish wine (8)
7 Steamer containing parings (7)
"""
parsed, why = fa.parse(text)
assert why is None, why
lens = {(2, "down"): 7, (3, "down"): 4, (4, "down"): 8, (7, "down"): 7, (1, "across"): 6}
real = fa.rg.light_cells
fa.rg.light_cells = lambda grid: {k: [0] * v for k, v in lens.items()}
try:
    laid, _ = fa.lay_loose(parsed, None, taken=set(), fits_alone=True)
finally:
    fa.rg.light_cells = real
assert "4-down" not in laid and "3-down" not in laid, laid
assert "2-down" in laid and "7-down" in laid, laid

glued = {"3d": "Appropriate Eastern garment", "4d": "Appropriate Eastern garment Bung rudely loosened, spilling the Spanish wine"}
assert "4d" in fa.interleaved_clues(glued)
print("ok")
