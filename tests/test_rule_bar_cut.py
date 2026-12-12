"""split_across cuts a row at the rule's bar where it crosses the gutter, whatever follows the bar (1943-06-28 5513, 1941-04-01 4819)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import file_archive_org_puzzles as fa

# the box spans the gutter at x 4225: its second half is a wrapped line with no clue number
row = (3861, 4674, 4544, 4702, "18 Behind to the last two| at in the embassy (7)")
cut = fa.split_across([row], [4225], 28)
assert [w[4] for w in cut] == ["18 Behind to the last two", "at in the embassy (7)"], cut
# a clue number after the bar, its clue wrapped at a comma (BARRED_GLUED wants the rest to end whole)
row = (3363, 4107, 3594, 4132, "source|13\"Steak,")
cut = fa.split_across([row], [3451], 25)
assert [w[4] for w in cut][0] == "source", cut
assert fa.rule_bar_due({}) is False
print("ok")
