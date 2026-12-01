"""MISFIT_DUPLICATE: a misfit clue repeating a laid clue is not laid on a free light."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import file_archive_org_puzzles as fa

laid = [{"text": "Fellow who plays a part in the first act (6)"}]
assert fa.misfit_duplicate({"text": "Fellow who plays a part in the first act (6)"}, laid)
assert fa.misfit_duplicate({"text": "Fellow who plays a part in the first act"}, laid)
assert not fa.misfit_duplicate({"text": "Something quite different here (6)"}, laid)
assert not fa.misfit_duplicate({"text": "Short (4)"}, [{"text": "Short (4)"}])
print("ok")
