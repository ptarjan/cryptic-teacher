"""closed_lattice_blocks: a blank page shows no lattice block; closed_blocks_stale is False for a row with no scan, one cited_titled did not
look over, one already stamped CLOSED_BLOCKS, and one with a puzzle."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
from PIL import Image
import file_archive_org_puzzles as fa

assert fa.closed_lattice_blocks(Image.new("L", (800, 1000), 255)) == []
rel = "GaleTelegraph1958UKEnglish/1958-06-25"
assert not fa.closed_blocks_stale({})
assert not fa.closed_blocks_stale({"edition": rel, "scan": {"puzzles": []}})
assert not fa.closed_blocks_stale({"edition": rel, "scan": {fa.CITED_READ: True, fa.CLOSED_BLOCKS: True, "puzzles": []}})
assert not fa.closed_blocks_stale({"edition": rel, "scan": {fa.CITED_READ: True, "puzzles": [{"number": 1}]}})
print("ok")
