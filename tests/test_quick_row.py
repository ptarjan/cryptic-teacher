"""on_quick_row_or_under: the Quick's ACROSS on its caption's row (23026: ACROSS top 4622, caption top 4633) is under the caption."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import file_archive_org_puzzles as fa

caption = [(177, 4633, 485, 4678)]
assert fa.under_quick((777, 4622, 883, 4667), caption)
assert fa.on_quick_row_or_under((777, 4622, 883, 4667), caption)
assert fa.under_quick((786, 4685, 892, 4722), [(186, 4687, 496, 4730)])
# the cryptic's own ACROSS, far over the caption, is neither
assert not fa.under_quick((188, 2819, 288, 2857), caption)
assert not fa.on_quick_row_or_under((188, 2819, 288, 2857), caption)
# bounded: far under the caption is no heading of it, unbounded: still under it
assert not fa.under_quick((777, 5300, 883, 5345), caption)
assert fa.on_quick_row_or_under((777, 5300, 883, 5345), caption)
assert not fa.on_quick_row_or_under((777, 4622, 883, 4667), [])
print("ok")
