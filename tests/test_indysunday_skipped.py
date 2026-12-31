"""The Independent on Sunday Prize Crossword numbers its pages step over."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import coverage  # noqa: E402

assert {171, 172, 274, 1362} <= coverage.SKIPPED_NUMBERS["indysunday"]
# 297 was printed (15 October 1995, misnumbered 295): it stays wanted.
assert 297 not in coverage.SKIPPED_NUMBERS["indysunday"]
