"""fa.deferring_reason: a registered any-year reason yields to a specific reason that keeps the row and can mend
clue text, not to an answers-only one (SOLUTION_FIXES), which the plan may drop and which reads no clue."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa

real = fa.specific_fix_reason
try:
    fa.specific_fix_reason = lambda row: "solution short, read by other code"
    assert fa.deferring_reason({}) is None
    fa.specific_fix_reason = lambda row: fa.QUARTER_READ
    assert fa.deferring_reason({}) == fa.QUARTER_READ
    fa.specific_fix_reason = lambda row: None
    assert fa.deferring_reason({}) is None
finally:
    fa.specific_fix_reason = real
assert "solution short, read by other code" in fa.SOLUTION_FIXES
assert fa.QUARTER_READ not in fa.SOLUTION_FIXES
print("ok")
