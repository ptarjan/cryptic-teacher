"""lattice_widest: a blank page has no lattice square, so none is taken."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
from PIL import Image
import file_archive_org_puzzles as fa

assert fa.lattice_widest(Image.new("L", (800, 1000), 255)) is None
print("ok")
