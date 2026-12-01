"""gapped_align: one order-keeping choice of lights fills every clue's count, else None."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import file_archive_org_puzzles as fa

assert fa.gapped_align([["6"], ["5"], ["9"]], [6, 4, 5, 9]) == [0, 2, 3]
assert fa.gapped_align([["7"]], [7, 7]) is None  # two lights fit: no answer
assert fa.gapped_align([["4"], ["7"]], [4, 7]) is None  # no gap
assert fa.gapped_align([["5"], ["9"]], [6, 4, 5]) is None  # none fits
print("ok")
